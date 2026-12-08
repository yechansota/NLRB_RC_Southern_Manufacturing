"""Estimate the pre-specified model ladder, primary model, hypotheses and sensitivity analyses.

    python -m src.models [--only D,S_nb] [--allow-unfrozen]
"""
from __future__ import annotations

import argparse
import copy
import sys
import time
import warnings

import numpy as np
import pandas as pd
from scipy import stats

from .config import load_config, p
from .utils import qparse, write_table

TIERED = ("rc_", "uaw_rc", "prior_ca_", "prior_rc_")
SUFFIX = {frozenset(["High", "Medium"]): "", frozenset(["High"]): "_h", frozenset(["High", "Medium", "Low"]): "_hml"}


def panel_path(cfg):
    return p(cfg, "processed", f"panel_{cfg['panel']['plans'][cfg['panel']['plan']]}.parquet")


def resolve(cfg, spec: dict) -> dict:
    base = copy.deepcopy(cfg["models"]["primary"])
    out = {**base, "missing_x": cfg["panel"]["missing_x"], **{k: v for k, v in spec.items() if k != "sample"}}
    out["sample"] = {**base["sample"], **spec.get("sample", {})}
    x = list(spec.get("x", base["x"]))
    for old, new in spec.get("replace_x", {}).items():
        x = [new if v == old else v for v in x]
    x = [v for v in x if v not in spec.get("drop_x", [])] + [v for v in spec.get("add_x", []) if v not in x]
    out["x"] = x
    if "offset" in spec:
        out["offset"] = spec["offset"]
    return out


def spec_list(cfg) -> list[dict]:
    m = cfg["models"]
    specs = [{"id": m["primary"]["id"], "role": "primary"}]
    specs += [{"id": k, "role": "ladder", **v} for k, v in m["ladder"].items()]
    for s in m["sensitivity"]:
        if s.get("expand") == "leave_one_state_out":
            specs += [{"id": f"{s['id']}_{st}", "role": "sensitivity", "sample": {"exclude_states": [st]}}
                      for st in cfg["scope"]["states"]]
        else:
            specs.append({"role": "sensitivity", **s})
    return [{**s, **resolve(cfg, s)} for s in specs]


def tier_suffix(tiers) -> str:
    key = frozenset(tiers)
    if key not in SUFFIX:
        raise ValueError(f"unsupported tier set {sorted(key)}")
    return SUFFIX[key]


def select(cfg, panel: pd.DataFrame, spec: dict) -> tuple[pd.DataFrame, dict]:
    s = spec["sample"]
    suf = tier_suffix(s["tiers"])
    d = panel
    groups = cfg["industries"]["groups"]
    if s.get("groups", "all") in ("core", "adjacent"):
        d = d[d["group"].map(lambda g: groups[g]["role"]) == s["groups"]]
    elif isinstance(s.get("groups"), list):
        d = d[d["group"].isin(s["groups"])]
    d = d[~d["group"].isin(s.get("exclude_groups", []))]
    states = s.get("states", "all")
    states = cfg["scope"]["states"] if states == "all" else states
    d = d[d["state"].isin(states) & ~d["state"].isin(s.get("exclude_states", []))]
    lo, hi = qparse(s.get("start", cfg["scope"]["outcome_start"])), qparse(s.get("end", cfg["scope"]["outcome_end"]))
    d = d[(d["qi"] >= lo) & (d["qi"] <= hi) & ~d["year"].isin(s.get("exclude_years", []))]
    y = spec["outcome"]
    cols = {"y": d[y + suf]}
    for v in spec["x"]:
        cols[v] = d[v + suf] if v.startswith(TIERED) else d[v]
    for v in ("state", "group", "yq", "qtr", "county_fips", "group_year", "area", "qi", "year", "trend"):
        cols[v] = d[v]
    if spec.get("offset"):
        cols["_offset"] = d[spec["offset"]]
    df = pd.DataFrame(cols, index=d.index)
    info = {"n_rows_sample": len(df), "tier_suffix": suf}
    if spec.get("missing_x", "complete") == "indicator":
        for v in spec["x"]:
            miss = df[v].isna()
            if miss.any() and not v.startswith(TIERED):
                df[v + "_miss"] = miss.astype(int)
                df[v] = df[v].fillna(0.0)
                spec["x"] = [*spec["x"], v + "_miss"]
    elif spec.get("missing_x") == "state_impute":
        for v in list(spec["x"]):
            if v + "_state" in d and df[v].isna().any():
                imp = df[v].isna() & d.loc[df.index, v + "_state"].notna()
                df.loc[imp, v] = d.loc[df.index[imp], v + "_state"]
                df[v + "_imp"] = imp.astype(int)
                spec["x"] = [*spec["x"], v + "_imp"]
    need = ["y", *spec["x"], *(["_offset"] if spec.get("offset") else [])]
    ok = df[need].notna().all(axis=1) & np.isfinite(df[need].astype(float)).all(axis=1)
    info["n_dropped_missing"] = int((~ok).sum())
    info["events_dropped_missing"] = float(df.loc[~ok, "y"].sum())
    df = df[ok].reset_index(drop=True)
    for fe in ("state", "group", "yq", "county_fips", "group_year", "qtr"):
        df[fe] = df[fe].astype(str)
    return df, info


