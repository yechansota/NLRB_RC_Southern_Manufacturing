"""Build the analysis panel (Plan A county x group x quarter; Plan B annual; Plan C state x group x quarter).

    python -m src.panel [--plan A|B|C]
"""
from __future__ import annotations

import argparse
import sys

import numpy as np
import pandas as pd

from .config import load_config, p
from .utils import qlabel, qparse, write_table

TIER_SETS = {
    "": {"naics": ["High", "Medium"], "county": ["High", "Medium"]},
    "_h": {"naics": ["High"], "county": ["High", "Medium"]},
    "_hml": {"naics": ["High", "Medium", "Low"], "county": ["High", "Medium", "Low"]},
}
XCOLS = ["estab", "log_estab", "log_emp", "emp", "emp_growth", "emp_growth_pct", "wage_growth", "wage_growth_pct",
         "real_wage_growth", "real_wage_growth_ratio", "real_wage_decline", "real_wage_growth_div",
         "estab_growth", "jump_flag", "disclosed", "aww", "real_aww", "infl"]
CA_TYPES = ("all", "a13", "a5", "union")
IMPUTABLE = ["emp_growth_l1", "emp_growth_pct_l1", "wage_growth_l1", "wage_growth_pct_l1", "real_wage_growth_l1",
             "real_wage_growth_ratio_l1", "real_wage_decline_l1", "real_wage_growth_div_l1", "real_wage_decline_count_4q"]


def shift(df: pd.DataFrame, keys: list[str], cols: list[str], k: int, suffix: str) -> pd.DataFrame:
    sh = df[[*keys, "qi", *cols]].copy()
    sh["qi"] = sh["qi"] + k
    return df.merge(sh.rename(columns={c: c + suffix for c in cols}), on=[*keys, "qi"], how="left")


def econ_features(cfg, qm: pd.DataFrame, cpi: pd.DataFrame) -> pd.DataFrame:
    keys = ["area_fips", "group"]
    d = qm[[*keys, "state", "qi", "year", "qtr", "estab", "emp", "aww", "disclosed"]].copy()
    d = shift(d, keys, ["estab", "emp", "aww"], 4, "_l4")
    pos = lambda s: s.where(s > 0)
    d["log_estab"] = np.log(pos(d["estab"]))
    d["log_emp"] = np.log(pos(d["emp"]))
    d["emp_growth"] = np.log(pos(d["emp"])) - np.log(pos(d["emp_l4"]))
    d["emp_growth_pct"] = d["emp"] / pos(d["emp_l4"]) - 1
    d["wage_growth"] = np.log(pos(d["aww"])) - np.log(pos(d["aww_l4"]))
    d["wage_growth_pct"] = d["aww"] / pos(d["aww_l4"]) - 1
    d["estab_growth"] = np.log(pos(d["estab"])) - np.log(pos(d["estab_l4"]))
    d["jump_flag"] = ((d["estab_growth"].abs() > cfg["qcew"]["jump_flag_abs_log"]) & (d["qtr"] == 1)).astype(int)
    nat = cpi[cpi["series"] == cfg["cpi"]["primary"]].set_index("qi")
    d["infl"] = d["qi"].map(nat["infl_yoy"])
    d["infl_log"] = d["qi"].map(nat["infl_yoy_log"])
    d["real_aww"] = d["aww"] * d["qi"].map(nat["deflator"])
    d["real_wage_growth"] = d["wage_growth"] - d["infl_log"]
    d["real_wage_growth_ratio"] = (1 + d["wage_growth_pct"]) / (1 + d["infl"]) - 1
    d["real_wage_decline"] = (d["real_wage_growth_ratio"] < 0).astype(float).where(d["real_wage_growth_ratio"].notna())
    div = cpi.set_index(["series", "qi"])["infl_yoy_log"]
    first = qparse(cfg["cpi"]["division_first_quarter"]) + 4
    dser = d["state"].map(cfg["cpi"]["division_of_state"])
    d["infl_div_log"] = [div.get((s, q), np.nan) if q >= first else np.nan for s, q in zip(dser, d["qi"])]
    d["real_wage_growth_div"] = d["wage_growth"] - d["infl_div_log"]
    return d


