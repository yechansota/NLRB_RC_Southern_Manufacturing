"""Pre-freeze feasibility: numeric stop rules, simulation-based precision, and outcome-free descriptives.

    python -m src.feasibility [--draws 200]

Uses event counts and covariate distributions only; no covariate-outcome association is estimated
on observed outcomes before the freeze (the simulation fits models to simulated outcomes).
"""
from __future__ import annotations

import argparse
import copy
import sys
import warnings

import numpy as np
import pandas as pd

from .config import load_config, p
from .models import TIERED, panel_path, resolve, select
from .utils import qparse, write_table


def stop_rules(cfg, panel: pd.DataFrame, events: pd.DataFrame) -> list[dict]:
    f = cfg["feasibility"]
    main = cfg["naics_coding"]["main_tiers"]
    prim = resolve(cfg, {"id": cfg["models"]["primary"]["id"]})
    rows = []
    total = float(panel["rc_count"].sum())
    rows.append({"check": "total_rc_events_in_panel", "value": total, "threshold": f["min_total_rc"], "rule": ">=",
                 "pass": total >= f["min_total_rc"]})
    inper = events[events["assignment"] != "outside_outcome_period"]
    classified = inper["naics_status"].isin(["target", "non_target"]) & inper["naics_confidence"].isin(main)
    share = float(classified.mean()) if len(inper) else 0.0
    rows.append({"check": "rc_naics_classified_share", "value": share, "threshold": f["min_classified_share"], "rule": ">=",
                 "pass": share >= f["min_classified_share"], "note": f"{int(classified.sum())}/{len(inper)} RC cases in period"})
    tgt = inper[(inper["naics_status"] == "target") & inper["naics_confidence"].isin(main)]
    csh = float(tgt["county_confidence"].isin(cfg["geography"]["main_tiers"]).mean()) if len(tgt) else 0.0
    rows.append({"check": "target_rc_county_coded_share", "value": csh, "threshold": None, "rule": "report", "pass": None})
    xq = [v for v in prim["x"] if not v.startswith(TIERED)]
    miss = panel[xq].isna().any(axis=1)
    ew = float((panel["rc_count"] * miss).sum() / total) if total else 1.0
    rows.append({"check": "event_weighted_x_missing_share", "value": ew, "threshold": f["max_event_weighted_x_missing"],
                 "rule": "<=", "pass": ew <= f["max_event_weighted_x_missing"], "note": ",".join(xq)})
    for key, col in (("max_single_state_share", "state"), ("max_single_group_share", "group")):
        sh = panel.groupby(col)["rc_count"].sum() / total if total else pd.Series([1.0])
        rows.append({"check": f"{col}_event_share_max", "value": float(sh.max()), "threshold": f[key], "rule": "<=",
                     "pass": float(sh.max()) <= f[key], "note": str(sh.idxmax()) if total else ""})
    cc = panel[~miss]
    for v in [x for x in prim["x"] if x in cc]:  # input check: a covariate with one value cannot be estimated
        k = int(cc[v].nunique())  # (e.g. prior CA measures when no CA case could be coded to a group)
        rows.append({"check": f"x_distinct_values:{v}", "value": k, "threshold": 2, "rule": ">=", "pass": k >= 2,
                     "note": "" if k >= 2 else "no variation in the model sample: check the inputs and rebuild"})
    ge = cc.groupby("group")["rc_count"].sum()
    elig = sorted(ge[ge >= f["min_group_events_for_interaction"]].index)
    rows.append({"check": "groups_eligible_for_interaction", "value": len(elig), "threshold": 2, "rule": ">=",
                 "pass": len(elig) >= 2, "note": ";".join(elig)})
    if "boundary_flag" in events:  # report only: how far boundary decisions could move the event count
        flag = pd.to_numeric(inper["boundary_flag"], errors="coerce").fillna(0).astype(int)  # CSV is read as text
        bd = inper[flag == 1]
        a = int((bd["assignment"] == "in_panel").sum())
        b = int(((bd["naics_status"] == "non_target") & bd["naics_confidence"].isin(main)).sum())
        rows.append({"check": "boundary_events_in_panel", "value": a, "threshold": None, "rule": "report", "pass": None,
                     "note": f"{len(bd)} boundary RC cases in period"})
        rows.append({"check": "total_rc_events_without_boundary", "value": total - a, "threshold": f["min_total_rc"],
                     "rule": "report", "pass": None, "note": "lower bound: every boundary case in the panel removed"})
        rows.append({"check": "boundary_cases_coded_non_target", "value": b, "threshold": None, "rule": "report",
                     "pass": None, "note": f"upper bound {total + b:.0f} if all were target and in the panel "
                                           "(county and exposure not checked)"})
    excl = events["assignment"].value_counts()
    for k, v in excl.items():
        rows.append({"check": f"rc_assignment:{k}", "value": int(v), "threshold": None, "rule": "report", "pass": None})
    return rows


