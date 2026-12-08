"""Build the NLRB case master (one row per case) for the study states and period.

    python -m src.nlrb_cases
"""
from __future__ import annotations

import glob
import json
import re
import sqlite3
import sys
import zipfile

import numpy as np
import pandas as pd

from .config import load_config, p
from .utils import date_to_qi, name_variants, norm_city, norm_name, parse_address_block, write_table, zip5

EMPLOYER_ROLES = {
    "R": [("Employer", "Employer"), ("Petitioner", "Employer"), ("Involved Party", "Employer"),
          ("Employer", "Union as an Employer")],
    "C": [("Charged Party / Respondent", "Employer"), ("Involved Party", "Employer"),
          ("Charged Party / Respondent", "Union as an Employer")],
}
UNION_ROLES = [("Petitioner", "Union"), ("Petitioner", "Individual"), ("Involved Party", "Union"), ("Union", "Union")]
ROLE_RANK = {"Petitioner": 0, "Involved Party": 1, "Union": 2}
SECTION_RE = re.compile(r"8\(a\)\((\d)\)")
PLACEHOLDER = re.compile(r"\baddress (?:city|state|zip)\s*$", re.I)


def open_db(cfg) -> sqlite3.Connection:
    db = p(cfg, "interim", "nlrb.db")
    raw = p(cfg, "raw", cfg["nlrb"]["raw_file"])
    if not db.exists() or (raw.exists() and raw.stat().st_mtime > db.stat().st_mtime):
        with zipfile.ZipFile(raw) as zf:
            member = next(m for m in zf.namelist() if m.endswith(".db"))
            with zf.open(member) as src, open(db, "wb") as dst:
                while chunk := src.read(1 << 24):
                    dst.write(chunk)
    return sqlite3.connect(db)


def scoped(cfg) -> tuple[str, list]:
    n = cfg["nlrb"]
    states, types = cfg["scope"]["states"], n["case_types"]
    where = (f"f.state in ({','.join('?' * len(states))}) and f.case_type in ({','.join('?' * len(types))}) "
             "and f.date_filed between ? and ?")
    return where, [*states, *types, n["date_start"], n["date_end"]]


def read_labordata(cfg) -> dict[str, pd.DataFrame]:
    con = open_db(cfg)
    where, args = scoped(cfg)
    q = lambda sql: pd.read_sql_query(sql, con, params=args)
    tables = {
        "filing": q(f"select f.* from filing f where {where}"),
        "participant": q(f"select pt.* from participant pt join filing f using(case_number) where {where}"),
        "allegation": q(f"select a.* from allegation a join filing f using(case_number) where {where}"),
        "sought_unit": q(f"select s.case_number, s.unit_sought from sought_unit s join filing f using(case_number) where {where}"),
        "voting_unit": q(f"select v.case_number, v.description from voting_unit v join filing f using(case_number) where {where}"),
        "docket": q(f"select d.case_number, d.date, d.document, d.url from docket d join filing f using(case_number) "
                    f"where {where} and d.document like '%Petition%'"),
        "filing_group": q(f"select g.case_number, g.root_case_number from filing_group g join filing f using(case_number) where {where}"),
    }
    con.close()
    return tables


