"""Out-of-time validation with a forecastable specification (state + group + quarter-of-year FE, linear trend).

    python -m src.validation [--allow-unfrozen]

Train -> validate, then train+validate -> holdout. Aggregate fit only (deviance, MAE, calibration);
no ranking of counties or employers is produced. A secondary rolling-origin check refits for each test year before
the holdout and compares the baseline and covariate forecasts (report only).
"""
from __future__ import annotations

import argparse
import copy
import sys
import warnings

import numpy as np
import pandas as pd

from scipy.special import ive
from scipy.stats import poisson

from .config import load_config, p
from .models import panel_path, resolve, select
from .utils import write_table


def poisson_deviance(y, mu) -> float:
    y, mu = np.asarray(y, float), np.clip(np.asarray(mu, float), 1e-12, None)
    term = y * np.log(np.where(y > 0, y, 1.0) / mu)
    return float(2 * np.sum(term - (y - mu)))


def calibration_slope(y, mu) -> float:
    import statsmodels.api as sm

    X = sm.add_constant(np.log(np.clip(mu, 1e-12, None)))
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            return float(sm.GLM(y, X, family=sm.families.Poisson()).fit().params[1])
    except Exception:
        return np.nan


SCORES = ("deviance", "log_score", "rps")


def poisson_rps(y, mu) -> np.ndarray:
    # Exact RPS for a Poisson forecast via CRPS = E|X - y| - E|X - X'| / 2 (no truncated grid, safe for large mu).
    # E|X - y| = mu - y + 2 * sum_{j<y} F(j);  E|X - X'| = 2 mu e^{-2mu} [I0(2mu) + I1(2mu)] (Skellam).
    y, mu = np.asarray(y, float), np.asarray(mu, float)
    j = np.arange(int(y.max(initial=0.0)))
    cum = (poisson.cdf(j[None, :], mu[:, None]) * (j[None, :] < y[:, None])).sum(axis=1)
    return mu - y + 2 * cum - mu * (ive(0, 2 * mu) + ive(1, 2 * mu))


def unit_scores(y, mu) -> pd.DataFrame:
    y = np.asarray(y, float)
    mu = np.clip(np.asarray(mu, float), 1e-12, None)
    dev = 2 * (y * np.log(np.where(y > 0, y, 1.0) / mu) - (y - mu))
    return pd.DataFrame({"deviance": dev, "log_score": -poisson.logpmf(y.astype(int), mu), "rps": poisson_rps(y, mu)})


def cluster_ci(diffs: pd.DataFrame, cluster, B: int, rng) -> pd.DataFrame:
    # Mean per column with a pairs cluster bootstrap over clusters (multinomial weights); one set of draws is shared
    # by all columns, so intervals of linked scores stay consistent. Percentile 95% interval.
    g = diffs.groupby(np.asarray(cluster))
    S, N = g.sum().to_numpy(float), g.size().to_numpy(float)
    out = pd.DataFrame({"improvement": S.sum(axis=0) / N.sum(), "lo": np.nan, "hi": np.nan}, index=diffs.columns)
    if len(N) >= 2:
        W = rng.multinomial(len(N), np.full(len(N), 1 / len(N)), size=B)
        b = (W @ S) / (W @ N)[:, None]
        out["lo"], out["hi"] = np.percentile(b, 2.5, axis=0), np.percentile(b, 97.5, axis=0)
    return out


def origin_years(v: dict) -> list[tuple[int, int, int]]:
    lo, hi = v["rolling_origin"]["test_years"]
    if hi >= v["holdout"][0]:
        raise ValueError("rolling-origin test years must end before the holdout period")
    return [(t, v["train"][0], t - 1) for t in range(lo, hi + 1)]


def strata(d: pd.DataFrame):
    yield "all", np.ones(len(d), bool)
    for col in ("events", "state", "group"):
        for val in sorted(d[col].astype(str).unique()):
            yield f"{col}={val}", (d[col].astype(str) == val).to_numpy()