def simulate(cfg, panel: pd.DataFrame, draws: int) -> tuple[pd.DataFrame, list[dict]]:
    import pyfixest as pf

    f = cfg["feasibility"]["simulation"]
    prim = resolve(cfg, {"id": cfg["models"]["primary"]["id"]})
    df, _ = select(cfg, panel, copy.deepcopy(prim))
    terms = [h["term"] for h in cfg["models"]["hypotheses"].values() if h["model"] == prim["id"]]
    fe = " + ".join(prim["fe"])
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        base = pf.fepois(f"y ~ 1 | {fe}", data=df, offset="_offset", vcov="iid")
    used = np.setdiff1d(np.arange(len(df)), np.asarray(sorted(base.sample_info.dropped_row_index), dtype=int))
    mu0 = np.zeros(len(df))
    mu0[used] = np.asarray(base.predict(type="response"), dtype=float)
    sd = df[terms].std()
    flat = [t for t in terms if not (np.isfinite(sd[t]) and sd[t] > 0)]  # reported, not simulated
    flat_rows = [{"check": f"sim_median_ci_ratio_per_sd:{t}", "value": float("inf"), "threshold": f["max_ci_ratio"],
                  "rule": "<=", "pass": False, "note": "not simulated: no variation in the model sample"} for t in flat]
    terms = [t for t in terms if t not in flat]
    if not terms:
        return pd.DataFrame(columns=["draw", "term"]), flat_rows
    z = (df[terms] - df[terms].mean()) / sd[terms]
    eta = z.to_numpy() @ np.full(len(terms), np.log(f["irr_per_sd"]))
    mu = mu0 * np.exp(eta)
    mu *= mu0.sum() / mu.sum()
    rng = np.random.default_rng(int(f["seed"]))
    rhs = " + ".join(v for v in prim["x"] if v not in flat)
    vc = {"CRV1": prim["cluster"]} if df[prim["cluster"]].nunique() >= cfg["models"]["inference"]["min_clusters"] else "hetero"
    rec = []
    sim = df.copy()
    for d in range(draws):
        sim["y"] = rng.poisson(mu)
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                fit = pf.fepois(f"y ~ {rhs} | {fe}", data=sim, offset="_offset", vcov=vc)
            t = fit.tidy()
            for term in terms:
                se = float(t.loc[term, "Std. Error"])
                b = float(t.loc[term, "Estimate"])
                rec.append({"draw": d, "term": term, "estimate": b, "se": se, "sd_x": float(sd[term]),
                            "ci_ratio_per_sd": float(np.exp(2 * 1.959963984540054 * se * sd[term])),
                            "covers_truth": abs(b * sd[term] - np.log(f["irr_per_sd"])) <= 1.959963984540054 * se * sd[term],
                            "significant": float(t.loc[term, "Pr(>|t|)"]) < cfg["models"]["inference"]["alpha"]})
        except Exception as exc:
            rec.append({"draw": d, "term": "ERROR", "error": str(exc)})
    sims = pd.DataFrame(rec)
    rows = []
    for term in terms:
        s = sims[sims["term"] == term]
        med = float(s["ci_ratio_per_sd"].median()) if len(s) else np.inf
        rows.append({"check": f"sim_median_ci_ratio_per_sd:{term}", "value": med, "threshold": f["max_ci_ratio"], "rule": "<=",
                     "pass": med <= f["max_ci_ratio"],
                     "note": f"power={s['significant'].mean():.2f}, coverage={s['covers_truth'].mean():.2f}, draws={len(s)}, "
                             f"true IRR/SD={f['irr_per_sd']}"})
    return sims, flat_rows + rows


