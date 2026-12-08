"""Synthetic raw inputs in the documented source layouts (for tests and smoke runs only; values are random).
Texas rows are generated on purpose: they are outside the study scope and must be filtered out.

    python -m tests.fixtures /tmp/nlrb_fixture
    PROJECT_ROOT=/tmp/nlrb_fixture python run_pipeline.py --stage build --allow-unfrozen
"""
from __future__ import annotations

import io
import json
import sqlite3
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

STATES = {"GA": "13", "AL": "01", "SC": "45", "NC": "37", "TN": "47", "TX": "48"}
REGION = {"GA": "10", "AL": "10", "SC": "10", "NC": "10", "TN": "15", "TX": "16"}
COUNTY_SUFFIX = ["001", "003", "005"]
CITY_ROOTS = ["Alder", "Birch", "Cedar"]
TITLES = {"333": "Machinery manufacturing", "335": "Electrical equipment and appliance mfg.",
          "336": "Transportation equipment manufacturing", "3351": "Electric lighting equipment mfg.",
          "3352": "Household appliance manufacturing", "3353": "Electrical equipment manufacturing",
          "3359": "Other electrical equipment and components", "3361": "Motor vehicle manufacturing",
          "3362": "Motor vehicle body and trailer mfg.", "3363": "Motor vehicle parts manufacturing",
          "3364": "Aerospace product and parts mfg."}
LEAF = ["333", "3351", "3352", "3353", "3359", "3361", "3362", "3363", "3364"]
NAICS6 = {"333": "333611", "3351": "335131", "3352": "335220", "3353": "335311", "3359": "335911",
          "3361": "336111", "3362": "336211", "3363": "336350", "3364": "336413"}
WORDS = {"333": "Turbine Works", "3351": "Lamp Company", "3352": "Appliance Plant", "3353": "Switchgear",
         "3359": "Battery Cells", "3361": "Vehicle Assembly", "3362": "Trailer Company", "3363": "Axle Systems",
         "3364": "Aerostructures"}
QCEW_COLS = ["area_fips", "own_code", "industry_code", "agglvl_code", "size_code", "year", "qtr", "disclosure_code",
             "area_title", "own_title", "industry_title", "agglvl_title", "size_title", "qtrly_estabs_count",
             "month1_emplvl", "month2_emplvl", "month3_emplvl", "total_qtrly_wages", "taxable_qtrly_wages",
             "qtrly_contributions", "avg_wkly_wage", "oty_disclosure_code"]


def geography() -> pd.DataFrame:
    rows = []
    for st, sf in STATES.items():
        for i, cs in enumerate(COUNTY_SUFFIX):
            rows.append({"STATE": st, "STATEFP": sf, "COUNTYFP": cs, "county_fips": sf + cs,
                         "COUNTYNAME": f"{CITY_ROOTS[i]} County", "city": f"{CITY_ROOTS[i]}ton",
                         "zip_a": f"{int(sf) * 1000 + i * 10 + 100:05d}"[-5:], "zip_b": f"{int(sf) * 1000 + i * 10 + 105:05d}"[-5:]})
    return pd.DataFrame(rows)


