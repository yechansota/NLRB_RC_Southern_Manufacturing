"""Descriptive analysis: the stop-rule fallback when regression is not feasible (protocol section 7).

    python -m src.descriptive [--allow-unfrozen]

Runs instead of src.models when the freeze records analysis_mode "descriptive". Counts, exposure and rates only:
no model, test, p-value or interval is computed. Tables go to outputs/descriptive/ (cell-level aggregates, no
employer columns):

    overview.csv          events, cells, establishment-quarters and rate, per outcome; events in cells with
                          missing growth covariates; RC + RM from the Cemex split
    events_by_year.csv    events by year and industry group
    events_by_state.csv   events by state and industry group
    covariates.csv        per covariate: cells observed, share of events in observed cells, establishment-weighted
                          and event-weighted means
    rate_by_bin.csv       per covariate and outcome: bins (quintiles, or 0 / 1 / 2+ for counts, plus "missing"),
                          cells, establishment-quarters, events and rate per `rate_per` establishment-quarters
    descriptive_report.md the tables above in one file
"""
from __future__ import annotations

import argparse
import sys

import numpy as np
import pandas as pd

from .config import load_config, p
from .models import panel_path
from .utils import qparse, write_table


def period(cfg, panel: pd.DataFrame) -> pd.DataFrame:
    lo, hi = qparse(cfg["scope"]["outcome_start"]), qparse(cfg["scope"]["outcome_end"])
    return panel[(panel["qi"] >= lo) & (panel["qi"] <= hi)].copy()


def bins(cfg, x: pd.Series, count: bool) -> pd.Series:
    """Bin labels for one covariate; observed values only, missing cells get "missing"."""
    out = pd.Series("missing", index=x.index, dtype=object)
    obs = x.notna()
    if count:
        v = x[obs].astype(float)
        out[obs] = np.where(v <= 0, "0", np.where(v < 2, "1", "2+"))
        return out
    k = int(cfg["descriptive"]["continuous_bins"])
    if obs.sum() >= k:
        q = pd.qcut(x[obs].rank(method="first"), k, labels=[f"Q{i}" for i in range(1, k + 1)])
        out[obs] = q.astype(str)
    else:
        out[obs] = "all observed"
    return out


def bin_order(labels) -> list[str]:
    order = ["0", "1", "2+", *[f"Q{i}" for i in range(1, 21)], "all observed", "missing"]
    return [b for b in order if b in set(labels)]


def tables(cfg, panel: pd.DataFrame) -> dict[str, pd.DataFrame]:
    s = cfg["descriptive"]
    d = period(cfg, panel)
    exp_col, per = s["exposure"], float(s["rate_per"])
    outcomes = [o for o in s["outcomes"] if o in d]
    covs = [c for c in s["covariates"] if c in d]
    expo = d[exp_col].astype(float)
    rate = lambda ev, ex: (per * ev / ex) if ex > 0 else np.nan
    growth = [c for c in ("emp_growth_l1", "wage_growth_l1") if c in d]
    miss_g = d[growth].isna().any(axis=1) if growth else pd.Series(False, index=d.index)
    rows = []
    for o in outcomes:
        ev = float(d[o].sum())
        rows.append({"measure": f"{o}: events", "value": ev})
        rows.append({"measure": f"{o}: events in cells with missing growth covariates", "value": float(d.loc[miss_g, o].sum())})
    rows += [{"measure": "cells (county or state x group x period)", "value": float(len(d))},
             {"measure": "establishment-quarters (sum of establishments at t-1)", "value": float(expo.sum())}]
    for o in outcomes:
        rows.append({"measure": f"{o}: petitions per {per:,.0f} establishment-quarters",
                     "value": rate(float(d[o].sum()), float(expo.sum()))})
    pc = s.get("post_cemex_outcome")
    if pc and pc in d:
        post = d["qi"] >= qparse(cfg["scope"]["cemex_split"])
        rows.append({"measure": f"{pc}: events from {cfg['scope']['cemex_split']}", "value": float(d.loc[post, pc].sum())})
        if "rc_count" in d:
            rows.append({"measure": f"rc_count: events from {cfg['scope']['cemex_split']}",
                         "value": float(d.loc[post, "rc_count"].sum())})
    out = {"overview": pd.DataFrame(rows)}
    main = outcomes[0] if outcomes else "rc_count"
    out["events_by_year"] = d.pivot_table(index="year", columns="group", values=main, aggfunc="sum",
                                          fill_value=0).reset_index()
    out["events_by_state"] = d.pivot_table(index="state", columns="group", values=main, aggfunc="sum",
                                           fill_value=0).reset_index()
    crow, brow = [], []
    for c in covs:
        x = d[c].astype(float)
        obs = x.notna()
        ev = d[main].astype(float)
        crow.append({"covariate": c, "cells": int(len(d)), "cells_observed": int(obs.sum()),
                     "events": float(ev.sum()), "events_in_observed_cells": float(ev[obs].sum()),
                     "establishment_weighted_mean": float(np.average(x[obs], weights=expo[obs]))
                     if obs.any() and expo[obs].sum() > 0 else np.nan,
                     "event_weighted_mean": float(np.average(x[obs], weights=ev[obs])) if ev[obs].sum() > 0 else np.nan})
        lab = bins(cfg, x, c in s["count_covariates"])
        for o in outcomes:
            g = pd.DataFrame({"bin": lab, "x": x, "ex": expo, "y": d[o].astype(float)}).groupby("bin")
            agg = g.agg(cells=("y", "size"), x_min=("x", "min"), x_max=("x", "max"), establishment_quarters=("ex", "sum"),
                        events=("y", "sum"))
            for b in bin_order(agg.index):
                r = agg.loc[b]
                brow.append({"covariate": c, "outcome": o, "bin": b, "x_min": r["x_min"], "x_max": r["x_max"],
                             "cells": int(r["cells"]), "establishment_quarters": float(r["establishment_quarters"]),
                             "events": float(r["events"]),
                             "rate_per_" + str(int(per)): rate(float(r["events"]), float(r["establishment_quarters"]))})
    out["covariates"] = pd.DataFrame(crow)
    out["rate_by_bin"] = pd.DataFrame(brow)
    return out