def descriptives(cfg, panel: pd.DataFrame, cases: pd.DataFrame) -> dict[str, pd.DataFrame]:
    prim = resolve(cfg, {"id": cfg["models"]["primary"]["id"]})
    xq = [v for v in prim["x"] if not v.startswith(TIERED)]
    lo, hi = qparse(cfg["scope"]["outcome_start"]), qparse(cfg["scope"]["outcome_end"])
    rc = cases[(cases["case_type"] == "RC") & cases["qi"].between(lo, hi)]
    out = {
        "events_by_year_role": panel.groupby(["year", "core_adjacent"])["rc_count"].sum().unstack(fill_value=0).reset_index(),
        "events_by_state_group": panel.pivot_table(index="state", columns="group", values="rc_count", aggfunc="sum",
                                                   fill_value=0).reset_index(),
        "x_missing_by_group": panel.groupby("group")[xq].apply(lambda d: d.isna().mean()).reset_index(),
        "x_distribution": panel[prim["x"]].describe(percentiles=[.05, .25, .5, .75, .95]).T.reset_index(),
        "rc_coding_funnel": rc.groupby(["naics_status", "naics_confidence", "county_confidence"]).size()
                              .rename("n").reset_index(),
        "cells": pd.DataFrame({"rows": [len(panel)], "cells": [panel[["area", "group"]].drop_duplicates().shape[0]],
                               "quarters": [panel["qi"].nunique()], "zero_share": [float((panel["rc_count"] == 0).mean())]}),
    }
    return out


def classify(cfg, rows: list[dict]) -> list[dict]:
    f = cfg["feasibility"]
    for r in rows:
        base = r["check"].split(":")[0]
        if r["rule"] not in (">=", "<="):
            r["action"], r["remedy"] = "report", ""
        elif base in f["warnings"]:
            r["action"], r["remedy"] = "warn", ""
        elif base == "x_distinct_values":
            r["action"], r["remedy"] = "block", "inputs"
        elif base == f["h4_condition"]:
            r["action"], r["remedy"] = "condition", ""
        else:
            r["action"], r["remedy"] = "block", f["remedies"].get(base, "aggregation")
    return rows


def review_share(cfg, cases: pd.DataFrame) -> dict:
    lo, hi = qparse(cfg["scope"]["outcome_start"]), qparse(cfg["scope"]["outcome_end"])
    rc = cases[(cases["case_type"] == "RC") & cases["qi"].between(lo, hi)]
    done = int((rc["naics_reviewed"] == 1).sum()) if "naics_reviewed" in rc else 0
    return {"check": "rc_review_complete_share", "value": done / len(rc) if len(rc) else 0.0, "threshold": None,
            "rule": "report", "pass": None, "note": f"{done}/{len(rc)} RC cases in period reviewed"}


