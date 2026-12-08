"""Build the NAICS coding workbook for the RC/RM extract, with integrity checks written to a QA sheet.

    python scripts/extract_rc_rm.py
    python scripts/build_coding_workbook.py          # -> data/manual/naics_review_RC_RM.xlsx

Existing coder entries (data/manual/naics_review.csv and naics_review*.xlsx) are carried over.
Assisted suggestions (data/manual/assist_suggestions.csv, written by scripts/assist_suggestions.py seal) fill the
assist_* columns; blind-sample cases stay sealed until `assist_suggestions.py unseal` has run.
The script stops with exit code 1 if any check returns FAIL.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl import Workbook, load_workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.assist import ASSIST_COLS, ASSIST_TIERS, SEALED_NOTE, for_workbook, read_blind  # noqa: E402
from src.config import load_config, load_lexicon, p  # noqa: E402
from src.naics_coding import REVIEW_COLS, keyword_screen, prior_entries, review_books  # noqa: E402
from src.nlrb_cases import exclusions  # noqa: E402
from src.petition_evidence import workbook_text  # noqa: E402

ZIP3 = {"AL": [(350, 369)], "GA": [(300, 319), (398, 399)], "NC": [(269, 289)], "SC": [(290, 299)], "TN": [(370, 385)]}
ZIP3_SOURCE = "ZIP Code Validation Table (govdocs1 795987; refers to the USPS ZIP Code Directory)"
EMPLOYER_ROLES = {("Employer", "Employer"), ("Petitioner", "Employer"), ("Involved Party", "Employer"),
                  ("Employer", "Union as an Employer")}
EVIDENCE = [("case_number", 14), ("case_type", 7), ("date_filed", 11), ("unit_state", 7), ("unit_city", 16),
            ("employer_name", 34), ("case_name", 34), ("facility_address", 40), ("address_flag", 26),
            ("petitioner", 34), ("unit_description", 50), ("unit_employees", 9), ("employer_cases", 9),
            ("campaign_episode", 14), ("triage", 26), ("petition_document", 14)]
CODER = [("industry_group", 13), ("naics_assigned", 12), ("naics_level", 8), ("naics_confidence", 13),
         ("naics_source", 36), ("naics_reviewer", 10), ("naics_review_date", 12), ("naics_notes", 30)]
SUGGEST = [("suggested_group", 12), ("suggested_confidence", 11), ("suggested_source", 28), ("osha_match", 44),
           ("seed_match", 32)]
ASSIST = list(zip(ASSIST_COLS, (12, 11, 26, 13, 50, 46, 30)))
DECISION = [("assist_decision", 11)]
PETITION = [("petition_items", 48)]  # last, so the coder columns keep their letters
COLUMNS = EVIDENCE + CODER + SUGGEST + ASSIST + DECISION + PETITION
TIERS = ["High", "Medium", "Low", "Unclassified"]
FONT = "Arial"
GREEN = "E2EFDA"
L = {c: get_column_letter(j) for j, (c, _) in enumerate(COLUMNS, start=1)}  # column letters in the coding sheet


def decision_formula(i: int) -> str:
    """match / changed once the coder group, the suggested group and the reviewer initials are all present."""
    q, a, v = L["industry_group"], L["assist_group"], L["naics_reviewer"]
    return f'=IF(OR({q}{i}="",{a}{i}="",{v}{i}=""),"",IF({q}{i}={a}{i},"match","changed"))'


def check(rows: list, stage: str, cid: str, name: str, criterion: str, observed, result: str, note: str = "") -> None:
    rows.append({"stage": stage, "id": cid, "check": name, "criterion": criterion, "observed": str(observed),
                 "result": result, "note": note})


def zip_in_state(z: str, st: str) -> bool | None:
    if not isinstance(z, str) or not z[:3].isdigit() or st not in ZIP3:
        return None
    v = int(z[:3])
    return any(lo <= v <= hi for lo, hi in ZIP3[st])


def load_extract(d: Path, excluded: dict[str, str] | None = None) -> dict[str, pd.DataFrame]:
    """Read the extract; cases listed in config nlrb.exclude_cases are removed from every table (recorded in S1-00)."""
    if not (d / "cases.csv").exists():
        raise FileNotFoundError(f"{d}/cases.csv not found: run python scripts/extract_rc_rm.py first")
    t = {"cases": pd.read_csv(d / "cases.csv", dtype=str)}
    for name in ("filing", "participant", "sought_unit", "voting_unit", "docket", "election", "election_result", "tally"):
        f = d / "raw" / f"{name}.csv"
        t[name] = pd.read_csv(f, dtype=str) if f.exists() else pd.DataFrame()
    excluded = excluded or {}
    t["_excluded"] = sorted(set(t["cases"]["case_number"]) & set(excluded))
    for name, df in t.items():
        if isinstance(df, pd.DataFrame) and "case_number" in df:
            t[name] = df[~df["case_number"].isin(excluded)].reset_index(drop=True)
    return t


def stage1(cfg, t: dict[str, pd.DataFrame], qa: list) -> pd.Series:
    c, f, part = t["cases"], t["filing"], t["participant"]
    S, n = "1 source", len(c)
    ex = exclusions(cfg)
    check(qa, S, "S1-00", "configured exclusions", "cases in config nlrb.exclude_cases removed from every table",
          f"{len(t.get('_excluded', []))} removed: {', '.join(t.get('_excluded', [])) or 'none'}", "INFO",
          "; ".join(f"{k}: {v}" for k, v in ex.items()))
    ok = n == len(f) == c["case_number"].nunique()
    check(qa, S, "S1-01", "row count and uniqueness", "cases = filing = unique case numbers", f"{n} / {len(f)} / "
          f"{c['case_number'].nunique()}", "PASS" if ok else "FAIL")
    same = set(c["case_number"]) == set(f["case_number"])
    check(qa, S, "S1-02", "case set agreement", "cases.csv and raw/filing.csv hold the same case numbers", same,
          "PASS" if same else "FAIL")
    states, types = set(cfg["scope"]["states"]), set(cfg["naics_coding"]["review_all_case_types"])
    lo, hi = cfg["nlrb"]["date_start"], cfg["nlrb"]["date_end"]
    out = (~c["unit_state"].isin(states)) | (~c["case_type"].isin(types)) | (c["date_filed"] < lo) | (c["date_filed"] > hi)
    check(qa, S, "S1-03", "scope", f"states {sorted(states)}, types {sorted(types)}, filed {lo}..{hi}",
          f"{int(out.sum())} outside; range {c['date_filed'].min()}..{c['date_filed'].max()}",
          "PASS" if not out.any() else "FAIL")
    m = c.merge(f, on="case_number", suffixes=("", "_f"))
    mism = {k: int((m[k].fillna("") != m[v].fillna("")).sum()) for k, v in
            (("case_type", "case_type_f"), ("unit_state", "state"), ("date_filed", "date_filed_f"), ("unit_city", "city"))}
    check(qa, S, "S1-04", "field agreement with raw filing", "type, state, date, city identical", mism,
          "PASS" if sum(mism.values()) == 0 else "FAIL")
    fmt = c["case_number"].str.fullmatch(r"\d{2}-R[CM]-\d{6}") & (c["case_number"].str[3:5] == c["case_type"])
    check(qa, S, "S1-05", "case number format", "NN-RC/RM-NNNNNN and type matches the number", f"{int((~fmt).sum())} bad",
          "PASS" if fmt.all() else "FAIL")
    has_part = c["case_number"].isin(part["case_number"])
    check(qa, S, "S1-06", "participant linkage", "every case has participant rows", f"{int((~has_part).sum())} without",
          "PASS" if has_part.all() else "FAIL")
    roles = set(zip(part["type"], part["subtype"]))
    emp = part[[(a, b) in EMPLOYER_ROLES for a, b in zip(part["type"], part["subtype"])]]
    no_emp = ~c["case_number"].isin(emp["case_number"])
    check(qa, S, "S1-07", "employer participant present", "count only (employer then taken from the case name)",
          f"{int(no_emp.sum())} cases", "FLAG" if no_emp.any() else "PASS",
          "Flagged in address_flag as 'no employer record'." if no_emp.any() else f"{len(roles)} role pairs seen")
    ph = c[["facility_street", "facility_city", "facility_state", "facility_zip"]].apply(
        lambda s: s.fillna("").str.contains(r"Address (?:City|State|Zip)", regex=True)).to_numpy().sum()
    check(qa, S, "S1-08", "placeholder text removed", "0 placeholder strings in parsed address fields", int(ph),
          "PASS" if ph == 0 else "FAIL")
    other = c["facility_state"].notna() & (c["facility_state"] != c["unit_state"])
    alt = 0
    for r in c[other].itertuples(index=False):
        try:
            lst = json.loads(r.employer_addresses_json) if isinstance(r.employer_addresses_json, str) else []
        except json.JSONDecodeError:
            lst = []
        alt += any((a.get("p_state") or a.get("state")) == r.unit_state for a in lst)
    check(qa, S, "S1-09", "address outside the case state", "flag; must have no in-state employer address left unused",
          f"{int(other.sum())} cases; {alt} with an unused in-state address", "FAIL" if alt else "FLAG",
          "Usually a corporate or counsel address. Use the case city and the unit description.")
    zs = pd.Series([zip_in_state(z, s) for z, s in zip(c["facility_zip"], c["facility_state"])], index=c.index)
    check(qa, S, "S1-10", "ZIP prefix vs state", f"3-digit ZIP inside the state's range ({ZIP3_SOURCE})",
          f"{int((zs == False).sum())} mismatches of {int(zs.notna().sum())} checked",  # noqa: E712
          "FLAG" if (zs == False).any() else "PASS", "Source data entry problem; flagged per case.")  # noqa: E712
    no_addr = c["facility_zip"].isna() & c["facility_street"].isna()
    check(qa, S, "S1-11", "address completeness", "count only", f"ZIP missing {int(c['facility_zip'].isna().sum())}; "
          f"street missing {int(c['facility_street'].isna().sum())}; both {int(no_addr.sum())}", "INFO")
    check(qa, S, "S1-12", "unit description present", "count only", f"{int(c['unit_text'].isna().sum())} missing",
          "INFO")
    ue = pd.to_numeric(c["unit_employees"], errors="coerce")
    check(qa, S, "S1-13", "unit size", "count only", f"missing {int(ue.isna().sum())}; zero {int((ue == 0).sum())}; "
          f"median {ue.median():.0f}; max {ue.max():.0f}", "INFO")
    if len(t["election_result"]) and len(t["tally"]):
        ta = t["tally"].assign(votes=pd.to_numeric(t["tally"]["votes"], errors="coerce"))
        er = t["election_result"].set_index("election_id")
        tot = pd.to_numeric(er["total_ballots_counted"], errors="coerce")
        s = ta.groupby("election_id")["votes"].sum().reindex(er.index)
        both = tot.notna() & s.notna()
        check(qa, S, "S1-14", "election tally arithmetic (raw)", "sum of option votes = total ballots counted",
              f"{int((s[both] == tot[both]).sum())} of {int(both.sum())} agree", "FLAG",
              "Raw NLRB fields are not defined consistently; not used for coding or analysis.")
    ep = c.groupby("episode_id").size()
    check(qa, S, "S1-15", "campaign episodes", "count only (same employer, city, petitioner within 180 days)",
          f"{len(ep)} episodes for {n} cases; {int((ep > 1).sum())} with more than one case", "INFO")
    return no_emp


def pipeline_suggestions(cfg, cases: pd.Series) -> tuple[pd.DataFrame, str]:
    cols = [c for c, _ in SUGGEST]
    path = p(cfg, "interim", "cases_coded.parquet")
    if not path.exists():
        return (pd.DataFrame("", index=cases, columns=[*cols, "_osha_group"]),
                "not available: run the build stage, then rebuild this workbook")
    full = pd.read_parquet(path)
    missing = int((~cases.isin(full["case_number"])).sum())
    s = full.set_index("case_number").reindex(cases)
    txt = lambda v: "" if not isinstance(v, str) and pd.isna(v) else str(v)
    def osha(r) -> str:
        if not txt(r.osha_name):
            return ""
        code = txt(r.osha_naics)
        if r.osha_conflict == 1 and txt(getattr(r, "osha_naics_all", "")):
            code = "/".join(sorted({c[:6] for c in txt(r.osha_naics_all).split(";") if c}))
        parts = [txt(r.osha_name), f"NAICS {code}", f"{txt(r.osha_method)} {txt(r.osha_score)}".strip()]
        return " · ".join(parts) + (" · conflicting NAICS" if r.osha_conflict == 1 else "")
    def seed(r) -> str:
        return " · ".join(x for x in (f"NAICS {txt(r.seed_naics)}", txt(r.seed_confidence), txt(r.seed_source)) if x) \
            if txt(r.seed_naics) else ""
    out = pd.DataFrame({"suggested_group": s["suggested_group"].map(txt), "suggested_confidence": s["suggested_confidence"].map(txt),
                        "suggested_source": s["suggested_source"].map(txt),
                        "osha_match": [osha(r) for r in s.itertuples()], "seed_match": [seed(r) for r in s.itertuples()],
                        "_osha_group": s["osha_group"].map(txt) if "osha_group" in s else ""},
                       index=s.index)
    return out, f"loaded from {path.name}" + (f"; {missing} cases not in it" if missing else "")


def build_frame(cfg, t: dict[str, pd.DataFrame], no_emp: pd.Series, lex: dict) -> pd.DataFrame:
    c, f = t["cases"].copy(), t["filing"].set_index("case_number")
    kw = keyword_screen(c, lex).set_index("case_number")
    def addr(r) -> str:
        tail = " ".join(x for x in (r.facility_state, r.facility_zip) if isinstance(x, str))
        return ", ".join(x for x in (r.facility_street, r.facility_city, tail) if isinstance(x, str) and x)
    def flags(r, ne) -> str:
        out = []
        if ne:
            out.append("no employer record")
        if isinstance(r.facility_state, str) and r.facility_state != r.unit_state:
            out.append(f"other-state address ({r.facility_state})")
        if zip_in_state(r.facility_zip, r.facility_state) is False:
            out.append("ZIP outside the state's range")
        if not isinstance(r.facility_zip, str) and not isinstance(r.facility_street, str):
            out.append("no address")
        return "; ".join(out)
    def triage(k) -> str:
        out = []
        if isinstance(k.keyword_group, str):
            out.append(f"keyword {k.keyword_group} ({k.keyword_hits})")
        elif k.keyword_hits:
            out.append(f"keywords tie ({k.keyword_hits})")
        if k.generic_mfg == 1:
            out.append("generic manufacturing term")
        if k.non_target_hint == 1:
            out.append("non-target hint")
        return "; ".join(out)
    ep_n = c.groupby("episode_id")["case_number"].transform("size")
    d = pd.DataFrame({
        "case_number": c["case_number"], "case_type": c["case_type"], "date_filed": c["date_filed"],
        "unit_state": c["unit_state"], "unit_city": c["unit_city"], "employer_name": c["employer_name_raw"],
        "case_name": c["case_name"], "facility_address": [addr(r) for r in c.itertuples(index=False)],
        "address_flag": [flags(r, ne) for r, ne in zip(c.itertuples(index=False), no_emp)],
        "petitioner": c["petitioner"], "unit_description": c["unit_text"],
        "unit_employees": pd.to_numeric(c["unit_employees"], errors="coerce"),
        "employer_cases": c.groupby("employer_key")["case_number"].transform("size"),
        "campaign_episode": np.where(ep_n > 1, c["episode_id"], ""),
        "triage": [triage(kw.loc[x]) for x in c["case_number"]],
        "petition_document": c["petition_doc_url"],
        "_case_url": c["case_number"].map(f["url"]), "_employer_key": c["employer_key"],
    })
    prior = prior_entries(cfg).set_index("case_number")
    for col in REVIEW_COLS:
        d[col] = d["case_number"].map(prior[col]).fillna("") if col in prior else ""
    sug, status = pipeline_suggestions(cfg, d["case_number"])
    for col in sug.columns:
        d[col] = d["case_number"].map(sug[col]).fillna("").to_numpy()
    manual = p(cfg, "manual", mkdir=False)
    asg, a_status = for_workbook(manual, d["case_number"])
    asg = asg.set_index("case_number")
    for col in ASSIST_COLS:
        d[col] = d["case_number"].map(asg[col]).fillna("").to_numpy()
    ev_path = p(cfg, "interim", "industry_evidence.csv", mkdir=False)
    ev = workbook_text(pd.read_csv(ev_path, dtype=str)) if ev_path.exists() else pd.Series(dtype=str)
    d["petition_items"] = d["case_number"].map(ev).fillna("").to_numpy()
    p_status = (f"loaded from {ev_path.name}" if ev_path.exists() else
                "not available: run scripts/fetch_industry_evidence.py where nlrb.gov is reachable")
    d = d.sort_values(["_employer_key", "date_filed", "case_number"]).reset_index(drop=True)
    meta = read_blind(manual)
    d.attrs.update(suggestion_status=status, assist_status=a_status, petition_status=p_status,
                   blind={c["case_number"] for c in meta["cases"]} if meta else set(),
                   blind_released=bool(meta and meta.get("unsealed_at")),
                   exposed=set((meta.get("exposure") or {}).get("exposed", [])) if meta else set(),
                   review_books=[b.name for b in review_books(cfg)])
    return d


def stage2(t, d: pd.DataFrame, qa: list) -> None:
    c, S = t["cases"].set_index("case_number"), "2 derived"
    same = len(d) == len(c) and set(d["case_number"]) == set(c.index)
    check(qa, S, "S2-01", "row set", "one row per extracted case", f"{len(d)} rows", "PASS" if same else "FAIL")
    x = d.set_index("case_number")
    mism = {k: int((x[k].fillna("") != c[v].reindex(x.index).fillna("")).sum()) for k, v in
            (("employer_name", "employer_name_raw"), ("case_name", "case_name"), ("unit_city", "unit_city"),
             ("petitioner", "petitioner"), ("unit_description", "unit_text"), ("date_filed", "date_filed"))}
    check(qa, S, "S2-02", "copied fields", "identical to cases.csv", mism, "PASS" if sum(mism.values()) == 0 else "FAIL")
    rebuilt = 0
    for r in c.itertuples():
        parts = [r.facility_street, r.facility_city, " ".join(v for v in (r.facility_state, r.facility_zip) if isinstance(v, str))]
        rebuilt += ", ".join(v for v in parts if isinstance(v, str) and v) != x.loc[r.Index, "facility_address"]
    check(qa, S, "S2-03", "facility address assembly", "street, city, state ZIP rebuilt independently", f"{rebuilt} differ",
          "PASS" if rebuilt == 0 else "FAIL")
    tot = d.groupby("_employer_key")["employer_cases"].first().sum()
    check(qa, S, "S2-04", "employer case counts", "sum over employers = rows", f"{tot} vs {len(d)}",
          "PASS" if tot == len(d) else "FAIL")
    pre = (d[REVIEW_COLS] != "").any(axis=1)
    books = d.attrs.get("review_books", [])
    check(qa, S, "S2-05", "coder columns", "blank unless carried over from earlier coding; one coding workbook",
          f"{int(pre.sum())} rows carried over; workbooks read: {', '.join(books) or 'none'}",
          "FLAG" if len(books) > 1 else "PASS",
          "Carried rows come from data/manual/naics_review.csv or naics_review*.xlsx; with several workbooks the newest "
          "file wins for every case it contains, so keep one.")
    entered = (d["industry_group"] != "") | (d["naics_confidence"] != "")
    no_init = d["naics_reviewer"].str.strip() == ""
    draft, date_only = entered & no_init, (d["naics_review_date"] != "") & no_init
    check(qa, S, "S2-11", "reviewer initials", "a code counts as reviewed only with naics_reviewer initials",
          f"{int(entered.sum())} rows with a code; {int((entered & ~no_init).sum())} with initials; {int(draft.sum())} "
          f"drafts without initials; {int(date_only.sum())} review dates without initials",
          "FLAG" if (draft | date_only).any() else "PASS",
          "Drafts stay unreviewed in the pipeline (the automated suggestion is used) and block the freeze until a "
          "reviewer has checked the evidence and entered initials.")
    kwf = d["triage"].str.contains("keyword")
    both = kwf & d["triage"].str.contains("non-target hint")
    check(qa, S, "S2-06", "keyword triage", "count only; triage, never a code", f"{int(kwf.sum())} with a keyword group; "
          f"{int(both.sum())} of them also carry a non-target hint", "INFO",
          "Keyword hits include contractors and service firms; confirm every code from facility evidence.")
    has = (d[[c for c, _ in SUGGEST]] != "").any(axis=1)
    check(qa, S, "S2-08", "pipeline suggestions", "evidence only; never copied without confirmation",
          f"{d.attrs.get('suggestion_status', '')}; {int(has.sum())} rows with a suggestion, "
          f"{int((d['osha_match'] != '').sum())} with an OSHA match", "INFO",
          "OSHA matches appear after the build stage runs with OSHA ITA data. Suggestions never justify High alone.")
    og = d["_osha_group"] if "_osha_group" in d else pd.Series("", index=d.index)
    reviewed = (d["naics_reviewer"].str.strip() != "") & (d["industry_group"] != "")
    clash = reviewed & (og != "") & (og != d["industry_group"])
    check(qa, S, "S2-12", "reviewed code vs OSHA match", "a reviewed group that differs from a single-group OSHA ITA "
          "match is re-checked", f"{int((reviewed & (og != '')).sum())} reviewed rows with an OSHA group; "
          f"{int(clash.sum())} differ" + (f": {', '.join(d.loc[clash, 'case_number'])}" if clash.any() else "")
          + f"; {int(d['osha_match'].str.contains('conflicting NAICS', regex=False).sum())} with mixed OSHA matches "
          "(not compared)",
          "FLAG" if clash.any() else "PASS",
          "An OSHA ITA match can be another establishment of the same employer. Open the match and the case evidence, "
          "then keep or change the code; workbooks built before the OSHA files were present show no matches.")
    check(qa, S, "S2-07", "links", "case page link present", f"case page {int(d['_case_url'].notna().sum())}/{len(d)}; "
          f"petition document {int(d['petition_document'].notna().sum())}/{len(d)}",
          "PASS" if d["_case_url"].notna().all() else "FLAG")
    check(qa, S, "S2-10", "petition evidence", "count only; items 4a/4b and decision text, no contact data",
          f"{d.attrs.get('petition_status', '')}; {int((d['petition_items'] != '').sum())} rows with evidence", "INFO")


def assist_check(cfg, d: pd.DataFrame, qa: list) -> None:
    # Assisted suggestions are evidence beside the coder columns: valid vocabularies, a source for every suggested
    # group, never "High", and every blind case still sealed until the agreement has been computed.
    groups = {*cfg["industries"]["groups"], "non-target", ""}
    blind, released = d.attrs.get("blind", set()), d.attrs.get("blind_released", False)
    in_blind = d["case_number"].isin(blind)
    sealed = d["assist_reason"] == SEALED_NOTE
    other = [c for c in ASSIST_COLS if c != "assist_reason"]
    problems = []
    if (x := ~d["assist_group"].isin(groups)).any():
        problems.append(f"{int(x.sum())} unknown groups")
    if (x := ~d["assist_tier"].isin([*ASSIST_TIERS, ""])).any():
        problems.append(f"{int(x.sum())} unknown tiers")
    if (x := (d["assist_group"] != "") & (d["assist_sources"].str.strip() == "")).any():
        problems.append(f"{int(x.sum())} suggestions without a source")
    if not released and (in_blind & ~(sealed & (d[other] == "").all(axis=1))).any():
        problems.append("a blind case shows a suggestion before release")
    if (sealed & ~in_blind).any() or (released and sealed.any()):
        problems.append("sealed note outside the sealed blind sample")
    has = (d[other] != "").any(axis=1)
    tiers = d.loc[has, "assist_tier"].replace("", "(blank)").value_counts().to_dict()
    check(qa, "2 derived", "S2-09", "assisted suggestions",
          "valid group and tier, a source for every suggested group, no High, blind cases sealed until release",
          f"{d.attrs.get('assist_status', '')}; {int(has.sum())} rows with a suggestion {tiers}; "
          f"blind sample {int(in_blind.sum())} ({'released' if released else f'{int(sealed.sum())} sealed'})",
          "FAIL" if problems else "PASS", "; ".join(problems) or
          "Suggestions use public evidence only; they are drafted with AI assistance and confirmed by the coder.")


def _t(v) -> str:
    return "" if not isinstance(v, str) and pd.isna(v) else str(v)


def stage3(t: dict[str, pd.DataFrame], d: pd.DataFrame, qa: list) -> None:
    S = "3 raw cross-check"
    part, f = t["participant"].copy(), t["filing"].set_index("case_number")
    for c in ("type", "subtype", "participant", "zip", "address"):
        part[c] = part[c].map(_t)
    part["name"] = part["participant"].str.replace("\n", " ", regex=False).str.strip()
    role = list(zip(part["type"], part["subtype"]))
    emp = part[[r in EMPLOYER_ROLES for r in role]]
    names = emp[emp["name"] != ""].groupby("case_number")["participant"].agg(set)
    bad_emp = sum(not (r.employer_name in names.get(r.case_number, set()) or
                       (r.case_number not in names and r.employer_name == f.loc[r.case_number, "name"]))
                  for r in d.itertuples(index=False))
    check(qa, S, "S3-01", "employer name vs raw participants", "an employer participant name of that case, else the case name",
          f"{bad_emp} mismatches", "PASS" if bad_emp == 0 else "FAIL")
    zips: dict[str, set] = {}
    for r in emp.itertuples(index=False):
        zips.setdefault(r.case_number, set()).update(re.findall(r"\b(\d{5})\b", f"{r.zip} {r.address}"))
    bad_zip = 0
    for r in d.itertuples(index=False):
        m = re.search(r"(\d{5})$", _t(r.facility_address))
        bad_zip += bool(m) and m.group(1) not in zips.get(r.case_number, set())
    check(qa, S, "S3-02", "facility ZIP vs raw employer records", "the ZIP shown appears in that case's raw employer rows",
          f"{bad_zip} mismatches", "PASS" if bad_zip == 0 else "FAIL")
    rank = {("Petitioner", "Union"): 0, ("Petitioner", "Individual"): 0, ("Involved Party", "Union"): 1, ("Union", "Union"): 2}
    rc_rm = set(f.index[f["case_type"].isin(["RC", "RM"])])
    pr = part.assign(rank=[rank.get(r) for r in role])
    pr = pr[pr["rank"].notna() & ((pr["type"] != "Union") | pr["case_number"].isin(rc_rm))]
    top = pr[pr["rank"] == pr.groupby("case_number")["rank"].transform("min")]
    expect = top.groupby("case_number")["name"].agg(lambda s: set(x for x in s if x))
    bad_pet = sum(set(x.strip() for x in _t(r.petitioner).split(" ; ") if x.strip()) != expect.get(r.case_number, set())
                  for r in d.itertuples(index=False))
    check(qa, S, "S3-03", "petitioner vs raw participants",
          "re-derived: Petitioner union/individual, else Involved Party union, else Union party (RC/RM)",
          f"{bad_pet} mismatches", "PASS" if bad_pet == 0 else "FAIL")
    blank = d.loc[d["petitioner"].map(_t).str.strip() == "", "case_number"]
    has_role = set(pr["case_number"])
    other = part[part["case_number"].isin(blank) & (part["name"] != "") & ~part["type"].isin(["Employer", "Amicus"])
                 & ~part["subtype"].isin(["Legal Representative", "Notification", "Employer"])]
    hint = sorted(set(other["case_number"]))
    check(qa, S, "S3-04", "petitioner blank in source", "count only; open the case page if the union matters",
          f"{len(blank)} blank: {int(blank.isin(has_role).sum())} with a union role row but no name, "
          f"{int((~blank.isin(has_role)).sum())} with no union role row; other named party rows in {len(hint)}"
          + (f" ({', '.join(hint)})" if hint else ""), "FLAG" if len(blank) else "PASS")
    units: dict[str, set] = {}
    for tab, col in (("sought_unit", "unit_sought"), ("voting_unit", "description")):
        for cn, txt in zip(t[tab]["case_number"], t[tab][col]):
            if _t(txt):
                units.setdefault(cn, set()).add(_t(txt))
    bad_unit = sum(set(x for x in _t(r.unit_description).split(" || ") if x) != units.get(r.case_number, set())
                   for r in d.itertuples(index=False))
    check(qa, S, "S3-05", "unit description vs raw units", "same set of sought and voting unit texts", f"{bad_unit} mismatches",
          "PASS" if bad_unit == 0 else "FAIL")
    dk = t["docket"]
    ok_urls = set(dk.loc[dk["document"].map(_t).str.contains("Petition"), "url"]) if len(dk) else set()
    bad_doc = int(d["petition_document"].dropna().map(lambda u: u not in ok_urls).sum())
    check(qa, S, "S3-06", "petition link vs raw docket", "each link is a raw docket entry naming a petition",
          f"{bad_doc} mismatches", "PASS" if bad_doc == 0 else "FAIL")


def style_cell(cell, bold=False, fill=None, wrap=False, fmt=None, color="000000") -> None:
    cell.font = Font(name=FONT, size=10, bold=bold, color=color)
    cell.alignment = Alignment(vertical="top", wrap_text=wrap)
    if fill:
        cell.fill = PatternFill("solid", fgColor=fill)
    if fmt:
        cell.number_format = fmt


def write_instructions(ws, cfg, d: pd.DataFrame) -> None:
    n = len(d)
    groups = cfg["industries"]["groups"]
    lines = [
        ("NAICS 코딩 시트: RC/RM 사건", True),
        (f"대상: {n:,}건 · {', '.join(cfg['scope']['states'])} · {cfg['nlrb']['date_start']}~{cfg['nlrb']['date_end']} 접수", False),
        ("", False),
        ("1. 할 일", True),
        ("각 사건의 사업장이 어떤 산업(NAICS)인지 정하고, 그 판단의 신뢰 등급을 고릅니다. coding 시트의 노란색 열(Q~X)만 입력합니다.", False),
        ("회색 열(A~P)은 원자료에서 온 근거입니다. 고치거나 지우지 마세요. 행을 추가·삭제하거나 열 이름을 바꾸면 파이프라인이 읽지 못합니다.", False),
        ("파란색 열(Y~AC)은 파이프라인의 자동 제안(OSHA 매칭·시드·키워드)입니다. 근거로만 쓰고, 확인하지 않은 제안을 옮기지 마세요. 자동 제안만으로는 High를 줄 수 없습니다.", False),
        (f"초록색 열({L['assist_group']}~{L['assist_decision']})은 공개 자료로 만든 보조 제안과 대조 결과입니다. "
         "8번 항목을 먼저 읽으세요.", False),
        (f"마지막 회색 열({L['petition_items']} petition_items)은 청원서 4a(사업장 유형)·4b(주요 제품·서비스)와 결정문의 "
         "사업 설명입니다. Mac에서 scripts/fetch_industry_evidence.py 를 실행하고 워크북을 다시 만들면 채워집니다.", False),
        ("", False),
        ("2. 입력 열", True),
    ]
    r = 1
    for text, bold in lines:
        style_cell(ws.cell(row=r, column=1, value=text), bold=bold)
        r += 1
    legend = [("열", "입력 방법", "필수"),
              ("Q industry_group", "드롭다운: 7개 대상 산업군 또는 non-target", "예"),
              ("R naics_assigned", "근거로 확인한 NAICS 코드 2~6자리(예: 336390). 모르면 비움", "대상 산업군이면 권장"),
              ("S naics_level", "드롭다운: 근거가 확인한 자릿수(2~6)", "코드를 넣었으면 예"),
              ("T naics_confidence", "드롭다운: High / Medium / Low / Unclassified (아래 정의)", "예"),
              ("U naics_source", "근거: 문서·URL·OSHA 기록 등", "예"),
              ("V naics_reviewer", "검토자 이니셜. 그 행의 근거를 직접 확인했을 때만 넣습니다. 이니셜이 없으면 초안이며 "
                                   "분석·중단 규칙 집계에 들어가지 않습니다", "예"),
              ("W naics_review_date", "날짜(YYYY-MM-DD)", "예"),
              ("X naics_notes", "특이사항", "아니오")]
    for i, row in enumerate(legend):
        for j, v in enumerate(row):
            style_cell(ws.cell(row=r, column=1 + j, value=v), bold=i == 0, fill="D9D9D9" if i == 0 else "FFF2CC", wrap=True)
        r += 1
    r += 1
    style_cell(ws.cell(row=r, column=1, value="3. 신뢰 등급 정의 (docs/CODING_MANUAL.md)"), bold=True)
    r += 1
    tiers = [("등급", "정의"),
             ("High", "그 사업장의 활동을 직접 밝힌 문서로 확인(청원서·단위 설명, 공장 소개, 허가 문서, 같은 주소의 OSHA 기록)"),
             ("Medium", "같은 우편번호의 OSHA 사업장과 이름 정확히 일치, 또는 그 주에서 업종이 하나뿐인 사용자 수준의 근거"),
             ("Low", "도시 단위·유사 이름 매칭이나 키워드만 있는 경우. 주 분석에는 들어가지 않음"),
             ("Unclassified", "쓸 만한 근거가 없음")]
    for i, row in enumerate(tiers):
        for j, v in enumerate(row):
            style_cell(ws.cell(row=r, column=1 + j, value=v), bold=i == 0, fill="D9D9D9" if i == 0 else None, wrap=True)
        r += 1
    r += 1
    style_cell(ws.cell(row=r, column=1, value="4. 산업군"), bold=True)
    r += 1
    style_cell(ws.cell(row=r, column=1, value="industry_group"), bold=True, fill="D9D9D9")
    style_cell(ws.cell(row=r, column=2, value="설명 (NAICS)"), bold=True, fill="D9D9D9")
    style_cell(ws.cell(row=r, column=3, value="구분"), bold=True, fill="D9D9D9")
    r += 1
    for g, s in groups.items():
        style_cell(ws.cell(row=r, column=1, value=g), fmt="@")
        style_cell(ws.cell(row=r, column=2, value=f"{s['label']} ({', '.join(s['naics_prefixes'])})"), wrap=True)
        style_cell(ws.cell(row=r, column=3, value="핵심" if s["role"] == "core" else "인접"))
        r += 1
    style_cell(ws.cell(row=r, column=1, value="non-target"))
    style_cell(ws.cell(row=r, column=2, value="그 밖의 모든 산업 (제외: 3365, 3369)"), wrap=True)
    r += 2
    style_cell(ws.cell(row=r, column=1, value="5. 규칙"), bold=True)
    r += 1
    rules = ["모회사가 아니라 청원·혐의에 나온 사업장을 코딩합니다. 다른 주 주소(address_flag)는 대개 본사·대리인 주소입니다.",
             "공장 안에서 일하는 인력파견·물류·정비 하청은 그 회사 자신의 업종으로 코딩합니다(보통 non-target).",
             "청원인이 UAW라는 사실은 산업 근거가 아닙니다.",
             "triage 열은 키워드 기반 선별일 뿐입니다. 근거 없이 그대로 옮기지 마세요.",
             "같은 사용자(employer_cases > 1)는 행이 붙어 있습니다. 사업장이 같을 때만 같은 코드를 씁니다.",
             "non-target도 신뢰 등급을 매깁니다. High/Medium만 '분류됨'으로 집계됩니다.",
             "노란색 열에 값이 있는데 V(이니셜)가 비어 있으면 초안입니다. 근거를 열어 확인하거나 고친 뒤 V와 W를 채웁니다. "
             "여러 행에 이니셜을 한꺼번에 넣지 않습니다.",
             "신뢰 등급은 근거로만 정합니다. 대상 산업군 집계(진행현황)를 보고 경계 사례의 등급을 올리거나 내리지 않습니다."]
    for t in rules:
        style_cell(ws.cell(row=r, column=1, value=f"- {t}"), wrap=False)
        r += 1
    r += 1
    style_cell(ws.cell(row=r, column=1, value="6. 형식 예시 (가상의 값, 실제 사건 아님)"), bold=True)
    r += 1
    ex_head = [c for c, _ in CODER]
    ex_vals = ["3363", "336390", "6", "Medium", "OSHA ITA 2023: 같은 이름·우편번호 사업장, NAICS 336390", "YK",
               datetime(2026, 11, 18), "다른 주 주소 → 사건 도시로 확인"]
    for j, (h, v) in enumerate(zip(ex_head, ex_vals)):
        style_cell(ws.cell(row=r, column=1 + j, value=h), bold=True, fill="D9D9D9", wrap=True)
        style_cell(ws.cell(row=r + 1, column=1 + j, value=v), fill="FFF2CC", wrap=True,
                   fmt="yyyy-mm-dd" if isinstance(v, datetime) else "@")
    r += 3
    style_cell(ws.cell(row=r, column=1, value="7. 저장과 연결"), bold=True)
    r += 1
    for t in ["이 파일을 data/manual/ 에 두고, 이름은 naics_review 로 시작하는 .xlsx 로 유지합니다.",
              "python run_pipeline.py --stage build 를 실행하면 Q~X 입력이 data/manual/naics_review.csv 에 병합됩니다.",
              "이 파일에 있는 사건은 이 파일의 입력이 기준입니다. RC/RM 사건은 CSV가 아니라 이 파일에서 고칩니다.",
              "OSHA ITA 근거는 Mac에서 파이프라인을 실행하면 naics_review.csv 의 osha_* 열에 나타납니다.",
              f"만든 시각(UTC): {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M')} · 원자료: data/extracts/rc_rm/ (MANIFEST.csv 해시)"]:
        style_cell(ws.cell(row=r, column=1, value=f"- {t}"))
        r += 1
    r += 1
    sealed = int((d["assist_reason"] == SEALED_NOTE).sum())
    has = (d[[c for c in ASSIST_COLS if c != "assist_reason"]] != "").any(axis=1)
    opened = int(has.sum())
    yr = pd.to_datetime(d["date_filed"], errors="coerce").dt.year
    parts = {"RC 2015~2025": has & (d["case_type"] == "RC") & yr.between(2015, 2025),
             "RC 2013~2014": has & (d["case_type"] == "RC") & yr.between(2013, 2014), "RM": has & (d["case_type"] == "RM")}
    cover = ", ".join(f"{k} {int(v.sum())}" for k, v in parts.items())
    n_exposed = len(d.attrs.get("exposed", set()))
    style_cell(ws.cell(row=r, column=1, value="8. 보조 제안(초록색 열)과 블라인드 점검"), bold=True)
    r += 1
    for t in [f"{L['assist_group']}~{L['assist_flags']} 열은 사건 기록과 공개 문서(회사·정부 문서, 보도, NAICS 정의)로 만든 "
              "1차 제안입니다. 코드가 아니라 근거 요약이며, 확인한 뒤에만 노란색 열에 옮깁니다.",
              "제안 작성에는 Claude(Anthropic, Claude Opus 5.5)의 도움을 받았습니다. 예측변수 자료(카운티 노동시장 지표)는 "
              "쓰지 않았습니다. 방법: docs/CODING_MANUAL.md 7절.",
              f"제안이 열려 있는 사건 {opened:,}건({cover}) · 봉인된 블라인드 표본 {sealed}건(RC 2015~2025년에서 추출). "
              "RM과 2013~2014년 RC는 블라인드 표본이 없으므로 일치도 추정을 그 사건들로 넓히지 않습니다.",
              "assist_tier의 High candidate는 사업장을 직접 밝힌 문서가 있다는 뜻입니다. 그 문서를 열어 확인했을 때만 "
              "naics_confidence에 High를 줍니다. 제안 단계에서는 High를 쓰지 않습니다.",
              "assist_reason이 'sealed'로 시작하는 사건은 무작위 블라인드 표본입니다. 이 사건들을 먼저, 제안 없이 코딩하세요"
              "(industry_group, naics_confidence, naics_reviewer 이니셜).",
              "블라인드 코딩 중에는 assist_reason 필터로 'sealed:'로 시작하는 행만 남깁니다. 같은 사용자의 다른 행은 정렬상 "
              "바로 옆에 있어 제안이 보이기 쉽습니다. 다른 메모나 체크리스트도 보지 않습니다.",
              f"같은 사용자의 다른 사건에 제안·초안이 보이는 블라인드 사건 {n_exposed}건은 unseal 전에 '노출'로 기록되어 있고"
              f"(data/manual/assist_blind.json), 일치도는 {len(d.attrs.get('blind', set()))}건 전체와 노출되지 않은 "
              "사건으로 나눠 보고됩니다.",
              "블라인드 표본을 모두 코딩한 뒤: python scripts/assist_suggestions.py status 로 확인하고 unseal 을 실행하면 "
              "일치도가 outputs/coding/blind_agreement.csv 에 계산됩니다. 그다음 이 워크북을 다시 만들면 봉인된 제안이 열립니다.",
              f"{L['assist_decision']} assist_decision은 자동 계산입니다: industry_group({L['industry_group']})과 "
              f"assist_group({L['assist_group']})이 같으면 match, 다르면 changed. 둘 중 하나나 이니셜"
              f"({L['naics_reviewer']})이 비어 있으면 빈칸.",
              "assist_flags의 'decision:'은 분류 경계에서 코더 판단이 필요한 사례입니다(예: 항공기 정비 488190 vs "
              "오버홀·재제작 336411, 소재 기준 326 vs 자동차 부품 3363).",
              "작성자와 이해관계가 있는 사업장은 공개 자료만으로 제안하고 assist_flags에 'conflict of interest'로 표시합니다"
              f"(현재 {int(d['assist_flags'].str.contains('conflict of interest').sum())}건). 내부 정보로 코드를 정하지 않습니다."]:
        style_cell(ws.cell(row=r, column=1, value=f"- {t}"))
        r += 1
    for col, w in zip("ABCDEFGH", (22, 70, 18, 14, 40, 10, 14, 30)):
        ws.column_dimensions[col].width = w


def write_lists(ws, cfg) -> tuple[str, str]:
    groups = [*cfg["industries"]["groups"].keys(), "non-target"]
    style_cell(ws.cell(row=1, column=1, value="industry_group"), bold=True, fill="D9D9D9")
    style_cell(ws.cell(row=1, column=2, value="label"), bold=True, fill="D9D9D9")
    style_cell(ws.cell(row=1, column=3, value="naics_confidence"), bold=True, fill="D9D9D9")
    for i, g in enumerate(groups, start=2):
        style_cell(ws.cell(row=i, column=1, value=g), fmt="@")
        lab = cfg["industries"]["groups"].get(g, {}).get("label", "All other industries")
        style_cell(ws.cell(row=i, column=2, value=lab))
    for i, tier in enumerate(TIERS, start=2):
        style_cell(ws.cell(row=i, column=3, value=tier))
    ws.column_dimensions["A"].width, ws.column_dimensions["B"].width, ws.column_dimensions["C"].width = 16, 52, 18
    return f"lists!$A$2:$A${len(groups) + 1}", f"lists!$C$2:$C${len(TIERS) + 1}"


def write_coding(ws, d: pd.DataFrame, group_rng: str, tier_rng: str) -> None:
    cols = [c for c, _ in COLUMNS]
    widths = dict(COLUMNS)
    coder = {c for c, _ in CODER}
    sug = {c for c, _ in SUGGEST}
    assist = {c for c, _ in ASSIST + DECISION}
    wrap = {"employer_name", "case_name", "facility_address", "address_flag", "petitioner", "unit_description", "triage",
            "naics_source", "naics_notes", "suggested_source", "osha_match", "seed_match", "assist_alt", "assist_reason",
            "assist_sources", "assist_flags", "petition_items"}
    q, a = L["industry_group"], L["assist_group"]
    notes = {"industry_group": "드롭다운: 대상 산업군 7개 또는 non-target", "naics_assigned": "NAICS 2~6자리, 텍스트",
             "naics_level": "근거가 확인한 자릿수", "naics_confidence": "High / Medium / Low / Unclassified",
             "naics_source": "근거 문서·URL", "naics_review_date": "YYYY-MM-DD",
             "address_flag": "주소 관련 주의 표시(원자료 문제)", "triage": "키워드 선별 결과. 코드가 아님",
             "employer_cases": "이 시트에서 같은 사용자의 사건 수", "campaign_episode": "180일 안에 같은 사용자·도시·청원인 사건이 여럿이면 첫 사건 번호",
             "suggested_group": "파이프라인 자동 제안(코드 아님). 근거를 확인한 뒤에만 반영",
             "osha_match": "OSHA ITA 사업장 매칭: 이름 · NAICS · 방법 점수", "seed_match": "employer_naics_seed.csv의 문서화된 근거",
             "assist_group": "보조 제안 산업군(코드 아님). 근거를 확인한 뒤에만 industry_group에 반영",
             "assist_naics": "제안 NAICS(자릿수는 근거가 확인한 만큼)", "assist_alt": "경계 사례의 대안 코드와 그 조건",
             "assist_tier": "제안 근거 등급. High candidate = 사업장을 밝힌 문서 있음(확인하면 High 가능)",
             "assist_reason": "근거 요약. 'sealed'면 블라인드 표본: 제안 없이 먼저 코딩",
             "assist_sources": "근거 출처(URL, 또는 사건 기록)", "assist_flags": "주의 표시. 'decision:'은 코더 판단이 필요한 경계",
             "assist_decision": f"자동 계산: {q}와 {a} 비교(match / changed). {L['naics_reviewer']} 이니셜이 있을 때만. "
                                "입력하지 않음",
             "naics_reviewer": "검토자 이니셜. 근거를 확인한 행에만 입력. 이니셜이 없으면 초안(분석에서 미검토)",
             "petition_items": "청원서 4a(사업장 유형)·4b(주요 제품·서비스)와 결정문의 사업 설명. "
                               "scripts/fetch_industry_evidence.py 실행 후 채워짐"}
    for j, col in enumerate(cols, start=1):
        cell = ws.cell(row=1, column=j, value=col)
        style_cell(cell, bold=True, fill="FFE699" if col in coder else "DDEBF7" if col in sug else GREEN if col in assist
                   else "D9D9D9", wrap=True)
        if col in notes:
            cell.comment = Comment(notes[col], "build_coding_workbook")
        ws.column_dimensions[get_column_letter(j)].width = widths[col]
    for i, rec in enumerate(d.to_dict("records"), start=2):
        ws.row_dimensions[i].height = 42
        for j, col in enumerate(cols, start=1):
            # decision cell: blank until both groups exist, then match / changed (recalculates as the coder types)
            v = decision_formula(i) if col == "assist_decision" else rec[col]
            if isinstance(v, float) and np.isnan(v):
                v = None
            if col == "naics_review_date" and v:
                v = datetime.strptime(v, "%Y-%m-%d") if len(v) == 10 else v
            if col == "petition_document" and v:
                v = "petition"
            cell = ws.cell(row=i, column=j, value=v if v != "" else None)
            fmt = "yyyy-mm-dd" if col == "naics_review_date" else "@" if col in (
                "industry_group", "naics_assigned", "naics_level", "assist_group", "assist_naics") else None
            style_cell(cell, fill="FFF2CC" if col in coder else None, wrap=col in wrap, fmt=fmt)
            if col == "case_number" and isinstance(rec["_case_url"], str):
                cell.hyperlink = rec["_case_url"]
                cell.font = Font(name=FONT, size=10, color="0563C1", underline="single")
            if col == "petition_document" and isinstance(rec["petition_document"], str):
                cell.hyperlink = rec["petition_document"]
                cell.font = Font(name=FONT, size=10, color="0563C1", underline="single")
    last = len(d) + 1
    letter = {c: get_column_letter(j) for j, c in enumerate(cols, start=1)}
    dvs = [
        (DataValidation(type="list", formula1=f"={group_rng}", allow_blank=True, showErrorMessage=True,
                        errorTitle="industry_group", error="목록에서 고르세요 (lists 시트)"), "industry_group"),
        (DataValidation(type="list", formula1='"2,3,4,5,6"', allow_blank=True, showErrorMessage=True,
                        errorTitle="naics_level", error="2~6 중에서 고르세요"), "naics_level"),
        (DataValidation(type="list", formula1=f"={tier_rng}", allow_blank=True, showErrorMessage=True,
                        errorTitle="naics_confidence", error="High / Medium / Low / Unclassified"), "naics_confidence"),
        (DataValidation(type="textLength", operator="between", formula1="2", formula2="6", allow_blank=True,
                        showErrorMessage=True, errorTitle="naics_assigned", error="NAICS 2~6자리"), "naics_assigned"),
        (DataValidation(type="date", operator="between", formula1="DATE(2026,1,1)", formula2="DATE(2035,12,31)",
                        allow_blank=True, showErrorMessage=True, errorTitle="naics_review_date",
                        error="YYYY-MM-DD 날짜"), "naics_review_date"),
    ]
    for dv, col in dvs:
        dv.add(f"{letter[col]}2:{letter[col]}{last}")
        ws.add_data_validation(dv)
    ws.row_dimensions[1].height = 28
    ws.freeze_panes = "C2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(cols))}{last}"


def write_progress(ws, cfg, n: int, letters: dict[str, str]) -> None:
    last = n + 1
    rng = lambda col: f"coding!${letters[col]}$2:${letters[col]}${last}"  # noqa: E731
    style_cell(ws.cell(row=1, column=1, value="진행 현황 (수식, 입력에 따라 자동 갱신)"), bold=True)
    ok = f'{rng("naics_reviewer")},"?*"'  # reviewed = a tier and the reviewer's initials
    rows = [("전체 사건", f"=COUNTA({rng('case_number')})", "0"),
            ("검토 완료 (등급 + 이니셜)", f'=COUNTIFS({rng("naics_confidence")},"?*",{ok})', "0"),
            ("진척률", "=IF(B3=0,0,B4/B3)", "0.0%"),
            ("초안 (등급만 있고 이니셜 없음: 미검토로 계산)", f'=COUNTIF({rng("naics_confidence")},"?*")-B4', "0")]
    for i, (a, f, fmt) in enumerate(rows, start=3):
        style_cell(ws.cell(row=i, column=1, value=a))
        style_cell(ws.cell(row=i, column=2, value=f), fmt=fmt)
    style_cell(ws.cell(row=2, column=1, value="아래 집계는 모두 검토 완료 행만 셉니다 (초안 제외)."), color="595959")
    r = 8
    style_cell(ws.cell(row=r, column=1, value="신뢰 등급별"), bold=True, fill="D9D9D9")
    style_cell(ws.cell(row=r, column=2, value="건수"), bold=True, fill="D9D9D9")
    for k, tier in enumerate(TIERS, start=r + 1):
        style_cell(ws.cell(row=k, column=1, value=tier))
        style_cell(ws.cell(row=k, column=2, value=f"=COUNTIFS({rng('naics_confidence')},A{k},{ok})"), fmt="0")
    r = r + len(TIERS) + 2
    style_cell(ws.cell(row=r, column=1, value="산업군별"), bold=True, fill="D9D9D9")
    style_cell(ws.cell(row=r, column=2, value="건수"), bold=True, fill="D9D9D9")
    style_cell(ws.cell(row=r, column=3, value="RC, High/Medium"), bold=True, fill="D9D9D9")
    groups = [*cfg["industries"]["groups"].keys(), "non-target"]
    first = r + 1
    for k, g in enumerate(groups, start=first):
        style_cell(ws.cell(row=k, column=1, value=g), fmt="@")
        style_cell(ws.cell(row=k, column=2, value=f"=COUNTIFS({rng('industry_group')},A{k},{ok})"), fmt="0")
        style_cell(ws.cell(row=k, column=3, value=f'=COUNTIFS({rng("industry_group")},A{k},{rng("case_type")},"RC",'
                                                  f'{rng("naics_confidence")},"High",{ok})+COUNTIFS({rng("industry_group")},'
                                                  f'A{k},{rng("case_type")},"RC",{rng("naics_confidence")},"Medium",{ok})'),
                   fmt="0")
    k_last = first + len(groups) - 2
    r = first + len(groups) + 1
    style_cell(ws.cell(row=r, column=1, value="대상 산업군 RC (High/Medium) 합계"), bold=True)
    style_cell(ws.cell(row=r, column=2, value=f"=SUM(C{first}:C{k_last})"), fmt="0", bold=True)
    style_cell(ws.cell(row=r + 1, column=1, value="중단 규칙 기준 (min_total_rc)"))
    thr = ws.cell(row=r + 1, column=2, value=int(cfg["feasibility"]["min_total_rc"]))
    style_cell(thr, fmt="0", color="0000FF")
    thr.comment = Comment("config/prereg.yaml feasibility.min_total_rc. 패널 진입 전 상한과 비교하는 참고값입니다: "
                          "카운티 코딩과 QCEW 노출 조건을 거치면 줄어듭니다.", "build_coding_workbook")
    r += 3
    style_cell(ws.cell(row=r, column=1, value="주별"), bold=True, fill="D9D9D9")
    style_cell(ws.cell(row=r, column=2, value="사건"), bold=True, fill="D9D9D9")
    style_cell(ws.cell(row=r, column=3, value="검토 완료"), bold=True, fill="D9D9D9")
    for k, st in enumerate(cfg["scope"]["states"], start=r + 1):
        style_cell(ws.cell(row=k, column=1, value=st))
        style_cell(ws.cell(row=k, column=2, value=f"=COUNTIF({rng('unit_state')},A{k})"), fmt="0")
        style_cell(ws.cell(row=k, column=3, value=f'=COUNTIFS({rng("unit_state")},A{k},{rng("naics_confidence")},"?*",{ok})'),
                   fmt="0")
    r += len(cfg["scope"]["states"]) + 2
    style_cell(ws.cell(row=r, column=1, value="보조 제안 대조"), bold=True, fill=GREEN)
    style_cell(ws.cell(row=r, column=2, value="건수"), bold=True, fill=GREEN)
    sealed = f'(LEFT({rng("assist_reason")},7)="sealed:")'
    coded = f'((({rng("industry_group")}<>"")+({rng("naics_confidence")}<>""))>0)*({rng("naics_reviewer")}<>"")'
    rows = [("제안 산업군이 있는 사건", f'=COUNTIF({rng("assist_group")},"?*")', "0"),
            ("블라인드 표본(봉인 중)", f'=COUNTIF({rng("assist_reason")},"sealed:*")', "0"),
            ("봉인 중 코딩됨 (이니셜 포함)", f"=SUMPRODUCT({sealed}*{coded})", "0"),
            ("제안과 같음 (match)", f'=COUNTIF({rng("assist_decision")},"match")', "0"),
            ("제안과 다름 (changed)", f'=COUNTIF({rng("assist_decision")},"changed")', "0"),
            ("같음 비율 (대조된 사건 중)", f"=IF(B{r + 4}+B{r + 5}=0,0,B{r + 4}/(B{r + 4}+B{r + 5}))", "0.0%")]
    for k, (a, f, fmt) in enumerate(rows, start=r + 1):
        style_cell(ws.cell(row=k, column=1, value=a))
        style_cell(ws.cell(row=k, column=2, value=f), fmt=fmt)
    note = ws.cell(row=r + len(rows) + 1, column=1,
                   value="같음 비율은 제안을 본 뒤의 결과라 독립 점검이 아닙니다. 독립 일치도는 unseal 후 "
                         "outputs/coding/blind_agreement.csv (층화 가중)가 기준입니다.")
    style_cell(note, color="595959")
    ws.column_dimensions["A"].width, ws.column_dimensions["B"].width, ws.column_dimensions["C"].width = 34, 12, 16


def write_qa(ws, qa: list) -> None:
    cols = ["stage", "id", "check", "criterion", "observed", "result", "note"]
    fills = {"PASS": "E2EFDA", "FLAG": "FFF2CC", "FAIL": "F8CBAD", "INFO": None}
    for j, c in enumerate(cols, start=1):
        style_cell(ws.cell(row=1, column=j, value=c), bold=True, fill="D9D9D9")
    for i, r in enumerate(qa, start=2):
        for j, c in enumerate(cols, start=1):
            style_cell(ws.cell(row=i, column=j, value=r[c]), wrap=c in ("check", "criterion", "observed", "note"),
                       fill=fills.get(r["result"]) if c == "result" else None)
    i = len(qa) + 3
    style_cell(ws.cell(row=i, column=1, value="PASS = 처리 결과가 기준을 충족 · FLAG = 원자료 상태라 코더가 볼 사항(행별 표시) · "
                                              "INFO = 기술 통계 · FAIL = 처리 오류(있으면 파일을 만들지 않음)"))
    for col, w in zip("ABCDEFG", (11, 7, 30, 46, 42, 8, 50)):
        ws.column_dimensions[col].width = w
    ws.freeze_panes = "A2"


def stage4(path: Path, d: pd.DataFrame, qa: list) -> None:
    S = "4 workbook"
    wb = load_workbook(path)
    ws = wb["coding"]
    head = [c.value for c in ws[1]]
    want = [c for c, _ in COLUMNS]
    check(qa, S, "S4-01", "coding header", "exact machine names, no duplicates", f"{len(head)} columns",
          "PASS" if head == want else "FAIL")
    back = pd.read_excel(path, sheet_name="coding", dtype=str)
    ok_rows = len(back) == len(d) and back["case_number"].tolist() == d["case_number"].tolist()
    check(qa, S, "S4-02", "rows read back", "pandas reads the same case numbers in the same order", f"{len(back)} rows",
          "PASS" if ok_rows else "FAIL")
    diff = 0
    for c in ("employer_name", "case_name", "facility_address", "address_flag", "petitioner", "unit_description", "triage",
              "suggested_group", "suggested_source", "osha_match", "seed_match", *ASSIST_COLS, "petition_items"):
        a = back[c].fillna("").astype(str)
        b = d[c].fillna("").astype(str)
        diff += int((a.values != b.values).sum())
    check(qa, S, "S4-03", "values read back", "text evidence and suggestion columns identical after the round trip",
          f"{diff} differ", "PASS" if diff == 0 else "FAIL")
    q, a, col = L["industry_group"], L["assist_group"], L["assist_decision"]
    bad_f = sum(ws[f"{col}{i}"].value != decision_formula(i) for i in range(2, len(d) + 2))
    check(qa, S, "S4-06", "decision formulas", f"every row compares {q} with {a} on its own row, once "
          f"{L['naics_reviewer']} has initials", f"{bad_f} rows differ",
          "PASS" if bad_f == 0 else "FAIL", "Formula cells; excluded from S4-03 because openpyxl stores no cached values.")
    cover = {dv.formula1: str(dv.sqref) for dv in ws.data_validations.dataValidation}
    need = len(d) + 1
    ok_dv = len(cover) == 5 and all(s.endswith(str(need)) for s in cover.values())
    check(qa, S, "S4-04", "dropdowns and input rules", f"5 rules, each to row {need}", "; ".join(cover.values()),
          "PASS" if ok_dv else "FAIL")
    junk = sum(isinstance(c.value, str) and c.value.strip() in {"nan", "NaN", "None", "NaT", "<NA>"}
               for w in wb.worksheets for row in w.iter_rows() for c in row)
    check(qa, S, "S4-05", "missing-value text", "no cell shows nan, None, NaT or <NA>", f"{junk} cells",
          "PASS" if junk == 0 else "FAIL")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--extract", default=None)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    cfg = load_config()
    src = Path(args.extract) if args.extract else cfg["_root"] / "data" / "extracts" / "rc_rm"
    out = Path(args.out) if args.out else p(cfg, "manual", "naics_review_RC_RM.xlsx")
    t = load_extract(src, exclusions(cfg))
    qa: list[dict] = []
    no_emp = stage1(cfg, t, qa)
    d = build_frame(cfg, t, no_emp, load_lexicon())
    stage2(t, d, qa)
    assist_check(cfg, d, qa)
    stage3(t, d, qa)
    if any(r["result"] == "FAIL" for r in qa):
        print(pd.DataFrame(qa).to_string(index=False))
        print("FAIL found: workbook not written")
        return 1
    wb = Workbook()
    ws_i = wb.active
    ws_i.title = "안내"
    write_instructions(ws_i, cfg, d)
    ws_c = wb.create_sheet("coding")
    ws_p = wb.create_sheet("진행현황")
    ws_l = wb.create_sheet("lists")
    ws_q = wb.create_sheet("QA")
    group_rng, tier_rng = write_lists(ws_l, cfg)
    write_coding(ws_c, d, group_rng, tier_rng)
    write_progress(ws_p, cfg, len(d), L)
    tmp = out.with_suffix(".tmp.xlsx")
    write_qa(ws_q, qa)
    wb.save(tmp)
    stage4(tmp, d, qa)
    wb = load_workbook(tmp)
    del wb["QA"]
    write_qa(wb.create_sheet("QA"), qa)
    wb.active = 0
    wb.save(out)
    tmp.unlink()
    res = pd.DataFrame(qa)
    print(res[["id", "check", "observed", "result"]].to_string(index=False))
    print(f"\nworkbook: {out}  ({len(d):,} cases)")
    return 1 if (res["result"] == "FAIL").any() else 0


if __name__ == "__main__":
    sys.exit(main())