def write_geo(root: Path, geo: pd.DataFrame) -> None:
    d = root / "data" / "raw" / "geo"
    d.mkdir(parents=True, exist_ok=True)
    cl = geo.assign(COUNTYNS="00000000", CLASSFP="H1", FUNCSTAT="A")
    cl[["STATE", "STATEFP", "COUNTYFP", "COUNTYNS", "COUNTYNAME", "CLASSFP", "FUNCSTAT"]].to_csv(
        d / "national_county2020.txt", sep="|", index=False)
    pl = geo.assign(PLACEFP="00100", PLACENS="00000000", PLACENAME=geo["city"] + " city", TYPE="INCORPORATED PLACE",
                    CLASSFP="C1", FUNCSTAT="A")
    twin = geo[geo["STATE"] == "GA"].iloc[:2].assign(PLACEFP="00200", PLACENAME="Twin Rivers city", TYPE="INCORPORATED PLACE",
                                                    CLASSFP="C1", FUNCSTAT="A", PLACENS="00000000")
    pl = pd.concat([pl, twin])
    pl[["STATE", "STATEFP", "COUNTYFP", "COUNTYNAME", "PLACEFP", "PLACENS", "PLACENAME", "TYPE", "CLASSFP",
        "FUNCSTAT"]].to_csv(d / "national_place_by_county2020.txt", sep="|", index=False)
    z = []
    for r in geo.itertuples():
        z.append((r.zip_a, r.county_fips, 1000))
        nb = geo[(geo["STATE"] == r.STATE) & (geo["county_fips"] != r.county_fips)].iloc[0]["county_fips"]
        z += [(r.zip_b, r.county_fips, 600), (r.zip_b, nb, 400)]
    z = pd.DataFrame(z, columns=["GEOID_ZCTA5_20", "GEOID_COUNTY_20", "AREALAND_PART"])
    z = z.assign(OID_ZCTA5_20=range(len(z)), NAMELSAD_ZCTA5_20="ZCTA5 " + z["GEOID_ZCTA5_20"], AREALAND_ZCTA5_20=1000,
                 AREAWATER_ZCTA5_20=0, MTFCC_ZCTA5_20="G6350", CLASSFP_ZCTA5_20="B5", FUNCSTAT_ZCTA5_20="S",
                 OID_COUNTY_20=0, NAMELSAD_COUNTY_20="", AREALAND_COUNTY_20=0, AREAWATER_COUNTY_20=0,
                 MTFCC_COUNTY_20="G4020", CLASSFP_COUNTY_20="H1", FUNCSTAT_COUNTY_20="A", AREAWATER_PART=0)
    cols = ["OID_ZCTA5_20", "GEOID_ZCTA5_20", "NAMELSAD_ZCTA5_20", "AREALAND_ZCTA5_20", "AREAWATER_ZCTA5_20",
            "MTFCC_ZCTA5_20", "CLASSFP_ZCTA5_20", "FUNCSTAT_ZCTA5_20", "OID_COUNTY_20", "GEOID_COUNTY_20",
            "NAMELSAD_COUNTY_20", "AREALAND_COUNTY_20", "AREAWATER_COUNTY_20", "MTFCC_COUNTY_20", "CLASSFP_COUNTY_20",
            "FUNCSTAT_COUNTY_20", "AREALAND_PART", "AREAWATER_PART"]
    z[cols].to_csv(d / "tab20_zcta520_county20_natl.txt", sep="|", index=False)


def qcew_frame(geo: pd.DataFrame, years: range, rng) -> pd.DataFrame:
    rows = []
    for r in geo.itertuples():
        for code in LEAF:
            if rng.random() < 0.15:
                continue
            est = int(rng.integers(1, 12))
            emp = float(rng.lognormal(6, 0.6))
            aww = float(rng.normal(1100, 150))
            sup = rng.random() < 0.15
            for y in years:
                for q in (1, 2, 3, 4):
                    est = max(1, est + int(rng.integers(-1, 2)))
                    emp *= float(np.exp(rng.normal(0.005, 0.03)))
                    aww *= float(np.exp(rng.normal(0.007, 0.01)))
                    m = [emp * float(np.exp(rng.normal(0, 0.01))) for _ in range(3)]
                    rows.append({"area_fips": r.county_fips, "state": r.STATE, "industry_code": code, "year": y, "qtr": q,
                                 "estab": est, "m1": m[0], "m2": m[1], "m3": m[2], "wages": aww * 13 * np.mean(m),
                                 "sup": sup or rng.random() < 0.03})
    return pd.DataFrame(rows)