def add_interaction(df: pd.DataFrame, spec: dict) -> tuple[list[str], dict]:
    it = spec.get("interaction")
    if not it:
        return spec["x"], {}
    var, by = it["var"], it["by"]
    x = [v for v in spec["x"] if v != var]
    if by == "group":
        ev = df.groupby("group")["y"].sum()
        keep = sorted(ev[ev >= int(spec.get("min_events_per_level", 20))].index)
        terms = []
        for g in keep:
            df[f"{var}__g{g}"] = df[var] * (df["group"] == g)
            terms.append(f"{var}__g{g}")
        rest = ~df["group"].isin(keep)
        if rest.any():
            df[f"{var}__gother"] = df[var] * rest
            terms.append(f"{var}__gother")
        return x + terms, {"wald_terms": [f"{var}__g{g}" for g in keep], "levels_with_slope": keep}
    df[f"{var}_x_{by}"] = df[var] * df[by].astype(float)
    return [var, *x, f"{var}_x_{by}"], {}


def vcov_spec(cfg, df: pd.DataFrame, spec: dict):
    inf = cfg["models"]["inference"]
    cl = spec.get("cluster")
    n_cl = df[cl].nunique() if cl else 0
    if cl and n_cl >= int(inf["min_clusters"]):
        return {"CRV1": cl}, f"CRV1({cl})", n_cl
    return inf["fallback_vcov"], f"{inf['fallback_vcov']} (clusters={n_cl})", n_cl


def fe_dummies(df: pd.DataFrame, fes: list[str]) -> pd.DataFrame:
    if not fes:
        return pd.DataFrame(index=df.index)
    return pd.get_dummies(df[fes], drop_first=True, dtype=float)


def drop_separated(df: pd.DataFrame, fes: list[str], y: str = "y", binary: bool = False) -> pd.DataFrame:
    while True:
        bad = pd.Series(False, index=df.index)
        for fe in fes:
            g = df.groupby(fe)[y]
            bad |= g.transform("max") <= 0
            if binary:
                bad |= g.transform("min") >= 1
        if not bad.any():
            return df
        df = df[~bad]


def fit_ppml(cfg, df, spec, x):
    import pyfixest as pf

    vc, vlabel, n_cl = vcov_spec(cfg, df, spec)
    rhs = " + ".join(x) if x else "1"
    fml = f"y ~ {rhs}" + (f" | {' + '.join(spec['fe'])}" if spec["fe"] else "")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        fit = pf.fepois(fml, data=df, offset="_offset" if spec.get("offset") else None, vcov=vc)
    dropped = np.asarray(sorted(fit.sample_info.dropped_row_index), dtype=int)
    used = np.setdiff1d(np.arange(len(df)), dropped)
    names = list(fit._coefnames)
    b = np.asarray(fit.coef(), dtype=float)
    V = np.asarray(fit._vcov, dtype=float)
    mu = np.asarray(fit.predict(type="response"), dtype=float)
    return {"names": names, "b": b, "V": V, "used": used, "vcov": vlabel, "n_clusters": n_cl, "mu": mu,
            "converged": True, "fit_stat": float(fit.deviance), "fit_stat_name": "deviance", "extra": {}}


