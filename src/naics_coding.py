"""NAICS coding of NLRB cases: OSHA ITA establishment match (Tier 3), keyword screen, manual review merge.

    python -m src.naics_coding            # build OSHA reference, match, write/refresh data/manual/naics_review.csv, merge
"""
from __future__ import annotations

import glob
import io
import re
import shutil
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from rapidfuzz import fuzz, process

from .config import load_config, load_lexicon, p
from .utils import name_variants, norm_city, write_table, zip5

REVIEW_COLS = ["naics_assigned", "naics_source", "naics_level", "naics_confidence", "industry_group",
               "naics_reviewer", "naics_review_date", "naics_notes"]
TIERS = ["High", "Medium", "Low", "Unclassified"]


def noncapturing(pattern: str) -> str:
    return re.sub(r"(?<!\\)\((?!\?)", "(?:", pattern)


def prefix_map(cfg) -> list[tuple[str, str]]:
    pairs = [(pre, g) for g, spec in cfg["industries"]["groups"].items() for pre in spec["naics_prefixes"]]
    return sorted(pairs, key=lambda x: -len(x[0]))


def naics_group(code, pmap, excluded) -> str | None:
    c = re.sub(r"\D", "", str(code or ""))
    if not c or any(c.startswith(e) for e in excluded):
        return None
    for pre, g in pmap:
        if c.startswith(pre):
            return g
    return None


def read_osha_file(path: str) -> pd.DataFrame:
    def _read(buf) -> pd.DataFrame:
        raw = buf.read()
        for enc in ("utf-8", "latin-1"):
            try:
                return pd.read_csv(io.BytesIO(raw), dtype=str, encoding=enc, low_memory=False)
            except UnicodeDecodeError:
                continue
        raise ValueError(f"cannot decode {path}")
    if path.endswith(".zip"):
        with zipfile.ZipFile(path) as zf:
            frames = [_read(zf.open(m)) for m in zf.namelist() if m.lower().endswith(".csv")]
        df = pd.concat(frames, ignore_index=True)
    else:
        with open(path, "rb") as fh:
            df = _read(fh)
    df.columns = [c.strip().lower() for c in df.columns]
    return df


def osha_reference(cfg) -> pd.DataFrame:
    files = sorted(glob.glob(str(p(cfg, "raw", "osha", "*"))))
    files = [f for f in files if f.endswith((".zip", ".csv"))]
    if not files:
        print("  [WARN] no OSHA ITA files; Tier 3 matching skipped")
        return pd.DataFrame(columns=["name_norm", "zip", "city_key", "state", "naics", "year", "osha_name"])
    pmap, excl = prefix_map(cfg), cfg["industries"]["excluded_prefixes"]
    frames = []
    for f in files:
        d = read_osha_file(f)
        zcol = "zip_code" if "zip_code" in d else "zip"
        ycol = next((c for c in ("year_filing_for", "year_of_filing", "year") if c in d), None)
        d = d[d["state"].str.upper().isin(cfg["scope"]["states"])]
        rows = pd.DataFrame({
            "osha_name": d["establishment_name"], "company_name": d.get("company_name"),
            "zip": d[zcol].map(zip5), "city_key": d["city"].map(norm_city), "state": d["state"].str.upper(),
            "naics": d["naics_code"].str.replace(r"\D", "", regex=True),
            "year": d[ycol] if ycol else None,
            "employees": pd.to_numeric(d.get("annual_average_employees"), errors="coerce"),
        })
        frames.append(rows)
    ref = pd.concat(frames, ignore_index=True)
    ref["variants"] = [name_variants(a, b) for a, b in zip(ref["osha_name"], ref["company_name"])]
    ref = ref.explode("variants").rename(columns={"variants": "name_norm"}).dropna(subset=["name_norm"])
    ref = ref[ref["name_norm"].str.len() >= int(cfg["naics_coding"]["min_name_chars"])]
    ref["osha_group"] = ref["naics"].map(lambda c: naics_group(c, pmap, excl))
    ref = ref.drop_duplicates(["name_norm", "zip", "naics"])
    write_table(ref.drop(columns=["company_name"]), p(cfg, "interim", "osha_establishments.parquet"))
    return ref


def osha_labels(hits: pd.DataFrame) -> list[str]:
    """Distinct groups among matched OSHA ITA records; a record with a NAICS outside the target groups counts as
    'non-target', so a match that mixes a target and a non-target establishment is a conflict, not a single group."""
    labels = set()
    for g, n in zip(hits["osha_group"], hits["naics"]):
        if isinstance(g, str) and g:
            labels.add(g)
        elif isinstance(n, str) and re.sub(r"\D", "", n):
            labels.add("non-target")
    return sorted(labels)