def write_qcew(root: Path, geo: pd.DataFrame, years: range, rng) -> pd.DataFrame:
    leaf = qcew_frame(geo, years, rng)
    parent = leaf[leaf["industry_code"].isin(["3351", "3352", "3353", "3359"])].assign(industry_code="335")
    p336 = leaf[leaf["industry_code"].str.startswith("336")].assign(industry_code="336")
    agg = pd.concat([parent, p336]).groupby(["area_fips", "state", "industry_code", "year", "qtr"], as_index=False).agg(
        estab=("estab", "sum"), m1=("m1", "sum"), m2=("m2", "sum"), m3=("m3", "sum"), wages=("wages", "sum"), sup=("sup", "max"))
    cty = pd.concat([leaf, agg], ignore_index=True)
    st = cty.groupby(["state", "industry_code", "year", "qtr"], as_index=False).agg(
        estab=("estab", "sum"), m1=("m1", "sum"), m2=("m2", "sum"), m3=("m3", "sum"), wages=("wages", "sum"))
    st["area_fips"] = st["state"].map(STATES) + "000"
    st["sup"] = False
    unk = st.assign(area_fips=st["state"].map(STATES) + "999", estab=1, sup=True)
    allr = pd.concat([cty.assign(level="county"), unk.assign(level="county"), st.assign(level="state")], ignore_index=True)
    allr["agglvl_code"] = np.where(allr["level"] == "state", np.where(allr["industry_code"].str.len() == 3, "55", "56"),
                                   np.where(allr["industry_code"].str.len() == 3, "75", "76"))
    d = root / "data" / "raw" / "qcew"
    d.mkdir(parents=True, exist_ok=True)
    for y in years:
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            for code, g in allr[allr["year"] == y].groupby("industry_code"):
                sup = g["sup"].astype(bool)
                emp = g[["m1", "m2", "m3"]].round().astype(int)
                out = pd.DataFrame({
                    "area_fips": g["area_fips"], "own_code": 5, "industry_code": code, "agglvl_code": g["agglvl_code"],
                    "size_code": 0, "year": y, "qtr": g["qtr"], "disclosure_code": np.where(sup, "N", ""),
                    "area_title": g["area_fips"] + " area", "own_title": "Private", "industry_title": f"NAICS {code} {TITLES[code]}",
                    "agglvl_title": "", "size_title": "All establishment sizes", "qtrly_estabs_count": g["estab"],
                    "month1_emplvl": np.where(sup, 0, emp["m1"]), "month2_emplvl": np.where(sup, 0, emp["m2"]),
                    "month3_emplvl": np.where(sup, 0, emp["m3"]), "total_qtrly_wages": np.where(sup, 0, g["wages"].round()),
                    "taxable_qtrly_wages": 0, "qtrly_contributions": 0,
                    "avg_wkly_wage": np.where(sup, 0, (g["wages"] / (13 * emp.mean(axis=1).clip(lower=1))).round()),
                    "oty_disclosure_code": ""})
                govt = out.iloc[:3].assign(own_code=1, own_title="Federal Government")
                text = pd.concat([out, govt])[QCEW_COLS].to_csv(index=False)
                zf.writestr(f"{y}.q1-q4.by_industry/{y}.q1-q4 {code} NAICS {code} {TITLES[code]}.csv", text)
            zf.writestr(f"{y}.q1-q4.by_industry/{y}.q1-q4 10 10 Total, all industries.csv", ",".join(QCEW_COLS) + "\n")
        (d / f"{y}_qtrly_by_industry.zip").write_bytes(buf.getvalue())
    return leaf


def write_cpi(root: Path) -> None:
    d = root / "data" / "raw" / "cpi"
    d.mkdir(parents=True, exist_ok=True)
    ids = {"CUUR0000SA0": 229.6, "CUUR0300SA0": 224.0, "CUUR0350SA0": None, "CUUR0360SA0": None, "CUUR0370SA0": None}
    rates = {"CUUR0000SA0": 0.025, "CUUR0300SA0": 0.026, "CUUR0350SA0": 0.027, "CUUR0360SA0": 0.024, "CUUR0370SA0": 0.029}
    for lo, hi in ((2012, 2021), (2022, 2025)):
        series = []
        for sid, base in ids.items():
            data = []
            for y in range(hi, lo - 1, -1):
                for m in range(12, 0, -1):
                    if y == 2025 and m == 10:
                        continue
                    t = (y - 2012) * 12 + m - 1
                    if base is None:
                        if (y, m) < (2017, 12):
                            continue
                        v = 100 * (1 + rates[sid] / 12) ** (t - 71)
                    else:
                        v = base * (1 + rates[sid] / 12) ** t
                    v *= 1 + 0.002 * np.sin(m)
                    data.append({"year": str(y), "period": f"M{m:02d}", "periodName": "", "value": f"{v:.3f}", "footnotes": [{}]})
            series.append({"seriesID": sid, "data": data})
        res = {"status": "REQUEST_SUCCEEDED", "responseTime": 50, "message": [], "Results": {"series": series}}
        (d / f"bls_cpi_{lo}_{hi}.json").write_text(json.dumps(res))


def establishments(geo: pd.DataFrame, leaf: pd.DataFrame) -> pd.DataFrame:
    cells = leaf[["area_fips", "industry_code"]].drop_duplicates()
    g = geo.set_index("county_fips")
    rows = []
    for k, c in enumerate(cells.itertuples(index=False)):
        r = g.loc[c.area_fips]
        rows.append({"name": f"{r['city'].split('ton')[0]} {WORDS[c.industry_code]} {k}", "group": c.industry_code,
                     "naics": NAICS6[c.industry_code], "county_fips": c.area_fips, "state": r["STATE"], "city": r["city"],
                     "zip": r["zip_a"] if k % 4 else r["zip_b"], "street": f"{100 + k} Industrial Pkwy"})
    for r in geo.itertuples():
        rows.append({"name": f"{r.city} Regional Hospital", "group": "non-target", "naics": "622110", "county_fips": r.county_fips,
                     "state": r.STATE, "city": r.city, "zip": r.zip_a, "street": "1 Medical Dr"})
    return pd.DataFrame(rows)