def read_exports(cfg) -> dict[str, pd.DataFrame]:
    files = sorted(glob.glob(str(p(cfg, "raw", cfg["nlrb"]["export_glob"], mkdir=False))))
    if not files:
        raise FileNotFoundError("no NLRB export CSVs found")
    raw = pd.concat([pd.read_csv(f, dtype=str, low_memory=False) for f in files], ignore_index=True)
    raw = raw.drop_duplicates()
    f = pd.DataFrame({
        "case_number": raw["Case Number"], "name": raw["Case Name"], "city": raw["City"],
        "state": raw.get("States & Territories", raw.get("State")),
        "date_filed": pd.to_datetime(raw["Date Filed"], errors="coerce").dt.strftime("%Y-%m-%d"),
        "date_closed": pd.to_datetime(raw.get("Date Closed"), errors="coerce").dt.strftime("%Y-%m-%d"),
        "status": raw.get("Status"), "reason_closed": raw.get("Reason Closed"),
        "region_assigned": raw.get("Region Assigned", raw.get("Region")),
        "number_of_voters_on_petition_or_charge": pd.to_numeric(raw.get("Employees on charge/petition"), errors="coerce"),
        "number_of_eligible_voters": pd.to_numeric(raw.get("Voters"), errors="coerce"),
        "url": "https://www.nlrb.gov/case/" + raw["Case Number"].astype(str),
    })
    f["case_type"] = f["case_number"].str.extract(r"\d+-([A-Z]+)-\d+")[0]
    n = cfg["nlrb"]
    f = f[f["state"].isin(cfg["scope"]["states"]) & f["case_type"].isin(n["case_types"])
          & f["date_filed"].between(n["date_start"], n["date_end"])]
    alleg = raw[["Case Number", "Allegations"]].dropna().rename(columns={"Case Number": "case_number"})
    alleg = alleg.assign(allegation=alleg["Allegations"].str.split("\n")).explode("allegation")[["case_number", "allegation"]]
    union = raw[["Case Number", "Union"]].dropna().rename(columns={"Case Number": "case_number", "Union": "participant"})
    part = pd.concat([
        f[["case_number", "name"]].rename(columns={"name": "participant"}).assign(
            type=np.where(f["case_type"].str.startswith("C"), "Charged Party / Respondent", "Employer"), subtype="Employer"),
        union.assign(type="Petitioner", subtype="Union"),
    ], ignore_index=True)
    unit = raw[["Case Number", "Unit Sought"]].dropna().rename(columns={"Case Number": "case_number", "Unit Sought": "unit_sought"})
    empty = pd.DataFrame(columns=["case_number"])
    return {"filing": f, "participant": part, "allegation": alleg, "sought_unit": unit,
            "voting_unit": empty.assign(description=None), "docket": empty.assign(date=None, document=None, url=None),
            "filing_group": empty.assign(root_case_number=None)}


def participant_addresses(part: pd.DataFrame) -> pd.DataFrame:
    part = part.copy()
    for col in ("address", "address_1", "address_2", "city", "state", "zip"):
        if col not in part:
            part[col] = None
        part[col] = part[col].where(~part[col].fillna("").astype(str).str.contains(PLACEHOLDER), None)
    parsed = part["address"].apply(parse_address_block).apply(pd.Series)
    street = part["address_1"].fillna("").str.cat(part["address_2"].fillna(""), sep=" ").str.strip()
    part["street"] = street.where(street != "", parsed["street"])
    part["p_city"] = part["city"].where(part["city"].fillna("") != "", parsed["city"])
    part["p_state"] = part["state"].where(part["state"].fillna("") != "", parsed["state"])
    part["p_zip"] = part["zip"].map(zip5).where(part["zip"].map(zip5).notna(), parsed["zip"])
    part["participant"] = part["participant"].fillna("").str.replace("\n", " ", regex=False).str.strip()
    return part


def pick_employer(group: pd.DataFrame, unit_city: str, unit_state: str) -> pd.Series:
    g = group.assign(_city=group["p_city"].map(norm_city))
    score = (g["_city"] == norm_city(unit_city)).astype(int) * 2 + (g["p_state"] == unit_state).astype(int)
    score += g["street"].fillna("").ne("").astype(int)
    return g.loc[score.idxmax()]


def allegation_flags(alleg: pd.DataFrame, cfg) -> pd.DataFrame:
    a = alleg.dropna(subset=["allegation"]).copy()
    sec = a["allegation"].str.extractall(SECTION_RE)[0].reset_index(level=1, drop=True)
    a = a.join(sec.rename("section"))
    flags = pd.crosstab(a["case_number"], "a" + a["section"].fillna("x")).clip(upper=1)
    for s in ("a1", "a2", "a3", "a4", "a5"):
        if s not in flags:
            flags[s] = 0
    rtr = a.groupby("case_number")["allegation"].apply(
        lambda s: int(s.str.contains(cfg["nlrb"]["refusal_to_recognize_regex"], case=False, regex=True).any()))
    n = a.groupby("case_number")["allegation"].nunique()
    text = a.groupby("case_number")["allegation"].apply(lambda s: " | ".join(sorted(set(s))))
    out = flags[["a1", "a2", "a3", "a4", "a5"]].join(rtr.rename("refusal_to_recognize")).join(n.rename("n_allegations"))
    return out.join(text.rename("allegations")).reset_index()


def episodes(df: pd.DataFrame, window: int) -> pd.Series:
    key = df["employer_key"] + "|" + df["unit_state"].fillna("") + "|" + df["unit_city_norm"] + "|" + df["petitioner_key"]
    d = pd.to_datetime(df["date_filed"])
    order = d.sort_values().index
    ep = pd.Series(index=df.index, dtype="object")
    last: dict[str, tuple[pd.Timestamp, str]] = {}
    for i in order:
        k = key[i]
        if k in last and (d[i] - last[k][0]).days <= window:
            ep[i] = last[k][1]
        else:
            ep[i] = df.at[i, "case_number"]
        last[k] = (d[i], ep[i])
    return ep