def decline_count(feat: pd.DataFrame, keys: list[str]) -> pd.DataFrame:
    base = feat[[*keys, "qi"]].copy()
    vals = []
    for j in range(1, 5):
        sh = feat[[*keys, "qi", "real_wage_decline"]].assign(qi=feat["qi"] + j)
        vals.append(base.merge(sh, on=[*keys, "qi"], how="left")["real_wage_decline"].to_numpy(dtype=float))
    arr = np.vstack(vals)
    base["real_wage_decline_count_4q"] = np.where(np.isnan(arr).any(axis=0), np.nan, np.nansum(arr, axis=0))
    return base


def lag1(cfg, feat: pd.DataFrame, t_lo: int, t_hi: int) -> pd.DataFrame:
    keys = ["area_fips", "group"]
    out = feat[[*keys, "qi", *XCOLS]].assign(qi=feat["qi"] + 1).rename(columns={c: c + "_l1" for c in XCOLS})
    out = out[(out["qi"] >= t_lo) & (out["qi"] <= t_hi)]
    return out.merge(decline_count(feat, keys), on=[*keys, "qi"], how="left")


def tier_frames(cases: pd.DataFrame, geo: str):
    loc = "county_fips" if geo == "county" else "unit_state"
    tgt = cases[(cases["naics_status"] == "target") & cases["qi"].notna()].dropna(subset=[loc]).copy()
    tgt["qi"] = tgt["qi"].astype(int)
    tgt = tgt.rename(columns={loc: "area", "industry_group": "group"})
    for suf, spec in TIER_SETS.items():
        m = tgt["naics_confidence"].isin(spec["naics"])
        if geo == "county":
            m &= tgt["county_confidence"].isin(spec["county"])
        yield suf, tgt[m]


def case_counts(cases: pd.DataFrame, geo: str) -> pd.DataFrame:
    k = ["area", "group", "qi"]
    frames = []
    for suf, t in tier_frames(cases, geo):
        rc, ca = t[t["case_type"] == "RC"], t[t["case_type"] == "CA"]
        parts = {
            "rc_count": rc.groupby(k).size(),
            "rc_unique_employer": rc.groupby(k)["employer_key"].nunique(),
            "rc_episode": rc[rc["episode_id"] == rc["case_number"]].groupby(k).size(),
            "rc_new": rc[rc["addon_flag"] == 0].groupby(k).size(),
            "rc_rm_count": t[t["case_type"].isin(["RC", "RM"])].groupby(k).size(),
            "rc_count_nobd": rc[rc["boundary_flag"] == 0].groupby(k).size() if "boundary_flag" in rc else rc.groupby(k).size(),
            "rc_unit_emp": rc.groupby(k)["unit_employees"].sum(min_count=1),
            "uaw_rc_count": rc[rc["uaw_flag"] == 1].groupby(k).size(),
            "rc_single_site": rc[rc["multi_site"] == 0].groupby(k).size(),
            **{f"ca_{c}": (ca if c == "all" else ca[ca[f"ca_{c}"] == 1]).groupby(k).size() for c in CA_TYPES},
        }
        frames.append(pd.DataFrame(parts).add_suffix(suf))
    return pd.concat(frames, axis=1).fillna(0).reset_index()