def match_osha(cfg, cases: pd.DataFrame, ref: pd.DataFrame) -> pd.DataFrame:
    thr = float(cfg["naics_coding"]["fuzzy_threshold"])
    by_zip = {k: g for k, g in ref.groupby("zip")}
    by_city = {k: g for k, g in ref.groupby(["state", "city_key"])}
    out = []
    for r in cases.itertuples(index=False):
        variants = [v for v in str(r.employer_variants or "").split("|") if v]
        best = None
        for block_name, block in (("zip", by_zip.get(r.facility_zip)), ("city", by_city.get((r.unit_state, r.unit_key)))):
            if block is None or not variants:
                continue
            names = block["name_norm"].tolist()
            exact = block[block["name_norm"].isin(variants)]
            if len(exact):
                best = ("exact_" + block_name, 100.0, exact)
                break
            scored = [process.extractOne(v, names, scorer=fuzz.token_sort_ratio) for v in variants]
            scored = [s for s in scored if s and s[1] >= thr]
            if scored:
                top = max(s[1] for s in scored)
                hit_names = {s[0] for s in scored if s[1] == top}
                best = ("fuzzy_" + block_name, float(top), block[block["name_norm"].isin(hit_names)])
                break
        if best is None:
            out.append({"case_number": r.case_number})
            continue
        method, score, hits = best
        labels = osha_labels(hits)
        groups = [g for g in labels if g != "non-target"]
        naics = hits["naics"].mode().iloc[0] if len(hits) else None
        is_mfg = hits["naics"].fillna("").str[:2].isin(["31", "32", "33"]).any()
        out.append({"case_number": r.case_number, "osha_method": method, "osha_score": score,
                    "osha_name": hits["osha_name"].iloc[0], "osha_naics": naics,
                    "osha_naics_all": ";".join(sorted(set(hits["naics"].dropna()))),
                    "osha_group": groups[0] if len(labels) == 1 and groups else None,
                    "osha_conflict": int(len(labels) > 1), "osha_mfg": int(is_mfg)})
    return pd.DataFrame(out)


def keyword_screen(cases: pd.DataFrame, lex: dict) -> pd.DataFrame:
    text = (cases["employer_name_raw"].fillna("") + " " + cases["case_name"].fillna("") + " "
            + cases["unit_text"].fillna("")).str.lower()
    hits = pd.DataFrame(index=cases.index)
    for g, pats in lex["groups"].items():
        pat = "|".join(noncapturing(x) for x in pats)
        hits[g] = text.str.count(pat)
    generic = text.str.contains("|".join(noncapturing(x) for x in lex["generic_manufacturing"]), regex=True)
    nontarget = text.str.contains("|".join(noncapturing(x) for x in lex["non_target_hints"]), regex=True)
    top = hits.idxmax(axis=1).where(hits.max(axis=1) > 0)
    ties = hits.eq(hits.max(axis=1), axis=0).sum(axis=1) > 1
    return pd.DataFrame({
        "case_number": cases["case_number"],
        "keyword_group": top.where(~ties),
        "keyword_hits": hits.apply(lambda r: ";".join(f"{k}:{int(v)}" for k, v in r.items() if v > 0), axis=1),
        "generic_mfg": generic.astype(int), "non_target_hint": nontarget.astype(int),
    })


def seed_matches(cfg, cases: pd.DataFrame) -> pd.DataFrame:
    path = p(cfg, "manual", "employer_naics_seed.csv")
    cols = ["case_number", "seed_group", "seed_naics", "seed_confidence", "seed_source"]
    if not path.exists():
        return pd.DataFrame(columns=cols)
    seed = pd.read_csv(path, dtype=str).fillna("")
    seed = seed[seed["employer_regex"].str.strip() != ""]
    pmap, excl = prefix_map(cfg), cfg["industries"]["excluded_prefixes"]
    text = cases["employer_variants"].fillna("").str.replace("|", " ; ", regex=False)
    hit = pd.Series(False, index=cases.index)
    out = pd.DataFrame(index=cases.index, columns=cols[1:])
    for r in seed.itertuples(index=False):
        m = ~hit & text.str.contains(noncapturing(r.employer_regex), case=False, regex=True)
        if r.state:
            m &= cases["unit_state"].eq(r.state)
        g = naics_group(r.naics, pmap, excl) or "non-target"
        out.loc[m, cols[1:]] = [g, r.naics, r.confidence or "Medium", r.source]
        hit |= m
    return out[hit].assign(case_number=cases.loc[hit, "case_number"])[cols]