def petitioners(part: pd.DataFrame, f: pd.DataFrame) -> pd.DataFrame:
    is_pet = pd.Series(False, index=part.index)
    for typ, sub in UNION_ROLES:
        is_pet |= (part["type"] == typ) & (part["subtype"] == sub)
    is_pet &= (part["type"] != "Union") | part["case_number"].isin(f.loc[f["case_type"].isin(["RC", "RM"]), "case_number"])
    pet = part[is_pet & part["case_number"].isin(f.loc[f["case_type"].str[0] == "R", "case_number"])].copy()
    pet["_rank"] = pet["type"].map(ROLE_RANK)
    top = pet[pet["_rank"] == pet.groupby("case_number")["_rank"].transform("min")]
    out = pd.concat([top.groupby("case_number")["participant"].agg(lambda s: " ; ".join(dict.fromkeys(x for x in s if x))),
                     top.groupby("case_number")["type"].first()], axis=1)
    out.columns = ["petitioner", "petitioner_role"]
    out["petitioner"] = out["petitioner"].where(out["petitioner"] != "")
    return out


def exclusions(cfg) -> dict[str, str]:
    """Case numbers removed from every analysis table (config nlrb.exclude_cases), with the recorded reason."""
    return {str(e["case_number"]): str(e["reason"]) for e in cfg["nlrb"].get("exclude_cases") or []}


def apply_exclusions(cfg, df: pd.DataFrame, col: str = "case_number") -> pd.DataFrame:
    ex = exclusions(cfg)
    return df[~df[col].isin(ex)] if ex and col in df else df


