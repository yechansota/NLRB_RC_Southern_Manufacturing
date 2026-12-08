"""Assign each case's facility to a county with a recorded method and confidence tier.

    python -m src.geocode [--no-geocoder]
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

import pandas as pd

from .config import load_config, p
from .utils import norm_city, write_table, zip5

LEAD_NAME = re.compile(r"^[A-Za-z][^0-9]{3,}?\b(?:inc|llc|corp|corporation|company|co|ltd)\b\.?,?\s+(\d.*)$", re.I)


def geo_file(cfg, key: str) -> Path:
    return p(cfg, "raw", "geo", Path(urlparse(cfg["geography"][key]).path).name)


def read_pipe(path: Path) -> pd.DataFrame:
    head = path.open(encoding="utf-8-sig", errors="replace").readline()
    sep = "|" if "|" in head else ","
    return pd.read_csv(path, sep=sep, dtype=str, encoding="utf-8-sig", encoding_errors="replace")


def counties(cfg) -> pd.DataFrame:
    df = read_pipe(geo_file(cfg, "county_list_url"))
    df["county_fips"] = df["STATEFP"].str.zfill(2) + df["COUNTYFP"].str.zfill(3)
    return df[df["STATE"].isin(cfg["scope"]["states"])][["STATE", "county_fips", "COUNTYNAME"]]


def zcta_lookup(cfg) -> pd.DataFrame:
    z = read_pipe(geo_file(cfg, "zcta_county_url"))
    z = z.dropna(subset=["GEOID_ZCTA5_20", "GEOID_COUNTY_20"])
    z["land"] = pd.to_numeric(z["AREALAND_PART"], errors="coerce").fillna(0)
    total = z.groupby("GEOID_ZCTA5_20")["land"].transform("sum")
    z["share"] = (z["land"] / total.where(total > 0)).astype(float)
    z = z.sort_values(["GEOID_ZCTA5_20", "share"], ascending=[True, False])
    top = z.drop_duplicates("GEOID_ZCTA5_20")
    return top.rename(columns={"GEOID_ZCTA5_20": "zip", "GEOID_COUNTY_20": "zip_county", "share": "zip_share"})[
        ["zip", "zip_county", "zip_share"]].set_index("zip")


def place_lookup(cfg) -> dict[tuple[str, str], set[str]]:
    pl = read_pipe(geo_file(cfg, "place_county_url"))
    pl = pl[pl["STATE"].isin(cfg["scope"]["states"])]
    pl["county_fips"] = pl["STATEFP"].str.zfill(2) + pl["COUNTYFP"].str.zfill(3)
    pl["key"] = pl["PLACENAME"].str.replace(r"\s*\(.*\)$", "", regex=True).map(norm_city)
    out: dict[tuple[str, str], set[str]] = {}
    for st, key, cf in pl[["STATE", "key", "county_fips"]].itertuples(index=False):
        out.setdefault((st, key), set()).add(cf)
    return out


def clean_street(s) -> str | None:
    if not isinstance(s, str) or not s.strip():
        return None
    m = LEAD_NAME.match(s.strip())
    return m.group(1) if m else s.strip()


def census_batch(cfg, rows: pd.DataFrame) -> pd.DataFrame:
    import requests

    g = cfg["geography"]
    cache_path = p(cfg, "interim", "geocoder_cache.csv")
    cache = pd.read_csv(cache_path, dtype=str) if cache_path.exists() else pd.DataFrame(
        columns=["addr_key", "match", "match_type", "state_fips", "county_fips3", "matched_address"])
    todo = rows[~rows["addr_key"].isin(cache["addr_key"])].drop_duplicates("addr_key")
    out = []
    for i in range(0, len(todo), int(g["geocoder_batch"])):
        chunk = todo.iloc[i:i + int(g["geocoder_batch"])]
        buf = io.StringIO()
        w = csv.writer(buf)
        for j, r in enumerate(chunk.itertuples(index=False)):
            w.writerow([j, r.street, r.city or "", r.state or "", r.zip or ""])
        resp = requests.post(g["geocoder_url"], data={"benchmark": g["geocoder_benchmark"], "vintage": g["geocoder_vintage"]},
                             files={"addressFile": ("addresses.csv", buf.getvalue(), "text/csv")},
                             timeout=cfg["network"]["timeout"])
        resp.raise_for_status()
        keys = chunk["addr_key"].tolist()
        for rec in csv.reader(io.StringIO(resp.text)):
            if not rec or not rec[0].isdigit():
                continue
            rec += [""] * (12 - len(rec))
            out.append({"addr_key": keys[int(rec[0])], "match": rec[2], "match_type": rec[3],
                        "matched_address": rec[4], "state_fips": rec[8], "county_fips3": rec[9]})
        print(f"  geocoded {min(i + len(chunk), len(todo)):,}/{len(todo):,}")
    if out:
        cache = pd.concat([cache, pd.DataFrame(out)], ignore_index=True).drop_duplicates("addr_key", keep="last")
        write_table(cache, cache_path)
    return cache


def assign(cfg, cases: pd.DataFrame, use_geocoder: bool) -> pd.DataFrame:
    g = cfg["geography"]
    valid = counties(cfg)
    valid_set = set(valid["county_fips"])
    zl = zcta_lookup(cfg)
    pl = place_lookup(cfg)
    df = cases.copy()
    df["facility_street"] = df["facility_street"].map(clean_street)
    df["unit_key"] = df["unit_city"].map(norm_city)
    df["fac_key"] = df["facility_city"].map(norm_city)
    df["place_counties"] = [sorted(pl.get((s, k), set())) for s, k in zip(df["unit_state"], df["unit_key"])]
    df = df.join(zl, on="facility_zip")
    df["zip_county"] = df["zip_county"].where(df["zip_county"].isin(valid_set))
    same_city = (df["fac_key"] == df["unit_key"]) & (df["facility_state"] == df["unit_state"])
    zip_in_place = [zc in pc for zc, pc in zip(df["zip_county"], df["place_counties"])]
    df["address_consistent"] = same_city | pd.Series(zip_in_place, index=df.index)

    df["geo_county"], df["geo_match_type"] = None, None
    if use_geocoder:
        cand = df[df["facility_street"].notna() & df["address_consistent"]].copy()
        cand = cand.assign(street=cand["facility_street"], city=cand["facility_city"], state=cand["facility_state"],
                           zip=cand["facility_zip"])
        cand["addr_key"] = (cand["street"].str.lower() + "|" + cand["city"].fillna("").str.lower() + "|"
                            + cand["state"].fillna("") + "|" + cand["zip"].fillna(""))
        try:
            cache = census_batch(cfg, cand)
            hit = cand[["addr_key"]].join(cache.set_index("addr_key"), on="addr_key")
            ok = hit["match"].eq("Match") & hit["state_fips"].notna()
            fips = hit["state_fips"].fillna("").str.zfill(2) + hit["county_fips3"].fillna("").str.zfill(3)
            df.loc[hit.index[ok], "geo_county"] = fips[ok]
            df.loc[hit.index[ok], "geo_match_type"] = hit.loc[ok, "match_type"]
        except Exception as exc:
            print(f"  [WARN] Census geocoder unavailable ({exc}); falling back to ZIP and place methods")
    df["geo_county"] = df["geo_county"].where(df["geo_county"].isin(valid_set))

    def rule(r) -> tuple[str | None, str, str]:
        pc, zc = r.place_counties, r.zip_county if isinstance(r.zip_county, str) else None
        share = r.zip_share if pd.notna(r.zip_share) else 0.0
        if isinstance(r.geo_county, str):
            return r.geo_county, "geocoder_" + str(r.geo_match_type).lower(), "High" if r.geo_match_type == "Exact" else "Medium"
        if r.address_consistent and zc and share >= g["zcta_share_medium"]:
            return zc, "zcta_dominant", "Medium"
        if len(pc) == 1:
            return pc[0], "place_single_county", "Medium"
        if len(pc) > 1 and zc in pc:
            return zc, "place_zip_agree", "Medium"
        if r.address_consistent and zc and share >= g["zcta_share_low"]:
            return zc, "zcta_majority", "Low"
        return None, "none", "Unclassified"

    res = [rule(r) for r in df.itertuples(index=False)]
    df["county_fips"] = [x[0] for x in res]
    df["county_match_method"] = [x[1] for x in res]
    df["county_confidence"] = [x[2] for x in res]
    df["county_source"] = df["county_match_method"].str.split("_").str[0]

    ov_path = p(cfg, "manual", "county_overrides.csv")
    if ov_path.exists():
        ov = pd.read_csv(ov_path, dtype=str).dropna(subset=["case_number", "county_fips"])
        ov = ov.set_index("case_number")
        hit = df["case_number"].isin(ov.index)
        df.loc[hit, "county_fips"] = df.loc[hit, "case_number"].map(ov["county_fips"])
        df.loc[hit, "county_confidence"] = df.loc[hit, "case_number"].map(ov["county_confidence"]).fillna("High")
        df.loc[hit, "county_match_method"] = "manual_override"
        df.loc[hit, "county_source"] = "manual"
    df["county_manual_review"] = df["county_confidence"].isin(["Low", "Unclassified"]).astype(int)

    def sites(js, state):
        if not isinstance(js, str):
            return 0
        zs = {zip5(a.get("p_zip")) for a in json.loads(js) if a.get("p_state") == state}
        cs = {zl["zip_county"].get(z) for z in zs if z in zl.index}
        return len({c for c in cs if isinstance(c, str)})
    df["n_site_counties"] = [sites(js, st) for js, st in zip(df["employer_addresses_json"], df["unit_state"])]
    df["multi_site"] = (df["n_site_counties"] > 1).astype(int)
    df["state_fips"] = df["unit_state"].map(cfg["scope"]["state_fips"])
    bad = df["county_fips"].notna() & (df["county_fips"].str[:2] != df["state_fips"])
    df.loc[bad, ["county_fips", "county_match_method", "county_confidence"]] = [None, "state_conflict", "Unclassified"]
    df["place_counties"] = df["place_counties"].map(lambda x: ";".join(x))
    return df


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-geocoder", action="store_true")
    args = ap.parse_args()
    cfg = load_config()
    cases = pd.read_parquet(p(cfg, "interim", "cases.parquet"))
    use = cfg["geography"]["use_geocoder"] and not args.no_geocoder
    df = assign(cfg, cases, use)
    write_table(df, p(cfg, "interim", "cases_geo.parquet"))
    summ = df.groupby(["case_type", "county_confidence", "county_match_method"]).size().rename("n").reset_index()
    write_table(summ, p(cfg, "outputs", "review", "county_coding_summary.csv"))
    print(summ.pivot_table(index=["county_confidence", "county_match_method"], columns="case_type", values="n",
                           aggfunc="sum", fill_value=0).to_string())
    return 0


if __name__ == "__main__":
    sys.exit(main())