def sm_design(df, spec, x, fes):
    X = pd.concat([df[x].astype(float), fe_dummies(df, fes)], axis=1)
    X.insert(0, "const", 1.0)
    return X.loc[:, X.std(ddof=0).gt(0) | (X.columns == "const")]


def sm_cov_kwds(cfg, df, spec):
    vc, vlabel, n_cl = vcov_spec(cfg, df, spec)
    if isinstance(vc, dict):
        return {"cov_type": "cluster", "cov_kwds": {"groups": pd.factorize(df[spec["cluster"]])[0]}}, vlabel, n_cl
    return {"cov_type": "HC1"}, vlabel, n_cl


def fit_nb(cfg, df, spec, x):
    import statsmodels.api as sm

    df = drop_separated(df, spec["fe"]).reset_index(drop=True)
    X = sm_design(df, spec, x, spec["fe"])
    off = df["_offset"] if spec.get("offset") else None
    kw, vlabel, n_cl = sm_cov_kwds(cfg, df, spec)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        start = sm.GLM(df["y"], X, family=sm.families.Poisson(), offset=off).fit().params
        mod = sm.NegativeBinomial(df["y"], X, offset=off, loglike_method="nb2")
        res = mod.fit(start_params=np.append(start.values, 0.5), method="bfgs", maxiter=1000, disp=0, **kw)
    names = [c for c in X.columns if c in x]
    idx = [list(res.params.index).index(c) for c in names]
    V = np.asarray(res.cov_params())[np.ix_(idx, idx)]
    return {"names": names, "b": res.params[names].to_numpy(), "V": V, "used": np.arange(len(df)), "df": df,
            "vcov": vlabel, "n_clusters": n_cl, "converged": bool(res.mle_retvals.get("converged", True)),
            "fit_stat": float(res.llf), "fit_stat_name": "loglik", "extra": {"nb_alpha": float(res.params["alpha"])}}


def fit_cloglog(cfg, df, spec, x, fes=None):
    import statsmodels.api as sm

    fes = spec["fe"] if fes is None else fes
    df = df.assign(y=(df["y"] > 0).astype(int))
    df = drop_separated(df, fes, binary=True).reset_index(drop=True)
    X = sm_design(df, spec, x, fes)
    kw, vlabel, n_cl = sm_cov_kwds(cfg, df, spec)
    fam = sm.families.Binomial(link=sm.families.links.CLogLog())
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        res = sm.GLM(df["y"], X, family=fam, offset=df["_offset"] if spec.get("offset") else None).fit(maxiter=200, **kw)
    names = [c for c in X.columns if c in x]
    idx = [list(res.params.index).index(c) for c in names]
    return {"names": names, "b": res.params[names].to_numpy(), "V": np.asarray(res.cov_params())[np.ix_(idx, idx)],
            "used": np.arange(len(df)), "df": df, "vcov": vlabel, "n_clusters": n_cl, "converged": bool(res.converged),
            "fit_stat": float(res.llf), "fit_stat_name": "loglik", "extra": {}}


def fit_truncated(cfg, df, spec, x):
    from statsmodels.discrete.truncated_model import TruncatedLFPoisson

    h = cfg["models"]["estimators"]["hurdle"]
    fes = h["count_fe"]
    pos = df[df["y"] > 0].reset_index(drop=True)
    if len(pos) < int(h["min_positive_cells"]):
        raise ValueError(f"only {len(pos)} positive cells")
    xx = [*x, "trend"] if h.get("count_trend") else list(x)
    X = sm_design(pos, spec, xx, fes)
    kw, vlabel, n_cl = sm_cov_kwds(cfg, pos, spec)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        res = TruncatedLFPoisson(pos["y"], X, offset=pos["_offset"] if spec.get("offset") else None,
                                 truncation=0).fit(method="bfgs", maxiter=1000, disp=0, **kw)
    names = [c for c in X.columns if c in x]
    idx = [list(res.params.index).index(c) for c in names]
    return {"names": names, "b": res.params[names].to_numpy(), "V": np.asarray(res.cov_params())[np.ix_(idx, idx)],
            "used": np.arange(len(pos)), "df": pos, "vcov": vlabel, "n_clusters": n_cl,
            "converged": bool(res.mle_retvals.get("converged", True)), "fit_stat": float(res.llf),
            "fit_stat_name": "loglik", "extra": {}}