def rolling_origin(cfg, df: pd.DataFrame, x: list[str]) -> tuple[pd.DataFrame, pd.DataFrame]:
    v = cfg["validation"]
    ro = v["rolling_origin"]
    yr = df["year"].astype(int)
    parts = []
    for t, lo, hi in origin_years(v):
        train, test = df[yr.between(lo, hi)], df[yr == t]
        if train.empty or test.empty:
            continue
        for model, xs in (("baseline_fe_trend", []), ("covariates", x)):
            mu = fit_predict(train, test, xs, v["forecast_fe"], bool(v["trend"]))
            parts.append(pd.DataFrame({"origin": str(t), "model": model, "row": test.index, "area": test["area"].to_numpy(),
                                       "state": test["state"].to_numpy(), "group": test["group"].to_numpy(),
                                       "y": test["y"].to_numpy(float), "mu": mu}))
    if not parts:
        return pd.DataFrame(), pd.DataFrame()
    P = pd.concat(parts, ignore_index=True)
    lost = P[~np.isfinite(P["mu"])].groupby(["origin", "model"])["y"].agg(["size", "sum"])
    P = P[np.isfinite(P["mu"])]
    P = P[P.groupby(["origin", "row"])["model"].transform("nunique") == 2].reset_index(drop=True)
    P = pd.concat([P, unit_scores(P["y"], P["mu"])], axis=1)
    P["events"] = np.where(P["y"] > 0, "1+", "0")
    rows = []
    for origin in [*sorted(P["origin"].unique()), "pooled"]:
        d = P if origin == "pooled" else P[P["origin"] == origin]
        for model in ("baseline_fe_trend", "covariates"):
            dm = d[d["model"] == model]
            for label, m in strata(dm):
                q = dm[m]
                gone = lost[lost.index.get_level_values("model") == model]
                if origin != "pooled":
                    gone = gone[gone.index.get_level_values("origin") == origin]
                rows.append({"origin": origin, "model": model, "stratum": label, "n": len(q),
                             # cells without a forecast (e.g. fixed-effect level absent from training), all strata
                             "n_unpredicted": int(gone["size"].sum()), "events_unpredicted": float(gone["sum"].sum()),
                             "observed": float(q["y"].sum()), "predicted": float(q["mu"].sum()),
                             **{f"{c}_mean": float(q[c].mean()) for c in SCORES},
                             "mae": float((q["y"] - q["mu"]).abs().mean()),
                             # slope is undefined when the stratum is selected on the outcome itself
                             "calibration_slope": calibration_slope(q["y"].to_numpy(), q["mu"].to_numpy())
                             if q["y"].sum() > 0 and not label.startswith("events=") else np.nan})
    met = pd.DataFrame(rows)
    keys = ["origin", "row"]
    b = P[P["model"] == "baseline_fe_trend"].set_index(keys)
    c = P[P["model"] == "covariates"].set_index(keys)
    w = b[["area", "state", "group", "events", "y"]].join((b[list(SCORES)] - c[list(SCORES)]).add_suffix("_gain"))
    w = w.reset_index()
    rng = np.random.default_rng(int(ro["seed"]))
    out = []
    for origin in [*sorted(w["origin"].unique()), "pooled"]:
        d = w if origin == "pooled" else w[w["origin"] == origin]
        for label, m in strata(d):
            q = d[m]
            ci = cluster_ci(q[[f"{sc}_gain" for sc in SCORES]].set_axis(list(SCORES), axis=1), q["area"],
                            int(ro["bootstrap"]), rng)
            k = int(q["area"].nunique())
            note = "; ".join([*(["COVID-19 year"] if origin == "2020" else []),
                              *([f"fewer than {ro['min_clusters_flag']} counties"] if k < int(ro["min_clusters_flag"]) else [])])
            for sc in SCORES:
                out.append({"origin": origin, "stratum": label, "score": sc, **ci.loc[sc].to_dict(),
                            "n": len(q), "n_clusters": k, "observed_events": float(q["y"].sum()), "note": note})
    return met, pd.DataFrame(out)


def fit_predict(train: pd.DataFrame, test: pd.DataFrame, x: list[str], fe: list[str], trend: bool) -> np.ndarray:
    import pyfixest as pf

    rhs = " + ".join([*x, *(["trend"] if trend else [])]) or "1"
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        fit = pf.fepois(f"y ~ {rhs} | {' + '.join(fe)}", data=train, offset="_offset", vcov="iid")
        return np.asarray(fit.predict(newdata=test, type="response"), dtype=float)