def recommend(cfg, rows: list[dict]) -> str:
    plan = cfg["panel"]["plan"]
    order = cfg["feasibility"]["simplification_order"]
    block = [r for r in rows if r.get("action") == "block" and r["pass"] is False]
    coding = [r["check"] for r in block if r["remedy"] == "coding"]
    agg = [r["check"] for r in block if r["remedy"] == "aggregation"]
    inputs = [r["check"] for r in block if r["remedy"] == "inputs"]
    warn = [r["check"] for r in rows if r.get("action") == "warn" and r["pass"] is False]
    cond = [r for r in rows if r.get("action") == "condition" and r["pass"] is False]
    rev = next((r for r in rows if r["check"] == "rc_review_complete_share"), None)
    out = [] if block else [f"All blocking stop rules pass for Plan {plan}. Proceed to freeze."]
    if inputs:
        out.append(f"Input checks fail: {', '.join(inputs)}. A covariate without variation points to missing or incomplete inputs (prior CA measures need CA cases coded to a group, which uses the OSHA ITA files); fix the inputs, rebuild and rerun feasibility.")
    if coding:
        if rev is not None and rev["value"] >= 1:
            out.append(f"Coding-limited rules fail with every RC case in the period reviewed: {', '.join(coding)}. "
                       f"Aggregation cannot change event counts or the classified share; the pre-specified fallback is "
                       f"'{order[-1]}'.")
        else:
            out.append(f"Coding-limited rules fail: {', '.join(coding)}. Aggregation cannot fix these; review the remaining "
                       f"RC cases ({rev['note'] if rev else 'review status unknown'}) and rerun feasibility.")
    if agg:
        step = {"A": order[0], "B": order[1], "C": order[2]}.get(plan, order[-1])
        out.append(f"Aggregation-fixable rules fail for Plan {plan}: {', '.join(agg)}. Pre-specified next simplification: "
                   f"'{step}'. Change panel.plan (or the grouping) in config/prereg.yaml, record it in the changelog and in "
                   "docs/DATA_ACCESS_LOG.md, rebuild the panel and rerun feasibility before freezing.")
    if warn:
        out.append(f"Warnings (do not block the freeze): {', '.join(warn)}. Leave-one-state-out and group-exclusion "
                   "results are reported in the main text.")
    for r in cond:
        out.append(f"H4 condition not met ({r['value']} groups with at least "
                   f"{cfg['feasibility']['min_group_events_for_interaction']} events; 2 needed): H4 is reported as not "
                   "estimable. This does not block the freeze.")
    return " ".join(out)


def run(cfg, draws: int | None = None) -> pd.DataFrame:
    panel = pd.read_parquet(panel_path(cfg))
    events = pd.read_csv(p(cfg, "outputs", "review", f"rc_event_assignment_plan{cfg['panel']['plan']}.csv"), dtype=str)
    cases = pd.read_parquet(p(cfg, "interim", "cases_coded.parquet"))
    rows = stop_rules(cfg, panel, events)
    n = int(draws if draws is not None else cfg["feasibility"]["simulation"]["draws"])
    if n > 0 and panel["rc_count"].sum() > 0:
        sims, sim_rows = simulate(cfg, panel, n)
        rows += sim_rows
        write_table(sims, p(cfg, "outputs", "feasibility", "simulation_draws.csv"))
    rows = classify(cfg, rows + [review_share(cfg, cases)])
    res = pd.DataFrame(rows).assign(plan=cfg["panel"]["plan"], prereg_status=cfg["meta"]["status"])
    write_table(res, p(cfg, "outputs", "feasibility", "feasibility_checks.csv"))
    for name, d in descriptives(cfg, panel, cases).items():
        write_table(d, p(cfg, "outputs", "feasibility", f"desc_{name}.csv"))
    rec = recommend(cfg, rows)
    md = ["# Feasibility report", "", f"Plan: {cfg['panel']['plan']}  ", f"Simulation draws: {n}", "",
          "| check | value | threshold | pass | action | remedy | note |", "|---|---|---|---|---|---|---|"]
    for r in rows:
        v = f"{r['value']:.4g}" if isinstance(r["value"], float) else r["value"]
        md.append(f"| {r['check']} | {v} | {r.get('threshold', '')} | {r.get('pass', '')} | {r['action']} | "
                  f"{r['remedy']} | {r.get('note', '') or ''} |")
    md += ["", "## Decision", "", rec, ""]
    p(cfg, "outputs", "feasibility", "feasibility_report.md").write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md))
    return res


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--draws", type=int, default=None)
    cfg = load_config()
    run(cfg, ap.parse_args().draws)
    return 0


if __name__ == "__main__":
    sys.exit(main())
