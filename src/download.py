"""Download every raw input from its public source into data/raw (immutable; skipped if present).

    python -m src.download --source all|nlrb|qcew|cpi|geo|osha [--overwrite]
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse

from .config import load_config, p
from .utils import download


def get_nlrb(cfg, overwrite=False):
    if cfg["nlrb"]["source"] != "labordata":
        print("  nlrb.source is not 'labordata': place exports in", cfg["nlrb"]["export_glob"])
        return
    dest = p(cfg, "raw", cfg["nlrb"]["raw_file"])
    download(cfg["nlrb"]["labordata_url"], dest, cfg, overwrite)
    print(f"  [OK] {dest.relative_to(cfg['_root'])}")


def get_qcew(cfg, overwrite=False):
    q = cfg["qcew"]
    years = range(int(q["first_year"]), int(q["last_year"]) + 1)
    if q["source"] == "zip":
        for y in years:
            dest = p(cfg, "raw", "qcew", f"{y}_qtrly_by_industry.zip")
            download(q["zip_url"].format(year=y), dest, cfg, overwrite)
            print(f"  [OK] {dest.relative_to(cfg['_root'])}")
        return
    for y in years:
        for qtr in (1, 2, 3, 4):
            for code in cfg["industries"]["qcew_codes"]:
                dest = p(cfg, "raw", "qcew", "api", f"{y}_q{qtr}_{code}.csv")
                try:
                    download(q["api_url"].format(year=y, qtr=qtr, code=code), dest, cfg, overwrite)
                except RuntimeError as exc:
                    print(f"  [MISSING] {y}Q{qtr} {code}: {exc}")


def get_cpi(cfg, overwrite=False):
    c = cfg["cpi"]
    key = os.environ.get("BLS_API_KEY")
    url, span = (c["api_v2"], 20) if key else (c["api_v1"], 10)
    series = list(c["series"].values())
    start = int(c["first_year"])
    while start <= int(c["last_year"]):
        end = min(start + span - 1, int(c["last_year"]))
        dest = p(cfg, "raw", "cpi", f"bls_cpi_{start}_{end}.json")
        payload = {"seriesid": series, "startyear": str(start), "endyear": str(end)}
        if key:
            payload["registrationkey"] = key
        download(url, dest, cfg, overwrite, method="POST", json=payload,
                 headers={"Content-type": "application/json"})
        status = json.loads(dest.read_text()).get("status")
        if status != "REQUEST_SUCCEEDED":
            dest.unlink()
            raise RuntimeError(f"BLS API returned {status} for {start}-{end}")
        print(f"  [OK] {dest.relative_to(cfg['_root'])}")
        start = end + 1


def get_geo(cfg, overwrite=False):
    g = cfg["geography"]
    for key in ("county_list_url", "place_county_url", "zcta_county_url"):
        name = Path(urlparse(g[key]).path).name
        dest = p(cfg, "raw", "geo", name)
        download(g[key], dest, cfg, overwrite)
        print(f"  [OK] {dest.relative_to(cfg['_root'])}")


def get_osha(cfg, overwrite=False):
    for year, url in cfg["osha"]["urls"].items():
        name = f"{year}_" + unquote(Path(urlparse(url).path).name).replace(" ", "_")
        dest = p(cfg, "raw", "osha", name)
        try:
            download(url, dest, cfg, overwrite)
            print(f"  [OK] {dest.relative_to(cfg['_root'])}")
        except RuntimeError as exc:
            print(f"  [MISSING] OSHA {year}: {exc}")


SOURCES = {"nlrb": get_nlrb, "qcew": get_qcew, "cpi": get_cpi, "geo": get_geo, "osha": get_osha}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default="all", choices=["all", *SOURCES])
    ap.add_argument("--overwrite", action="store_true")
    args = ap.parse_args()
    cfg = load_config()
    todo = SOURCES if args.source == "all" else {args.source: SOURCES[args.source]}
    failed = []
    for name, fn in todo.items():
        print(f"[{name}]")
        try:
            fn(cfg, args.overwrite)
        except Exception as exc:
            failed.append(name)
            print(f"  [FAIL] {name}: {exc}")
    if failed:
        print("Failed sources:", ", ".join(failed), "- see docs/DATA_SOURCES.md for manual download")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