def suggest(cfg, df: pd.DataFrame) -> pd.DataFrame:
    auto = cfg["naics_coding"]["auto_confidence"]

    def rule(r) -> tuple[str | None, str | None, str | None]:
        if isinstance(r.seed_group, str) and r.seed_group:
            return r.seed_group, "Seed file: " + str(r.seed_source), r.seed_confidence
        m = r.osha_method if isinstance(r.osha_method, str) else None
        if m and not r.osha_conflict and isinstance(r.osha_group, str):
            return r.osha_group, "Tier 3: OSHA ITA " + m, auto[m]
        if m and not r.osha_conflict and isinstance(r.osha_naics, str) and r.osha_naics:
            return "non-target", "Tier 3: OSHA ITA " + m, auto[m]
        if isinstance(r.keyword_group, str):
            return r.keyword_group, "keyword", auto["keyword"]
        return None, None, None

    res = [rule(r) for r in df.itertuples(index=False)]
    return df.assign(suggested_group=[x[0] for x in res], suggested_source=[x[1] for x in res],
                     suggested_confidence=[x[2] for x in res])


def _cell_str(v) -> str:
    if v is None or (isinstance(v, float) and np.isnan(v)) or v is pd.NaT:
        return ""
    if isinstance(v, (datetime, pd.Timestamp)):
        return pd.Timestamp(v).strftime("%Y-%m-%d")
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v).strip()


def _norm_review(d: pd.DataFrame) -> pd.DataFrame:
    d = d.rename(columns=lambda c: str(c).strip())
    keep = ["case_number", *[c for c in REVIEW_COLS if c in d]]
    d = d[keep].copy()
    for c in keep:
        d[c] = d[c].map(_cell_str)
    if "naics_review_date" in d:
        d["naics_review_date"] = d["naics_review_date"].map(
            lambda s: pd.Timestamp(s).strftime("%Y-%m-%d") if re.fullmatch(r"\d{4}-\d{2}-\d{2}( .*)?", s) else s)
    for c in ("industry_group", "naics_assigned", "naics_level"):
        if c in d:
            d[c] = d[c].str.replace(r"^(\d+)\.0$", r"\1", regex=True)
    return d[d["case_number"] != ""].drop_duplicates("case_number", keep="last")


def review_books(cfg) -> list[Path]:
    """Coding workbooks in data/manual, oldest first; a later workbook wins for every case it contains."""
    books = [x for x in p(cfg, "manual", mkdir=False).glob("naics_review*.xlsx") if not x.name.startswith("~$")]
    return sorted(books, key=lambda f: f.stat().st_mtime)


def is_reviewed(d: pd.DataFrame) -> pd.Series:
    """A code counts as reviewed only with a confidence tier AND the reviewer's initials; anything else is a draft."""
    return d["naics_confidence"].isin(TIERS) & d["naics_reviewer"].fillna("").str.strip().ne("")


def prior_entries(cfg) -> pd.DataFrame:
    cols = ["case_number", *REVIEW_COLS]
    out = pd.DataFrame(columns=cols)
    path = p(cfg, "manual", "naics_review.csv")
    if path.exists():
        out = _norm_review(pd.read_csv(path, dtype=str))
    for x in review_books(cfg):
        d = _norm_review(pd.read_excel(x, sheet_name="coding", dtype=object))
        out = pd.concat([out[~out["case_number"].isin(d["case_number"])], d], ignore_index=True)
    return out.reindex(columns=cols).fillna("")


def review_sheet(cfg, df: pd.DataFrame) -> pd.DataFrame:
    nc = cfg["naics_coding"]
    signal = (df["osha_mfg"].fillna(0).astype(int).eq(1) | df["keyword_group"].notna() | df["generic_mfg"].eq(1)
              | df["seed_group"].notna())
    must = df["case_type"].isin(nc["review_all_case_types"])
    pool = df[~must & ~signal]
    audit = pool.sample(min(int(nc["audit_sample_n"]), len(pool)), random_state=int(nc["audit_seed"])).index
    df = df.assign(audit_sample=df.index.isin(audit).astype(int))
    pri = np.select([must, df["osha_group"].notna(), df["keyword_group"].notna(), signal, df["audit_sample"] == 1],
                    [1, 2, 3, 4, 5], 9)
    df = df.assign(priority=pri)
    sheet = df[df["priority"] < 9].copy()
    cols = ["priority", "audit_sample", "case_number", "case_type", "date_filed", "case_name", "employer_name_raw",
            "unit_city", "unit_state", "facility_street", "facility_city", "facility_zip", "county_fips",
            "county_confidence", "unit_employees", "petitioner", "charging_union", "unit_text", "allegations",
            "url", "petition_doc_url", "osha_method", "osha_score", "osha_name", "osha_naics", "osha_naics_all",
            "osha_conflict", "seed_naics", "seed_source", "keyword_group", "keyword_hits", "non_target_hint", "suggested_group",
            "suggested_source", "suggested_confidence"]
    sheet = sheet[cols].sort_values(["priority", "case_type", "date_filed"])
    path = p(cfg, "manual", "naics_review.csv")
    prior = prior_entries(cfg)
    if path.exists():
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        shutil.copy(path, p(cfg, "manual", "backups", f"naics_review_{stamp}.csv"))
    if len(prior):
        sheet = sheet.merge(prior, on="case_number", how="left")
    for c in REVIEW_COLS:
        if c not in sheet:
            sheet[c] = ""
    write_table(sheet, path)
    return df