ESTIMATORS = {"ppml": fit_ppml, "nb": fit_nb, "cloglog": fit_cloglog}


def tidy(spec: dict, res: dict, df: pd.DataFrame, z: float = 1.959963984540054) -> pd.DataFrame:
    se = np.sqrt(np.clip(np.diag(res["V"]), 0, None))
    b = res["b"]
    used = res.get("df", df).iloc[res["used"]]
    sd = [float(used[n].std()) if n in used else np.nan for n in res["names"]]
    out = pd.DataFrame({"spec_id": spec["id"], "term": res["names"], "estimate": b, "se": se})
    out["z"] = out["estimate"] / out["se"]
    out["p"] = 2 * stats.norm.sf(out["z"].abs())
    out["ci_lo"], out["ci_hi"] = b - z * se, b + z * se
    out["irr"], out["irr_lo"], out["irr_hi"] = np.exp(b), np.exp(out["ci_lo"]), np.exp(out["ci_hi"])
    out["sd_x"] = sd
    out["irr_sd"] = np.exp(b * out["sd_x"])
    out["irr_sd_lo"], out["irr_sd_hi"] = np.exp(out["ci_lo"] * out["sd_x"]), np.exp(out["ci_hi"] * out["sd_x"])
    return out


def wald(res: dict, terms: list[str]) -> dict:
    idx = [res["names"].index(t) for t in terms if t in res["names"]]
    if len(idx) < 2:
        return {"wald_df": 0, "wald_stat": np.nan, "wald_p": np.nan}
    b, V = res["b"][idx], res["V"][np.ix_(idx, idx)]
    R = np.hstack([np.ones((len(idx) - 1, 1)), -np.eye(len(idx) - 1)])
    rb = R @ b
    stat = float(rb @ np.linalg.pinv(R @ V @ R.T) @ rb)
    return {"wald_df": len(idx) - 1, "wald_stat": stat, "wald_p": float(stats.chi2.sf(stat, len(idx) - 1))}


def estimate(cfg, panel: pd.DataFrame, spec: dict) -> tuple[pd.DataFrame, dict, dict | None]:
    spec = copy.deepcopy(spec)
    t0 = time.time()
    row = {"spec_id": spec["id"], "role": spec["role"], "estimator": spec["estimator"], "outcome": spec["outcome"],
           "fe": "+".join(spec["fe"]), "offset": spec.get("offset") or "", "missing_x": spec.get("missing_x"),
           "sample": str(spec["sample"]), "error": ""}
    try:
        df, info = select(cfg, panel, spec)
        row.update(info)
        x, inter = add_interaction(df, spec)
        row["x"] = " + ".join(x)
        if df["y"].sum() == 0:
            raise ValueError("no events in sample")
        parts = [("", spec["estimator"])] if spec["estimator"] != "hurdle" else [("_zero", "cloglog"), ("_count", "truncated")]
        coefs, extra_rows, fitted = [], [], None
        for tag, est in parts:
            if est == "truncated":
                res = fit_truncated(cfg, df, spec, x)
            elif est == "cloglog" and tag:
                res = fit_cloglog(cfg, df, spec, x)
            else:
                res = ESTIMATORS[est](cfg, df, spec, x)
            used = res.get("df", df).iloc[res["used"]]
            r = {**row, "spec_id": spec["id"] + tag, "estimator": est if tag else spec["estimator"],
                 "n_obs": len(used), "n_events": float(used["y"].sum()), "n_cells": used[["area", "group"]].drop_duplicates().shape[0],
                 "n_clusters": res["n_clusters"], "vcov": res["vcov"], "converged": res["converged"],
                 res["fit_stat_name"]: res["fit_stat"], **res["extra"],
                 **wald(res, spec.get("wald_equal") or inter.get("wald_terms", [])),
                 "levels_with_slope": ";".join(inter.get("levels_with_slope", []))}
            coefs.append(tidy({**spec, "id": r["spec_id"]}, res, df))
            extra_rows.append(r)
            if est == "ppml" and spec["role"] == "primary":
                fitted = used[["area", "group", "qi", "y"]].assign(mu=res["mu"])
        for r in extra_rows:
            r["seconds"] = round(time.time() - t0, 1)
        return pd.concat(coefs), extra_rows, fitted
    except Exception as exc:
        row.update({"error": f"{type(exc).__name__}: {exc}", "seconds": round(time.time() - t0, 1)})
        return pd.DataFrame(), [row], None