def write_osha(root: Path, est: pd.DataFrame) -> None:
    d = root / "data" / "raw" / "osha"
    d.mkdir(parents=True, exist_ok=True)
    o = pd.DataFrame({"id": range(len(est)), "establishment_name": est["name"], "company_name": est["name"] + " Holdings",
                      "street_address": est["street"], "city": est["city"].str.upper(), "state": est["state"],
                      "zip_code": est["zip"], "naics_code": est["naics"], "industry_description": "",
                      "establishment_type": 1, "size": 22, "annual_average_employees": 250, "total_hours_worked": 500000,
                      "year_filing_for": 2023})
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("ITA_300A_Summary_Data_2023.csv", o.to_csv(index=False))
    (d / "2023_ITA_300A_Summary_Data_2023_through_12-31-2024.zip").write_bytes(buf.getvalue())
    o.iloc[::3].assign(year_filing_for=2025).to_csv(d / "2025_ITA_300A_Summary_Data_2025_through_08-31-2026.csv", index=False)


def cases(geo: pd.DataFrame, est: pd.DataFrame, years: range, rng) -> list[dict]:
    out, n = [], 100000
    g = geo.set_index("county_fips")
    unions = ["International Union, United Automobile, Aerospace and Agricultural Implement Workers of America (UAW)",
              "Teamsters Local Union No. 728", "International Association of Machinists and Aerospace Workers (IAM)"]
    for e in est.itertuples(index=False):
        r = g.loc[e.county_fips]
        for y in years:
            for q in (1, 2, 3, 4):
                for typ, lam in (("RC", 0.035), ("CA", 0.10), ("RM", 0.004), ("RD", 0.004)):
                    for _ in range(rng.poisson(lam)):
                        n += 1
                        day = pd.Timestamp(year=y, month=3 * q - 2, day=1) + pd.Timedelta(days=int(rng.integers(0, 89)))
                        out.append({"case_number": f"{REGION[e.state]}-{typ}-{n:06d}", "case_type": typ, "employer": e.name,
                                    "state": e.state, "city": e.city if rng.random() > 0.05 else r["city"].upper(),
                                    "zip": e.zip, "street": e.street, "date": day.strftime("%Y-%m-%d"),
                                    "union": unions[int(rng.integers(0, 3))], "voters": int(rng.integers(8, 400)),
                                    "addon": rng.random() < 0.05, "a5": rng.random() < 0.4, "placeholder": rng.random() < 0.5})
    return out