def ca_employer_windows(cases: pd.DataFrame, geo: str, cells: pd.DataFrame, qi_lo: int, qi_hi: int,
                        windows: list[int]) -> pd.DataFrame:
    k = ["area", "group", "qi"]
    out = cells[k].drop_duplicates()
    for suf, t in tier_frames(cases, geo):
        ca = t[(t["case_type"] == "CA") & (t["ca_a13"] == 1) & t["qi"].between(qi_lo, qi_hi)]
        key = ca["employer_key"].where(ca["employer_key"].fillna("") != "", ca["case_number"])
        ca = ca[["area", "group", "qi"]].assign(employer=key)
        for w in windows:
            e = pd.concat([ca.assign(qi=ca["qi"] + j) for j in range(1, w + 1)], ignore_index=True).drop_duplicates()
            out = out.merge(e.groupby(k).size().rename(f"prior_ca_a13emp_{w}q{suf}").reset_index(), on=k, how="left")
    return out


def prior_windows(counts: pd.DataFrame, cells: pd.DataFrame, qi_lo: int, qi_hi: int, cols: list[str],
                  windows: list[int]) -> pd.DataFrame:
    cells = cells[["area", "group"]].drop_duplicates().reset_index(drop=True).assign(cell=lambda d: range(len(d)))
    qs = np.arange(qi_lo, qi_hi + 1)
    c = counts.merge(cells, on=["area", "group"], how="inner")
    c = c[(c["qi"] >= qi_lo) & (c["qi"] <= qi_hi)]
    grid = pd.MultiIndex.from_product([cells["cell"], qs], names=["cell", "qi"]).to_frame(index=False)
    t = np.arange(len(qs))
    for col in cols:
        mat = np.zeros((len(cells), len(qs)))
        np.add.at(mat, (c["cell"].to_numpy(), (c["qi"] - qi_lo).to_numpy()), c[col].to_numpy(dtype=float))
        cs = np.concatenate([np.zeros((len(cells), 1)), np.cumsum(mat, axis=1)], axis=1)
        for w in windows:
            val = cs[:, t] - cs[:, np.clip(t - w, 0, None)]
            val[:, (t - w) < 0] = np.nan
            grid[f"prior_{col}_{w}q"] = val.reshape(-1)
    return grid.merge(cells, on="cell").drop(columns="cell")


def other_county_windows(counts: pd.DataFrame, panel: pd.DataFrame, qi_lo: int, qi_hi: int, w: int) -> pd.DataFrame:
    """a13 charges in the same state and group over [t-w, t-1], summed over all counties (own county subtracted later).

    Built from charges, not from panel rows, so counties without a panel cell still count. Needs no outcome
    information: unlike excluding the petitioned employer's own charges, it is defined for every cell.
    """
    cols = [f"ca_a13{suf}" for suf in TIER_SETS]
    st = counts.assign(area=counts["area"].str[:2]).groupby(["area", "group", "qi"], as_index=False)[cols].sum()
    cells = panel[["area", "group"]].assign(area=panel["area"].str[:2]).drop_duplicates()
    sw = prior_windows(st, cells, qi_lo, qi_hi, cols, [w])
    sw = sw.rename(columns={f"prior_{c}_{w}q": f"st_{c}_{w}q" for c in cols}).rename(columns={"area": "st"})
    out = panel[["area", "group", "qi"]].drop_duplicates().assign(st=lambda d: d["area"].str[:2])
    return out.merge(sw, on=["st", "group", "qi"], how="left").drop(columns="st")