def build(cfg) -> pd.DataFrame:
    t = read_labordata(cfg) if cfg["nlrb"]["source"] == "labordata" else read_exports(cfg)
    f = t["filing"].copy()
    log = []
    ex = exclusions(cfg)
    if hit := sorted(set(f["case_number"]) & set(ex)):
        log.append(pd.DataFrame({"case_number": hit, "issue": [f"excluded by config: {ex[c]}" for c in hit]}))
        f = f[~f["case_number"].isin(ex)]
    dup = f["case_number"].duplicated(keep=False)
    if dup.any():
        log.append(f.loc[dup, ["case_number"]].assign(issue="duplicate case_number in filing; kept last"))
        f = f.drop_duplicates("case_number", keep="last")
    f["case_family"] = f["case_type"].str[0]
    part = participant_addresses(t["participant"])

    emp_rows, all_emp = [], {}
    for fam, roles in EMPLOYER_ROLES.items():
        mask = pd.Series(False, index=part.index)
        for typ, sub in roles:
            mask |= (part["type"] == typ) & (part["subtype"] == sub)
        cases = set(f.loc[f["case_family"] == fam, "case_number"])
        emp_rows.append(part[mask & part["case_number"].isin(cases)])
    emp = pd.concat(emp_rows)
    meta = f.set_index("case_number")[["city", "state"]]
    picked = []
    for cn, g in emp.groupby("case_number"):
        r = pick_employer(g, meta.at[cn, "city"], meta.at[cn, "state"])
        all_emp[cn] = json.dumps(g[["participant", "street", "p_city", "p_state", "p_zip"]]
                                 .drop_duplicates().to_dict("records"))
        picked.append({"case_number": cn, "employer_name_raw": r["participant"], "facility_street": r["street"],
                       "facility_city": r["p_city"], "facility_state": r["p_state"], "facility_zip": r["p_zip"],
                       "n_employer_addresses": int(g[["p_city", "p_zip"]].drop_duplicates().shape[0])})
    emp = pd.DataFrame(picked)

    pet = petitioners(part, f)
    cp = part[part["type"] == "Charging Party"]
    cp_type = cp.groupby("case_number")["subtype"].agg(
        lambda s: "union" if (s == "Union").any() else ("individual" if (s == "Individual").any() else "other"))
    cp_union = cp[cp["subtype"] == "Union"].groupby("case_number")["participant"].agg(
        lambda s: " ; ".join(dict.fromkeys(s)))
    units = pd.concat([t["sought_unit"].rename(columns={"unit_sought": "text"}),
                       t["voting_unit"].rename(columns={"description": "text"})])
    units = units.dropna(subset=["text"]).groupby("case_number")["text"].agg(lambda s: " || ".join(dict.fromkeys(s)))
    pdoc = t["docket"].dropna(subset=["url"]).sort_values("date").groupby("case_number")["url"].first()
    root = t["filing_group"].drop_duplicates("case_number").set_index("case_number")["root_case_number"]

    df = (f.merge(emp, on="case_number", how="left")
          .merge(pet, left_on="case_number", right_index=True, how="left")
          .merge(cp_type.rename("charging_party_type"), left_on="case_number", right_index=True, how="left")
          .merge(cp_union.rename("charging_union"), left_on="case_number", right_index=True, how="left")
          .merge(units.rename("unit_text"), left_on="case_number", right_index=True, how="left")
          .merge(pdoc.rename("petition_doc_url"), left_on="case_number", right_index=True, how="left")
          .merge(root.rename("root_case_number"), left_on="case_number", right_index=True, how="left"))
    df = df.merge(allegation_flags(t["allegation"], cfg), on="case_number", how="left")
    df["employer_addresses_json"] = df["case_number"].map(all_emp)
    df = df.rename(columns={"name": "case_name", "city": "unit_city", "state": "unit_state",
                            "region_assigned": "region", "number_of_voters_on_petition_or_charge": "unit_employees",
                            "number_of_eligible_voters": "eligible_voters"})
    df["employer_name_raw"] = df["employer_name_raw"].where(df["employer_name_raw"].fillna("").str.strip() != "",
                                                            df["case_name"])
    df["employer_name_clean"] = df["employer_name_raw"].map(norm_name)
    df["employer_variants"] = df.apply(lambda r: "|".join(name_variants(r["employer_name_raw"], r["case_name"])), axis=1)
    df["employer_key"] = df["employer_variants"].str.split("|").str[0].fillna("")
    df["unit_city_norm"] = df["unit_city"].map(norm_city)
    df["petitioner_key"] = df["petitioner"].map(norm_name).fillna("")
    union_text = df["petitioner"].fillna("") + " " + df["charging_union"].fillna("")
    df["uaw_flag"] = union_text.str.contains(cfg["nlrb"]["uaw_regex"], case=False, regex=True).astype(int)
    df["addon_flag"] = df["unit_text"].fillna("").str.contains(cfg["nlrb"]["addon_regex"], case=False, regex=True).astype(int)
    for s in ("a1", "a2", "a3", "a4", "a5", "refusal_to_recognize", "n_allegations"):
        df[s] = df[s].fillna(0).astype(int)
    is_ca = df["case_type"] == "CA"
    df["ca_a5"] = (is_ca & (df["a5"] == 1)).astype(int)
    df["ca_a13"] = (is_ca & (df["a5"] == 0) & ((df["a1"] == 1) | (df["a3"] == 1))).astype(int)
    df["ca_union"] = (is_ca & (df["charging_party_type"] == "union")).astype(int)
    df["qi"] = date_to_qi(df["date_filed"])
    lo, hi = cfg["nlrb"]["shutdown_window"]
    df["shutdown_window"] = df["date_filed"].between(lo, hi).astype(int)
    df["facility_zip"] = df["facility_zip"].map(zip5)
    r = df["case_family"] == "R"
    df["episode_id"] = None
    df.loc[r, "episode_id"] = episodes(df[r], int(cfg["nlrb"]["campaign_window_days"]))
    out = p(cfg, "interim", "cases.parquet")
    write_table(df, out)
    review = pd.concat(log) if log else pd.DataFrame(columns=["case_number", "issue"])
    write_table(review, p(cfg, "outputs", "review", "case_review_log.csv"))
    print(f"cases: {len(df):,} -> {out.relative_to(cfg['_root'])}")
    print(df.groupby(["case_type", df["date_filed"].str[:4]]).size().unstack(0).fillna(0).astype(int).to_string())
    return df


def spotcheck(cfg, df: pd.DataFrame) -> None:
    n = cfg["nlrb"]
    s = df[df["case_family"] == "R"].sample(min(n["spotcheck_n"], (df["case_family"] == "R").sum()),
                                           random_state=n["spotcheck_seed"])
    cols = ["case_number", "case_type", "date_filed", "case_name", "unit_city", "unit_state", "unit_employees", "url"]
    write_table(s[cols].assign(verified_on_nlrb_gov="", verifier="", note=""),
                p(cfg, "outputs", "review", "nlrb_spotcheck.csv"))


def main() -> int:
    cfg = load_config()
    df = build(cfg)
    spotcheck(cfg, df)
    return 0


if __name__ == "__main__":
    sys.exit(main())