def write_nlrb(root: Path, recs: list[dict]) -> None:
    d = root / "data" / "raw" / "nlrb"
    d.mkdir(parents=True, exist_ok=True)
    db = d / "nlrb.db"
    if db.exists():
        db.unlink()
    con = sqlite3.connect(db)
    con.executescript("""
    create table filing (case_number text primary key, name text, case_type text, url text, city text, state text,
      date_filed text, region_assigned text, status text, date_closed text, reason_closed text,
      number_of_eligible_voters int, number_of_voters_on_petition_or_charge int, certified_representative text,
      created_at timestamp, updated_at timestamp, last_checked_at timestamp);
    create table participant (case_number text, participant text, type text, subtype text, address text, address_1 text,
      address_2 text, city text, state text, zip text, phone_number text, created_at timestamp);
    create table allegation (case_number text, allegation text, created_at timestamp);
    create table sought_unit (case_number text, unit_sought text, created_at timestamp);
    create table voting_unit (voting_unit_id integer primary key autoincrement, case_number text, unit_id text, description text, created_at timestamp);
    create table docket (case_number text, date text, document text, actor text, url text, created_at timestamp);
    create table filing_group (root_case_number text, case_number text primary key, created_at timestamp, updated_at timestamp);
    """)
    for r in recs:
        cn, typ = r["case_number"], r["case_type"]
        con.execute("insert into filing values (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (cn, r["employer"], typ, f"https://www.nlrb.gov/case/{cn}", r["city"], r["state"], r["date"],
                     "Region 10, Atlanta, Georgia", "Closed", r["date"], "Withdrawal Adjusted", None, r["voters"], None,
                     None, None, None))
        block = f"{r['city']}, {r['state']}\n{r['zip']}-1234"
        if typ == "CA":
            ph = r["placeholder"]
            con.execute("insert into participant values (?,?,?,?,?,?,?,?,?,?,?,?)",
                        (cn, r["employer"], "Charged Party / Respondent", "Employer", block, r["street"], None,
                         "Charged Party Address City" if ph else r["city"], "Charged Party Address State" if ph else r["state"],
                         "Charged Party Address Zip" if ph else r["zip"], None, None))
            con.execute("insert into participant values (?,?,?,?,?,?,?,?,?,?,?,?)",
                        (cn, r["union"], "Charging Party", "Union", "Atlanta, GA\n30303", "1 Union Sq", None, "Atlanta", "GA",
                         "30303", None, None))
            for a in (["8(a)(1) Coercive Statements (Threats, Promises of Benefits, etc.)"]
                      + (["8(a)(5) Refusal to Bargain/Bad Faith Bargaining (incl'g surface bargaining/direct dealing)"] if r["a5"]
                         else ["8(a)(3) Discharge of Employee"])):
                con.execute("insert into allegation values (?,?,?)", (cn, a, None))
        else:
            emp_type = "Petitioner" if typ == "RM" else "Employer"
            con.execute("insert into participant values (?,?,?,?,?,?,?,?,?,?,?,?)",
                        (cn, r["employer"], emp_type, "Employer", block, r["street"], None, r["city"], r["state"], r["zip"], None, None))
            con.execute("insert into participant values (?,?,?,?,?,?,?,?,?,?,?,?)",
                        (cn, r["union"], "Involved Party" if typ in ("RM", "RD") else "Petitioner", "Union",
                         "Atlanta, GA\n30303", "1 Union Sq", None, "Atlanta", "GA", "30303", None, None))
            unit = "All full-time and regular part-time production and maintenance employees"
            if r["addon"]:
                unit += " (self-determination election to join the existing unit)"
            con.execute("insert into sought_unit values (?,?,?)", (cn, unit, None))
            con.execute("insert into docket values (?,?,?,?,?,?)",
                        (cn, r["date"], f"Signed {typ} Petition", "Petitioner", f"https://apps.nlrb.gov/link/document.aspx/{cn}", None))
        con.execute("insert into filing_group values (?,?,?,?)", (cn, cn, None, None))
    con.commit()
    con.close()
    with zipfile.ZipFile(d / "nlrb.db.zip", "w", zipfile.ZIP_DEFLATED) as zf:
        zf.write(db, "nlrb.db")
    db.unlink()


def simulate_review(root: Path, case_types=("RC", "RM")) -> int:
    path = Path(root) / "data" / "manual" / "naics_review.csv"
    rev = pd.read_csv(path, dtype=str).fillna("")
    m = rev["case_type"].isin(case_types)
    rev.loc[m, "industry_group"] = rev.loc[m, "suggested_group"].replace("", "non-target")
    rev.loc[m, "naics_assigned"] = rev.loc[m, "osha_naics"]
    rev.loc[m, "naics_source"] = "Tier 3: OSHA ITA (fixture review)"
    rev.loc[m, "naics_level"] = "6"
    rev.loc[m, "naics_confidence"] = np.where(rev.loc[m, "osha_method"].eq("exact_zip"), "High", "Medium")
    rev.loc[m, "naics_reviewer"] = "fixture"
    rev.loc[m, "naics_review_date"] = "2026-11-17"
    rev.to_csv(path, index=False)
    return int(m.sum())


def make(root: Path, seed: int = 7, first_year: int = 2013, last_year: int = 2025) -> Path:
    root = Path(root)
    rng = np.random.default_rng(seed)
    years = range(first_year, last_year + 1)
    geo = geography()
    write_geo(root, geo)
    leaf = write_qcew(root, geo, years, rng)
    write_cpi(root)
    est = establishments(geo, leaf)
    write_osha(root, est)
    write_nlrb(root, cases(geo, est, years, rng))
    return root


if __name__ == "__main__":
    print(make(Path(sys.argv[1] if len(sys.argv) > 1 else "fixture_root")))


def draft_config(text: str) -> str:
    """The repository's prereg.yaml as a draft, so tests that run scripts/freeze.py on fixture data work after the
    real study has been frozen (the copy lives in a temporary folder; the repository file is never changed)."""
    import re
    text = re.sub(r'^(\s*status:\s*)"frozen"', r'\1"draft"', text, count=1, flags=re.M)
    text = re.sub(r'^(\s*frozen_at_utc:\s*)"[^"]*"', r"\1null", text, count=1, flags=re.M)
    text = re.sub(r'^(\s*analysis_mode:\s*)"[^"]*"', r"\1null", text, count=1, flags=re.M)
    return text
