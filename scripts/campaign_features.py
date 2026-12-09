"""Anonymous campaign features of the target-industry RC petitions (deviation log DL-4). Counts only.

    python scripts/campaign_features.py

Reads outputs/review/rc_event_assignment_planA.csv and only the columns in CASE_COLS of data/interim/cases.parquet.
Election tallies, eligible voters and closing reasons are never read (sealed for protocol v3, DL-3).

Definitions (decided before the file was built, DL-4):
- target petitions: RC filed 2015-2025 coded to a study industry at High/Medium (in the panel or without QCEW
  establishments at t-1), the 47 events of the frozen descriptive report;
- unit size: workers named on the petition (unit_employees), bins <50, 50-199, 200-999, 1000+ (0 or blank = unknown);
- union family: petitioning union matched by name (UAW uses the protocol's uaw_regex; RWDSU/UFCW and building
  trades are their own families);
- same site: same employer_key, or same first distinctive word of the employer name (src.assist.first_word, the rule
  used for blind-sample exposure), in the same state and city; sites are the connected groups of target petitions
  under this rule plus the manual merges in outputs/review/site_overrides.csv (private; each row names a case and
  the case it shares a site with, and why); earlier petitions count for a site when they match any of its members;
- campaign episode: the pipeline's 180-day rule (src.nlrb_cases.episodes: same employer, same petitioning union,
  within 180 days of the previous petition) applied with the site in place of the employer, so merged sites are
  treated like any other site;
- refiled: an earlier RC/RM petition at the same site in the same episode; repeat: an earlier RC/RM petition at the
  same site in another episode (RC/RM from 2013 on);
- period: 2015-2019, 2020-2023Q2, 2023Q3-2025 (the protocol's post-Cemex split);
- case-box site: a site with at least one target petition naming 1,000 or more workers; employer names are kept only
  for these sites.

Writes
  outputs/exploratory/target_campaign_features.csv   one row per target petition, no case numbers
  outputs/review/repeat_match_check.csv               private check of same-site matches (never published)
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.assist import first_word  # noqa: E402
from src.config import load_config, p  # noqa: E402
from src.nlrb_cases import episodes  # noqa: E402
from src.utils import norm_name  # noqa: E402

CASE_COLS = ["case_number", "case_type", "date_filed", "unit_state", "unit_city_norm", "employer_key",
             "employer_name_raw", "petitioner", "unit_employees", "episode_id"]
TARGET_ASSIGNMENTS = {"in_panel", "no_qcew_exposure_at_t_minus_1"}
UNIONS = [("IAM", r"machinists|\bIAM\b|\bIAMAW\b"), ("USW", r"steelworkers|\bUSW\b|united steel,? paper"),
          ("IBEW", r"electrical workers|\bIBEW\b"), ("IUE-CWA", r"\bIUE\b|communications workers|\bCWA\b"),
          ("Teamsters", r"teamsters|\bIBT\b"),
          ("RWDSU/UFCW", r"retail,? wholesale|\bRWDSU\b|\bUFCW\b|food (?:&|and) commercial"),
          ("Building trades", r"plumb|pipe ?fitters|carpenters|boilermakers|united association of journeymen|"
                              r"operating engineers|\bIUOE\b")]
SIZE_BINS = [(0, 49, "<50"), (50, 199, "50-199"), (200, 999, "200-999"), (1000, 10**9, "1000+")]
CASE_BOX_MIN = 1000


def union_family(text: str, uaw_regex: str) -> str:
    t = text or ""
    if re.search(uaw_regex, t, flags=re.I):
        return "UAW"
    return next((name for name, rx in UNIONS if re.search(rx, t, flags=re.I)), "Other")


def size_bin(n: float) -> str:
    if pd.isna(n) or n <= 0:  # a petition listing 0 workers gives no unit size
        return "unknown"
    return next(lab for lo, hi, lab in SIZE_BINS if lo <= n <= hi)


def period(d: pd.Timestamp) -> str:
    if d < pd.Timestamp("2020-01-01"):
        return "2015-2019"
    return "2020-2023Q2" if d < pd.Timestamp("2023-07-01") else "2023Q3-2025"


def same_site(a: pd.Series, b: pd.DataFrame) -> pd.Series:
    """Rows of b at the same site as petition a (see module docstring)."""
    name = ((b["employer_key"] == a["employer_key"]) & (a["employer_key"] != "")) | \
           ((b["word"] == a["word"]) & (a["word"] != ""))
    return name & (b["unit_state"] == a["unit_state"]) & (b["unit_city_norm"] == a["unit_city_norm"])


def main() -> int:
    cfg = load_config()
    ev = pd.read_csv(p(cfg, "outputs", "review", "rc_event_assignment_planA.csv"), dtype=str)
    d = pd.to_datetime(ev["date_filed"], errors="coerce")
    t = ev[ev["assignment"].isin(TARGET_ASSIGNMENTS) & d.between("2015-01-01", "2025-12-31")]
    t = t[["case_number", "county_fips", "industry_group", "assignment", "boundary_flag"]]

    cases = pd.read_parquet(p(cfg, "interim", "cases.parquet"), columns=CASE_COLS)
    r = cases[cases["case_type"].isin(["RC", "RM"])].copy()
    for c in ("employer_key", "employer_name_raw", "unit_city_norm", "unit_state", "petitioner", "episode_id"):
        r[c] = r[c].fillna("").astype(str)
    r["date"] = pd.to_datetime(r["date_filed"], errors="coerce")
    r = r[r["date"] >= "2013-01-01"]
    r["word"] = r["employer_name_raw"].map(first_word)
    x = t.merge(r, on="case_number", how="left").sort_values(["date", "case_number"]).reset_index(drop=True)
    if x["date"].isna().any():
        raise SystemExit(f"{int(x['date'].isna().sum())} target petitions missing from cases.parquet")

    # sites among target petitions (union-find on the same-site rule)
    parent = list(range(len(x)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i in range(len(x)):
        for j in x.index[same_site(x.loc[i], x) & (x.index > i)]:
            parent[find(j)] = find(i)
    ov_path = p(cfg, "outputs", "review", "site_overrides.csv")
    overrides = pd.read_csv(ov_path, dtype=str) if ov_path.exists() else pd.DataFrame(columns=["case_number",
                                                                                                "same_site_as"])
    pos = {c: k for k, c in enumerate(x["case_number"])}
    merged = set()
    for o in overrides.itertuples():
        if o.case_number not in pos or o.same_site_as not in pos:
            raise SystemExit(f"site override {o.case_number} -> {o.same_site_as}: both must be target petitions")
        parent[find(pos[o.case_number])] = find(pos[o.same_site_as])
        merged |= {o.case_number, o.same_site_as}
    roots = [find(i) for i in range(len(x))]
    order = {root: k for k, root in enumerate(dict.fromkeys(roots), start=1)}
    x["site_id"] = [f"S{order[root]:02d}" for root in roots]
    override_sites = set(x.loc[x["case_number"].isin(merged), "site_id"])

    # all RC/RM petitions at each site (matching any member), then 180-day episodes with the site as the employer
    site_mask = {sid: pd.concat([same_site(m, r) for _, m in g.iterrows()], axis=1).any(axis=1)
                 for sid, g in x.groupby("site_id")}
    ep = r[["case_number", "date_filed", "unit_state", "unit_city_norm", "employer_key"]].copy()
    ep["petitioner_key"] = r["petitioner"].map(norm_name).fillna("")
    for sid, m in site_mask.items():
        ep.loc[m, ["employer_key", "unit_state", "unit_city_norm"]] = [sid, "", ""]
    r["site_episode"] = episodes(ep, int(cfg["nlrb"]["campaign_window_days"]))
    x = x.merge(r[["case_number", "site_episode"]], on="case_number", how="left")

    uaw = cfg["nlrb"]["uaw_regex"]
    rows, checks = [], []
    changed = []
    for i, a in x.iterrows():
        site = site_mask[a["site_id"]]
        earlier = r[site & (r["date"] < a["date"])]
        old = (int((earlier["episode_id"] == a["episode_id"]).sum()) > 0,
               int((earlier["episode_id"] != a["episode_id"]).sum()) > 0)
        near = r[~site & (((r["employer_key"] == a["employer_key"]) & (a["employer_key"] != "")) |
                          ((r["word"] == a["word"]) & (a["word"] != ""))) & (r["unit_state"] == a["unit_state"])]
        n = pd.to_numeric(a["unit_employees"], errors="coerce")
        rows.append({
            "petition_id": f"P{i + 1:02d}", "site_id": a["site_id"], "date_filed": a["date"].date().isoformat(),
            "period": period(a["date"]), "unit_state": a["unit_state"], "county_fips": a["county_fips"],
            "industry_group": a["industry_group"], "assignment": a["assignment"], "boundary_flag": a["boundary_flag"],
            "unit_employees": None if pd.isna(n) or n <= 0 else int(n), "size_bin": size_bin(n),
            "union_family": union_family(a["petitioner"], uaw),
            "prior_same_episode": int((earlier["site_episode"] == a["site_episode"]).sum()),
            "prior_other_episode": int((earlier["site_episode"] != a["site_episode"]).sum()),
            "site_override": int(a["site_id"] in override_sites)})
        new = (rows[-1]["prior_same_episode"] > 0, rows[-1]["prior_other_episode"] > 0)
        if new != old:
            changed.append(rows[-1]["petition_id"])
        checks.append({"petition_id": f"P{i + 1:02d}", "site_id": a["site_id"], "case_number": a["case_number"],
                       "employer_name_raw": a["employer_name_raw"], "unit_city_norm": a["unit_city_norm"],
                       "earlier_same_site": "; ".join(f"{c} {e} ({k})" for c, e, k in
                                                      zip(earlier["case_number"], earlier["employer_name_raw"],
                                                          earlier["unit_city_norm"])),
                       "near_miss_other_city": "; ".join(f"{c} {e} ({k})" for c, e, k in
                                                         zip(near["case_number"], near["employer_name_raw"],
                                                             near["unit_city_norm"]))})
    f = pd.DataFrame(rows)
    f["refiled_in_campaign"] = (f["prior_same_episode"] > 0).astype(int)
    f["repeat_at_site"] = (f["prior_other_episode"] > 0).astype(int)
    box = set(f.loc[f["unit_employees"].fillna(0) >= CASE_BOX_MIN, "site_id"])
    f["case_box_site"] = f["site_id"].isin(box).astype(int)
    f["case_box_employer"] = [x.loc[i, "employer_name_raw"] if s in box else "" for i, s in enumerate(f["site_id"])]

    out = p(cfg, "outputs", "exploratory", "target_campaign_features.csv")
    out.parent.mkdir(parents=True, exist_ok=True)
    f.to_csv(out, index=False)
    chk = p(cfg, "outputs", "review", "repeat_match_check.csv")
    pd.DataFrame(checks).to_csv(chk, index=False)

    print(f"target petitions {len(f)} at {f['site_id'].nunique()} sites -> {out}")
    print("size bins:", f["size_bin"].value_counts().to_dict())
    print("union family:", f["union_family"].value_counts().to_dict())
    print(f"refiled in campaign {int(f['refiled_in_campaign'].sum())}, repeat at site {int(f['repeat_at_site'].sum())}")
    print("case-box sites:", sorted({first_word(e) for e in f["case_box_employer"] if e}))
    print(f"near misses to check (same employer, other city): {sum(1 for c in checks if c['near_miss_other_city'])}"
          f" petitions -> {chk} (private)")
    print(f"site overrides applied: {len(overrides)}; refile/repeat status differs from the pipeline episode_id for: "
          f"{', '.join(changed) or 'none'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
