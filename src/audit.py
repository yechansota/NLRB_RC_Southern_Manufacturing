"""Cross-path audit of derived outputs (recomputes key quantities by an independent route).

    python -m src.audit
"""
from __future__ import annotations

import sys

import numpy as np
import pandas as pd

from .config import load_config, p
from .models import panel_path
from .utils import sha256, write_table


def check(name: str, ok: bool, detail: str = "") -> dict:
    return {"check": name, "pass": bool(ok), "detail": detail}


def freeze_state(cfg) -> list[dict]:
    rec = p(cfg, "outputs", "freeze_record.md")
    if cfg["meta"]["status"] != "frozen" or not rec.exists():
        return [check("prereg_frozen", False, f"status={cfg['meta']['status']}; outputs are not confirmatory")]
    text = rec.read_text(encoding="utf-8")
    same = sha256(cfg["_config_path"]) in text
    return [check("prereg_frozen", True, cfg["meta"]["frozen_at_utc"]), check("prereg_hash_matches_freeze_record", same)]


def event_reconciliation(cfg, panel) -> list[dict]:
    ev = pd.read_csv(p(cfg, "outputs", "review", f"rc_event_assignment_plan{cfg['panel']['plan']}.csv"), dtype=str)
    n_in = int((ev["assignment"] == "in_panel").sum())
    tot = float(panel["rc_count"].sum())
    return [check("rc_in_panel_equals_panel_sum", n_in == int(round(tot)), f"assignment={n_in}, panel={tot:.0f}")]


def lag_alignment(cfg, panel, n=300, seed=1) -> list[dict]:
    if cfg["panel"]["plan"] != "A":
        return [check("lag_alignment", True, "skipped (plan is not A)")]
    qm = pd.read_parquet(p(cfg, "interim", "qcew_master.parquet"))
    qm = qm[qm["level"] == "county"].set_index(["area_fips", "group", "qi"])
    s = panel[panel["emp_growth_l1"].notna()]
    s = s.sample(min(n, len(s)), random_state=seed)
    diffs, odiffs = [], []
    for r in s.itertuples(index=False):
        e1 = qm["emp"].get((r.area, r.group, r.qi - 1))
        e5 = qm["emp"].get((r.area, r.group, r.qi - 5))
        diffs.append(abs(np.log(e1) - np.log(e5) - r.emp_growth_l1))
        odiffs.append(abs(np.log(qm["estab"].get((r.area, r.group, r.qi - 1))) - r.log_estab_l1))
    return [check("emp_growth_l1_equals_log_emp_t1_minus_t5", np.nanmax(diffs) < 1e-9, f"max |diff|={np.nanmax(diffs):.2e}, n={len(s)}"),
            check("offset_equals_log_estab_t1", np.nanmax(odiffs) < 1e-9, f"max |diff|={np.nanmax(odiffs):.2e}")]


def prior_window(cfg, panel, n=300, seed=2) -> list[dict]:
    if cfg["panel"]["plan"] != "A":
        return [check("prior_ca_window", True, "skipped (plan is not A)")]
    cases = pd.read_parquet(p(cfg, "interim", "cases_coded.parquet"))
    main = cfg["naics_coding"]["main_tiers"]
    ca = cases[(cases["case_type"] == "CA") & (cases["ca_a13"] == 1) & (cases["naics_status"] == "target")
               & cases["naics_confidence"].isin(main) & cases["county_confidence"].isin(cfg["geography"]["main_tiers"])]
    ca = ca.dropna(subset=["qi"]).assign(qi=lambda d: d["qi"].astype(int))
    s = panel.sample(min(n, len(panel)), random_state=seed)
    bad = bad_any = bad_emp = 0
    for r in s.itertuples(index=False):
        m = ca[(ca["county_fips"] == r.area) & (ca["industry_group"] == r.group) & ca["qi"].between(r.qi - 4, r.qi - 1)]
        emp = m["employer_key"].where(m["employer_key"].fillna("") != "", m["case_number"]).nunique()
        bad += int(len(m) != r.prior_ca_a13_4q)
        bad_any += int(float(len(m) > 0) != r.prior_ca_a13any_4q)
        bad_emp += int(emp != r.prior_ca_a13emp_4q)
    return [check("prior_ca_a13_4q_recount", bad == 0, f"mismatches={bad} of {len(s)}"),
            check("prior_ca_a13any_4q_recount", bad_any == 0, f"mismatches={bad_any} of {len(s)}"),
            check("prior_ca_a13emp_4q_recount", bad_emp == 0, f"mismatches={bad_emp} of {len(s)}")]