def assemble(cfg, geo: str = "county") -> tuple[pd.DataFrame, pd.DataFrame]:
    sc = cfg["scope"]
    t_lo, t_hi, h_lo = qparse(sc["outcome_start"]), qparse(sc["outcome_end"]), qparse(sc["history_start"])
    qm_all = pd.read_parquet(p(cfg, "interim", "qcew_master.parquet"))
    cpi = pd.read_parquet(p(cfg, "interim", "cpi_quarterly.parquet"))
    cases = pd.read_parquet(p(cfg, "interim", "cases_coded.parquet"))
    st = qm_all[qm_all["level"] == "state"].assign(area_fips=lambda d: d["state"])
    st_l1 = lag1(cfg, econ_features(cfg, st, cpi), t_lo, t_hi)
    if geo == "county":
        qm = qm_all[(qm_all["level"] == "county") & (qm_all["unknown_county"] == 0)]
        panel = lag1(cfg, econ_features(cfg, qm, cpi), t_lo, t_hi)
    else:
        panel = st_l1.copy()
    panel = panel[panel["estab_l1"] > 0].rename(columns={"area_fips": "area"})

    inv = {v: k for k, v in sc["state_fips"].items()}
    panel["state"] = panel["area"].str[:2].map(inv) if geo == "county" else panel["area"]
    stx = st_l1[["area_fips", "group", "qi", *IMPUTABLE]]
    stx = stx.rename(columns={"area_fips": "state", **{c: c + "_state" for c in IMPUTABLE}})
    panel = panel.merge(stx, on=["state", "group", "qi"], how="left")

    counts = case_counts(cases, geo)
    ocols = [c for c in counts.columns if c not in ("area", "group", "qi")]
    panel = panel.merge(counts[(counts["qi"] >= t_lo) & (counts["qi"] <= t_hi)], on=["area", "group", "qi"], how="left")
    panel[ocols] = panel[ocols].fillna(0)
    windows = sorted(set(cfg["panel"]["ca_windows"]) | {int(cfg["panel"]["rc_window"])})
    hist = [c for c in ocols if c.startswith(("ca_", "rc_count"))]
    pw = prior_windows(counts, panel, h_lo, t_hi, hist, windows)
    panel = panel.merge(pw, on=["area", "group", "qi"], how="left")
    emp = ca_employer_windows(cases, geo, panel, h_lo, t_hi, cfg["panel"]["ca_windows"])
    panel = panel.merge(emp, on=["area", "group", "qi"], how="left")
    rw = int(cfg["panel"]["rc_window"])
    if geo == "county":
        panel = panel.merge(other_county_windows(counts, panel, h_lo, t_hi, rw), on=["area", "group", "qi"], how="left")
    new = {}
    for suf in TIER_SETS:
        new[f"rc_any{suf}"] = (panel[f"rc_count{suf}"] > 0).astype(int)
        new[f"prior_rc_{rw}q{suf}"] = panel[f"prior_rc_count{suf}_{rw}q"]
        for w in cfg["panel"]["ca_windows"]:
            for t in CA_TYPES:
                new[f"prior_ca_{t}_{w}q{suf}"] = panel[f"prior_ca_{t}{suf}_{w}q"]
            a = panel[f"prior_ca_a13{suf}_{w}q"]
            new[f"prior_ca_a13any_{w}q{suf}"] = (a > 0).astype(float).where(a.notna())
            new[f"prior_ca_a13emp_{w}q{suf}"] = panel[f"prior_ca_a13emp_{w}q{suf}"].fillna(0).where(a.notna())
        # donut window [t-4, t-2]: the 4-quarter window minus quarter t-1 (S_ca_donut)
        for t in ("a13", "a5"):
            new[f"prior_ca_{t}_d24{suf}"] = panel[f"prior_ca_{t}{suf}_4q"] - panel[f"prior_ca_{t}{suf}_1q"]
        if geo == "county":  # same state and group, other counties, [t-4, t-1] (S_ca_spillover)
            new[f"prior_ca_a13_other_{rw}q{suf}"] = panel[f"st_ca_a13{suf}_{rw}q"] - panel[f"prior_ca_a13{suf}_{rw}q"]
    g = panel["emp_growth_l1"]  # S_emp_asymmetry: growth and contraction enter separately
    new["emp_growth_pos_l1"], new["emp_growth_neg_l1"] = g.clip(lower=0), g.clip(upper=0)
    groups = cfg["industries"]["groups"]
    qi = panel["qi"]
    new["county_fips"] = panel["area"] if geo == "county" else panel["state"]
    new["core_adjacent"] = panel["group"].map({g: s["role"] for g, s in groups.items()})
    new["year"], new["qtr"] = qi // 4, qi % 4 + 1
    new["yq"] = qi.map(qlabel)
    new["group_year"] = panel["group"] + "_" + new["year"].astype(str)
    new["post_cemex"] = (qi >= qparse(sc["cemex_split"])).astype(int)
    new["core_post"] = ((new["core_adjacent"] == "core") & (qi >= qparse(sc["post_campaign_start"]))).astype(int)
    new["shutdown_q"] = (new["yq"] == "2025Q4").astype(int)
    new["trend"] = qi - t_lo
    drop = [c for c in panel.columns if c.startswith(("prior_ca_", "prior_rc_count", "ca_", "st_ca_"))]
    panel = pd.concat([panel.drop(columns=drop), pd.DataFrame(new, index=panel.index)], axis=1)
    return panel, event_assignment(cfg, cases, panel, geo)