def flip_check(cfg, panel, primary, coefs) -> tuple[list[dict], pd.DataFrame, list[dict]]:
    k = int(cfg["feasibility"]["flip_check_drop_top_cells"])
    df, _ = select(cfg, panel, copy.deepcopy(primary))
    top = df.groupby(["area", "group"])["y"].sum().nlargest(k).index
    keep = ~pd.MultiIndex.from_frame(panel[["area", "group"]]).isin(top)
    c, rows, _ = estimate(cfg, panel[keep], {**primary, "id": f"S_drop_top{k}_cells", "role": "sensitivity"})
    base = coefs[coefs["spec_id"] == primary["id"]].set_index("term")["estimate"]
    out = []
    terms = [h["term"] for h in cfg["models"]["hypotheses"].values() if h["model"] == primary["id"]]
    alt = c.set_index("term")["estimate"] if len(c) else pd.Series(dtype=float)
    for t in terms:
        if t in base and t in alt:
            out.append({"check": f"sign_stable_drop_top{k}_cells:{t}", "value": float(alt[t]),
                        "reference": float(base[t]), "pass": bool(np.sign(alt[t]) == np.sign(base[t]))})
    return out, c, rows


def checks(cfg, coefs: pd.DataFrame) -> list[dict]:
    out = []
    a = coefs[(coefs["spec_id"] == "A") & (coefs["term"] == "wage_growth_l1")]
    b = coefs[(coefs["spec_id"] == "B") & (coefs["term"] == "real_wage_growth_l1")]
    if len(a) and len(b):
        diff = float(abs(a["estimate"].iloc[0] - b["estimate"].iloc[0]))
        out.append({"check": "identity_A_equals_B_under_yq_FE", "value": diff, "reference": 0.0, "pass": diff < 1e-6})
    fo = coefs[(coefs["spec_id"] == "S_free_offset") & (coefs["term"] == "log_estab_l1")]
    if len(fo):
        zv = float((fo["estimate"].iloc[0] - 1) / fo["se"].iloc[0])
        out.append({"check": "free_offset_coef_equals_1", "value": float(fo["estimate"].iloc[0]), "reference": 1.0,
                    "z": zv, "p": float(2 * stats.norm.sf(abs(zv))), "pass": bool(abs(zv) < 1.96)})
    return out


def hypotheses(cfg, coefs: pd.DataFrame, summ: pd.DataFrame) -> pd.DataFrame:
    inf = cfg["models"]["inference"]
    rows = []
    for h, spec in cfg["models"]["hypotheses"].items():
        sid, term = spec["model"], spec["term"]
        s = summ[summ["spec_id"] == sid]
        base = {"hypothesis": h, "spec_id": sid, "term": term, "n_obs": s["n_obs"].iloc[0] if len(s) else np.nan,
                "n_events": s["n_events"].iloc[0] if len(s) else np.nan, "error": s["error"].iloc[0] if len(s) else "missing"}
        if term.endswith(":group"):
            df_w = s["wald_df"].iloc[0] if len(s) else 0
            rows.append({**base, "test": "Wald equality of group slopes", "estimate": np.nan,
                         "stat": s["wald_stat"].iloc[0] if len(s) else np.nan, "df": df_w,
                         "p": s["wald_p"].iloc[0] if len(s) else np.nan,
                         "note": "" if df_w and df_w > 0 else "not estimable: fewer than 2 groups with enough events"})
            continue
        col = term.replace(":", "_x_")
        c = coefs[(coefs["spec_id"] == sid) & (coefs["term"] == col)]
        if len(c):
            c = c.iloc[0]
            rows.append({**base, "test": "z (two-sided)", "estimate": c["estimate"], "se": c["se"], "stat": c["z"], "df": 1,
                         "p": c["p"], "irr": c["irr"], "irr_lo": c["irr_lo"], "irr_hi": c["irr_hi"], "irr_sd": c["irr_sd"],
                         "irr_sd_lo": c["irr_sd_lo"], "irr_sd_hi": c["irr_sd_hi"]})
        else:
            rows.append({**base, "test": "not estimated"})
    out = pd.DataFrame(rows)
    fam = out["hypothesis"].isin(inf["family"]) & out["p"].notna()
    if fam.any():
        pv = out.loc[fam, "p"].to_numpy()
        order = np.argsort(pv)
        adj = np.empty_like(pv)
        run = 0.0
        for rank, i in enumerate(order):
            run = max(run, min(1.0, (len(pv) - rank) * pv[i]))
            adj[i] = run
        out.loc[fam, "p_holm"] = adj
    out["family"] = np.where(out["hypothesis"].isin(inf["family"]), "confirmatory", "secondary")
    out["reject_at_alpha"] = np.where(out["family"] == "confirmatory", out.get("p_holm", np.nan) < inf["alpha"],
                                      out["p"] < inf["alpha"])
    return out