def metrics(stage, model, subset, y, mu, bins, min_events=0) -> tuple[dict, pd.DataFrame]:
    ok = np.isfinite(mu)
    y, mu = np.asarray(y, float)[ok], mu[ok]
    binned = y.sum() >= min_events
    row = {"stage": stage, "model": model, "subset": subset, "n": int(ok.sum()), "n_unpredicted": int((~ok).sum()),
           "observed": float(y.sum()), "predicted": float(mu.sum()), "deviance_mean": poisson_deviance(y, mu) / max(len(y), 1),
           "mae": float(np.mean(np.abs(y - mu))), "calibration_slope": calibration_slope(y, mu),
           "calibration_bins": "reported" if binned else f"not reported (observed events < {min_events})"}
    if not binned:
        return row, pd.DataFrame(columns=["bin", "observed", "predicted", "n", "stage", "model", "subset"])
    q = pd.qcut(pd.Series(mu).rank(method="first"), q=min(bins, max(len(mu), 1)), labels=False)
    cal = pd.DataFrame({"bin": q, "y": y, "mu": mu}).groupby("bin").agg(observed=("y", "sum"), predicted=("mu", "sum"),
                                                                       n=("y", "size")).reset_index()
    return row, cal.assign(stage=stage, model=model, subset=subset)


def run(cfg) -> pd.DataFrame:
    v = cfg["validation"]
    panel = pd.read_parquet(panel_path(cfg))
    prim = resolve(cfg, {"id": "VAL"})
    prim["sample"] = {**prim["sample"], "start": f"{v['train'][0]}Q1", "end": f"{v['holdout'][1]}Q4"}
    df, _ = select(cfg, panel, copy.deepcopy(prim))
    yr = df["year"].astype(int)
    tr = yr.between(*v["train"])
    va = yr.between(*v["validate"])
    ho = yr.between(*v["holdout"])
    fe = v["forecast_fe"]
    rows, cals = [], []
    for stage, fit_mask, test_mask in (("validate", tr, va), ("holdout", tr | va, ho)):
        train, test = df[fit_mask], df[test_mask]
        for model, x in (("baseline_fe_trend", []), ("covariates", prim["x"])):
            mu = fit_predict(train, test, x, fe, bool(v["trend"]))
            for subset, m in (("all", np.ones(len(test), bool)), ("excl_shutdown_2025Q4", test["shutdown_q"].ne(1).to_numpy()
                                                                    if "shutdown_q" in test else test["yq"].ne("2025Q4").to_numpy())):
                r, c = metrics(stage, model, subset, test["y"].to_numpy()[m], mu[m], int(v["calibration_bins"]),
                               int(v.get("min_events_for_bins", 0)))
                rows.append(r)
                cals.append(c)
            agg = test.assign(mu=mu).groupby(["state", "year"])[["y", "mu"]].sum().reset_index()
            write_table(agg.assign(stage=stage, model=model),
                        p(cfg, "outputs", "validation", f"aggregate_{stage}_{model}.csv"))
    res = pd.DataFrame(rows).assign(prereg_status=cfg["meta"]["status"])
    write_table(res, p(cfg, "outputs", "validation", "validation_metrics.csv"))
    cals = [c for c in cals if len(c)]
    cal = pd.concat(cals, ignore_index=True) if cals else pd.DataFrame(
        columns=["bin", "observed", "predicted", "n", "stage", "model", "subset"])
    write_table(cal, p(cfg, "outputs", "validation", "calibration_bins.csv"))
    if v.get("rolling_origin"):
        met, gain = rolling_origin(cfg, df[yr < v["holdout"][0]], prim["x"])
        tag = {"analysis_role": "secondary_report_only", "prereg_status": cfg["meta"]["status"]}
        write_table(met.assign(**tag), p(cfg, "outputs", "validation", "rolling_origin_metrics.csv"))
        write_table(gain.assign(**tag), p(cfg, "outputs", "validation", "rolling_origin_summary.csv"))
    return res


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--allow-unfrozen", action="store_true")
    args = ap.parse_args()
    cfg = load_config()
    if cfg["meta"].get("analysis_mode") == "descriptive":
        print("analysis_mode is descriptive (stop-rule fallback): no models are estimated; see python -m src.descriptive")
        return 1
    if cfg["meta"]["status"] != "frozen" and not args.allow_unfrozen:
        print("prereg.yaml is not frozen: run scripts/freeze.py first (or --allow-unfrozen for a labelled dry run)")
        return 1
    res = run(cfg)
    print(res.to_string(index=False, float_format=lambda x: f"{x:.4g}"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