def event_assignment(cfg, cases: pd.DataFrame, panel: pd.DataFrame, geo: str) -> pd.DataFrame:
    t_lo, t_hi = qparse(cfg["scope"]["outcome_start"]), qparse(cfg["scope"]["outcome_end"])
    main = TIER_SETS[""]
    loc = "county_fips" if geo == "county" else "unit_state"
    cells = set(zip(panel["area"], panel["group"], panel["qi"]))
    rc = cases[cases["case_type"] == "RC"].copy()

    def reason(r) -> str:
        if pd.isna(r.qi) or not (t_lo <= r.qi <= t_hi):
            return "outside_outcome_period"
        if r.naics_status != "target":
            return "not_target_industry" if r.naics_status == "non_target" else "naics_unclassified"
        if r.naics_confidence not in main["naics"]:
            return "naics_low_confidence"
        if geo == "county" and r.county_confidence not in main["county"]:
            return "county_low_or_unclassified"
        if (getattr(r, loc), r.industry_group, int(r.qi)) not in cells:
            return "no_qcew_exposure_at_t_minus_1"
        return "in_panel"

    rc["assignment"] = [reason(r) for r in rc.itertuples(index=False)]
    cols = ["case_number", "date_filed", "unit_state", "county_fips", "industry_group", "naics_status",
            "naics_confidence", "county_confidence", "uaw_flag", "unit_employees", "boundary_flag", "assignment"]
    return rc[[c for c in cols if c in rc]]


def to_year(panel: pd.DataFrame) -> pd.DataFrame:
    sums = [c for c in panel.columns if c.startswith(("rc_", "uaw_rc")) and not c.startswith("rc_any")]
    first = panel[panel["qtr"] == 1].drop(columns=sums)
    tot = panel.groupby(["area", "group", "year"])[sums].sum().reset_index()
    out = first.merge(tot, on=["area", "group", "year"], how="left")
    for suf in TIER_SETS:
        out[f"rc_any{suf}"] = (out[f"rc_count{suf}"] > 0).astype(int)
    out["yq"] = out["year"].astype(str)
    out["group_year"] = out["group"] + "_" + out["year"].astype(str)
    return out


def build(cfg, plan: str | None = None) -> tuple[pd.DataFrame, pd.DataFrame, str]:
    plan = plan or cfg["panel"]["plan"]
    panel, events = assemble(cfg, "state" if plan == "C" else "county")
    if plan == "B":
        panel = to_year(panel)
    write_table(panel, p(cfg, "processed", f"panel_{cfg['panel']['plans'][plan]}.parquet"))
    write_table(events, p(cfg, "outputs", "review", f"rc_event_assignment_plan{plan}.csv"))
    return panel, events, plan


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", default=None, choices=["A", "B", "C"])
    cfg = load_config()
    panel, events, plan = build(cfg, ap.parse_args().plan)
    print(f"panel plan {plan}: {len(panel):,} rows; RC events in panel (main tiers): {panel['rc_count'].sum():.0f}")
    print(events["assignment"].value_counts().to_string())
    return 0


if __name__ == "__main__":
    sys.exit(main())