def model_rules(cfg) -> list[dict]:
    path = p(cfg, "outputs", "models", "model_summary.csv")
    if not path.exists():
        return [check("models_present", False, "run src.models")]
    m = pd.read_csv(path, dtype=str).fillna("")
    county_fe = m[m["fe"].str.contains("county_fips")]
    leak = county_fe[county_fe["x"].str.contains(r"\bprior_rc_4q\b", regex=True)]
    hyp = pd.read_csv(p(cfg, "outputs", "models", "hypotheses.csv"), dtype=str).fillna("")
    errs = m[m["error"] != ""]
    return [check("no_prior_rc_in_county_fe_models", leak.empty, ";".join(leak["spec_id"])),
            check("all_hypotheses_estimated", (hyp["error"] == "").all() and (hyp["test"] != "not estimated").all(),
                  ";".join(hyp.loc[hyp["error"] != "", "hypothesis"])),
            check("specifications_without_error", errs.empty, f"{len(errs)} with errors: " + ";".join(errs["spec_id"])),
            check("model_outputs_from_frozen_prereg", (m["prereg_status"] == "frozen").all(), "")]


def descriptive_rules(cfg, panel) -> list[dict]:
    path = p(cfg, "outputs", "descriptive", "rate_by_bin.csv", mkdir=False)
    if not path.exists():
        return [check("descriptive_outputs_present", False, "run src.descriptive")]
    rb = pd.read_csv(path)
    from .descriptive import period
    d = period(cfg, panel)
    out = [check("descriptive_outputs_present", True)]
    for o in cfg["descriptive"]["outcomes"]:
        if o not in d:
            continue
        tot = float(d[o].sum())
        sums = rb[rb["outcome"] == o].groupby("covariate")["events"].sum()
        out.append(check(f"bins_add_up_to_events:{o}", bool(np.allclose(sums.to_numpy(), tot)),
                         f"panel={tot:.0f}; bins={sorted(set(sums.round(0)))}"))
    cols = {c.lower() for f in p(cfg, "outputs", "descriptive", mkdir=False).glob("*.csv") for c in pd.read_csv(f, nrows=0)}
    inference = {"p", "p_value", "pvalue", "se", "std_error", "estimate", "irr", "lo", "hi", "ci_lo", "ci_hi", "t", "z"}
    out.append(check("no_inference_in_descriptive_outputs", not (cols & inference), ";".join(sorted(cols & inference))))
    return out


def no_unit_level_outputs(cfg) -> list[dict]:
    bad = []
    for sub in ("models", "validation", "figures_data", "feasibility", "descriptive"):
        for f in p(cfg, "outputs", sub, mkdir=False).glob("*.csv"):
            cols = pd.read_csv(f, nrows=0).columns.str.lower()
            if any(c.startswith(("employer", "case_name", "facility")) for c in cols):
                bad.append(f.name)
    return [check("no_employer_level_columns_in_published_outputs", not bad, ";".join(bad))]


def run(cfg) -> pd.DataFrame:
    panel = pd.read_parquet(panel_path(cfg))
    descriptive = cfg["meta"].get("analysis_mode") == "descriptive" or cfg.get("_descriptive", False)
    rows = [*freeze_state(cfg), *event_reconciliation(cfg, panel), *lag_alignment(cfg, panel), *prior_window(cfg, panel),
            *(descriptive_rules(cfg, panel) if descriptive else model_rules(cfg)), *no_unit_level_outputs(cfg)]
    out = pd.DataFrame(rows)
    write_table(out, p(cfg, "outputs", "audit", "audit_report.csv"))
    return out


def main() -> int:
    cfg = load_config()
    cfg["_descriptive"] = "--descriptive" in sys.argv[1:]
    out = run(cfg)
    print(out.to_string(index=False))
    hard = out[~out["check"].isin(["prereg_frozen", "model_outputs_from_frozen_prereg"])]
    return 0 if hard["pass"].all() else 1


if __name__ == "__main__":
    sys.exit(main())