def boundary_flags(cfg, df: pd.DataFrame) -> pd.Series:
    """Boundary cases: a 'decision:' flag in the assisted suggestions (released rows only) or in the coder's notes.

    Fixed before the freeze; used by the boundary sensitivity (outcome without these cases) and the feasibility bounds.
    """
    from .assist import for_workbook  # local import: assist has no dependency on this module

    sug, _ = for_workbook(p(cfg, "manual", mkdir=False), df["case_number"])
    flagged = set(sug.loc[sug["assist_flags"].str.contains("decision:", regex=False), "case_number"])
    notes = df["naics_notes"].fillna("").str.contains("decision:", regex=False)
    return df["case_number"].isin(flagged) | notes


def finalize(cfg, df: pd.DataFrame) -> pd.DataFrame:
    pmap, excl = prefix_map(cfg), cfg["industries"]["excluded_prefixes"]
    groups = cfg["industries"]["groups"]
    rev = pd.read_csv(p(cfg, "manual", "naics_review.csv"), dtype=str)
    rev = rev[["case_number", *REVIEW_COLS]].fillna("")
    df = df.drop(columns=[c for c in REVIEW_COLS if c in df]).merge(rev, on="case_number", how="left")
    for c in REVIEW_COLS:
        df[c] = df[c].fillna("")
    reviewed = is_reviewed(df)
    entered = (df["industry_group"] != "") | (df["naics_confidence"] != "")
    df["naics_draft"] = (entered & ~reviewed).astype(int)  # entered without initials: treated as unreviewed

    def reviewed_group(ig: str, code: str) -> str | None:
        if ig in groups or ig == "non-target":
            return ig
        g = naics_group(code, pmap, excl)
        if g:
            return g
        return "non-target" if re.fullmatch(r"\d{2,6}", code or "") else None

    rev_group = [reviewed_group(a, b) for a, b in zip(df["industry_group"], df["naics_assigned"])]
    df["industry_group"] = np.where(reviewed, rev_group, df["suggested_group"])
    df["naics_confidence"] = np.where(reviewed, df["naics_confidence"], df["suggested_confidence"].fillna("Unclassified"))
    df["naics_source"] = np.where(reviewed, df["naics_source"], df["suggested_source"].fillna(""))
    df["naics_assigned"] = np.where(reviewed, df["naics_assigned"], df["osha_naics"].fillna(""))
    df["naics_reviewed"] = reviewed.astype(int)
    df["boundary_flag"] = boundary_flags(cfg, df).astype(int)
    df["naics_status"] = np.select(
        [df["industry_group"].isin(list(groups)), df["industry_group"].eq("non-target")], ["target", "non_target"],
        "unclassified")
    df["core_adjacent"] = df["industry_group"].map({g: s["role"] for g, s in groups.items()})
    return df


def main() -> int:
    cfg = load_config()
    lex = load_lexicon()
    cases = pd.read_parquet(p(cfg, "interim", "cases_geo.parquet"))
    ref = osha_reference(cfg)
    m = match_osha(cfg, cases, ref) if len(ref) else pd.DataFrame({"case_number": cases["case_number"]})
    for c in ("osha_method", "osha_score", "osha_name", "osha_naics", "osha_naics_all", "osha_group", "osha_conflict", "osha_mfg"):
        if c not in m:
            m[c] = np.nan
    m["osha_conflict"] = m["osha_conflict"].fillna(0).astype(int)
    df = (cases.merge(m, on="case_number", how="left").merge(keyword_screen(cases, lex), on="case_number", how="left")
          .merge(seed_matches(cfg, cases), on="case_number", how="left"))
    df = suggest(cfg, df)
    df = review_sheet(cfg, df)
    df = finalize(cfg, df)
    write_table(df, p(cfg, "interim", "cases_coded.parquet"))
    summ = df.groupby(["case_type", "naics_status", "naics_confidence"]).size().rename("n").reset_index()
    write_table(summ, p(cfg, "outputs", "review", "naics_coding_summary.csv"))
    print(summ.pivot_table(index=["naics_status", "naics_confidence"], columns="case_type", values="n",
                           aggfunc="sum", fill_value=0).to_string())
    print(f"review sheet: data/manual/naics_review.csv ({int((df['priority'] < 9).sum()):,} rows)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