PLAIN_COLUMNS = {"year"}


def fmt_number(v, column: str = "") -> str:
    """Plain notation for the report: thousands separators for whole numbers of 1,000 or more, four significant
    digits otherwise; never scientific notation. Years are left as they are."""
    if v is None or (not isinstance(v, str) and pd.isna(v)):
        return ""
    if isinstance(v, (bool, np.bool_)) or not isinstance(v, (int, float, np.integer, np.floating)):
        return str(v)
    if column in PLAIN_COLUMNS:
        return str(int(v)) if float(v).is_integer() else str(v)
    x = float(v)
    if not np.isfinite(x):
        return str(v)
    if x.is_integer() or abs(x) >= 1000:
        return f"{x:,.0f}"
    return np.format_float_positional(x, precision=4, unique=False, fractional=False, trim="-")


def md_table(d: pd.DataFrame) -> str:
    if d.empty:
        return "(empty)"
    cols = list(map(str, d.columns))
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    lines += ["| " + " | ".join(fmt_number(v, c) for v, c in zip(r, cols)) + " |" for r in d.itertuples(index=False)]
    return "\n".join(lines)


def report(cfg, out: dict[str, pd.DataFrame]) -> str:
    md = ["# Descriptive results", "",
          f"Prereg status: {cfg['meta']['status']} · analysis mode: {cfg['meta'].get('analysis_mode')}  ",
          "Stop-rule fallback (protocol section 7): counts, exposure and rates only. No model, test, p-value or interval "
          "is computed, and differences between bins are not evidence of an effect.", ""]
    for name, d in out.items():
        md += [f"## {name}", "", md_table(d), ""]
    return "\n".join(md)


def run(cfg) -> dict[str, pd.DataFrame]:
    panel = pd.read_parquet(panel_path(cfg))
    out = tables(cfg, panel)
    for name, d in out.items():
        write_table(d.assign(prereg_status=cfg["meta"]["status"]), p(cfg, "outputs", "descriptive", f"{name}.csv"))
    p(cfg, "outputs", "descriptive", "descriptive_report.md").write_text(report(cfg, out), encoding="utf-8")
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--allow-unfrozen", action="store_true")
    args = ap.parse_args()
    cfg = load_config()
    frozen = cfg["meta"]["status"] == "frozen"
    if not frozen and not args.allow_unfrozen:
        print("prereg.yaml is not frozen: run scripts/freeze.py --descriptive first (or --allow-unfrozen for a dry run)")
        return 1
    if frozen and cfg["meta"].get("analysis_mode") != "descriptive":
        print("the freeze recorded analysis_mode confirmatory: run src.models instead")
        return 1
    out = run(cfg)
    print(out["overview"].to_string(index=False))
    print("tables:", ", ".join(out), "-> outputs/descriptive/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