def run(cfg, only: list[str] | None = None) -> dict[str, pd.DataFrame]:
    panel = pd.read_parquet(panel_path(cfg))
    specs = spec_list(cfg)
    if only:
        specs = [s for s in specs if s["id"] in only or any(s["id"].startswith(o + "_") for o in only)]
    coefs, summ, fitted = [], [], None
    for s in specs:
        c, rows, f = estimate(cfg, panel, s)
        coefs.append(c)
        summ += rows
        fitted = f if f is not None else fitted
        r = rows[0]
        status = r["error"] or f"n={r.get('n_obs', 0):,} events={r.get('n_events', 0):.0f}"
        print(f"  {s['id']:<26} {s['estimator']:<8} {status}")
    coefs = pd.concat([c for c in coefs if len(c)], ignore_index=True) if any(len(c) for c in coefs) else pd.DataFrame()
    primary = next(s for s in specs if s["role"] == "primary") if any(s["role"] == "primary" for s in specs) else None
    chk = checks(cfg, coefs) if len(coefs) else []
    if primary is not None and len(coefs):
        fc, c2, r2 = flip_check(cfg, panel, primary, coefs)
        chk += fc
        coefs = pd.concat([coefs, c2], ignore_index=True)
        summ += r2
    summ = pd.DataFrame(summ).assign(prereg_status=cfg["meta"]["status"], prereg_version=cfg["meta"]["prereg_version"])
    out = {"coefficients": coefs, "model_summary": summ, "checks": pd.DataFrame(chk)}
    if primary is not None:
        out["hypotheses"] = hypotheses(cfg, coefs, summ)
    for name, df in out.items():
        write_table(df, p(cfg, "outputs", "models", f"{name}.csv"))
    if fitted is not None:
        write_table(fitted, p(cfg, "outputs", "models", "primary_fitted.parquet"))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    ap.add_argument("--allow-unfrozen", action="store_true")
    args = ap.parse_args()
    cfg = load_config()
    if cfg["meta"].get("analysis_mode") == "descriptive":
        print("analysis_mode is descriptive (stop-rule fallback): no models are estimated; see python -m src.descriptive")
        return 1
    if cfg["meta"]["status"] != "frozen":
        if not args.allow_unfrozen:
            print("prereg.yaml is not frozen: run scripts/freeze.py first (or --allow-unfrozen for a labelled dry run)")
            return 1
        print("[UNFROZEN DRY RUN] outputs are labelled prereg_status=draft and are not confirmatory")
    out = run(cfg, [s for s in args.only.split(",") if s] or None)
    if "hypotheses" in out:
        cols = ["hypothesis", "spec_id", "term", "estimate", "se", "p", "p_holm", "irr_sd", "irr_sd_lo", "irr_sd_hi", "n_events"]
        print(out["hypotheses"].reindex(columns=cols).to_string(index=False, float_format=lambda v: f"{v:.4g}"))
    if len(out["checks"]):
        print(out["checks"].to_string(index=False))
    failed = out["model_summary"]["error"].fillna("").ne("").sum()
    print(f"specifications: {len(out['model_summary'])}, with errors: {failed}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
