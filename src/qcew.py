"""Parse QCEW files into the county/state x industry-group x quarter economic master.

    python -m src.qcew
"""
from __future__ import annotations

import glob
import io
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

from .config import load_config, p
from .utils import qindex, write_table

NUM = ["qtrly_estabs", "month1_emplvl", "month2_emplvl", "month3_emplvl", "total_qtrly_wages", "avg_wkly_wage"]
KEYS = ["area_fips", "own_code", "industry_code", "agglvl_code", "year", "qtr", "disclosure_code"]


def _filter(df: pd.DataFrame, cfg) -> pd.DataFrame:
    df.columns = [c.strip().lower() for c in df.columns]
    if "qtrly_estabs_count" in df and "qtrly_estabs" not in df:
        df = df.rename(columns={"qtrly_estabs_count": "qtrly_estabs"})
    q = cfg["qcew"]
    fips = tuple(cfg["scope"]["state_fips"].values())
    lv = set(q["agglvl_county"].values()) | set(q["agglvl_state"].values())
    for c in KEYS:
        df[c] = df[c].astype(str).str.strip().str.strip('"')
    df["area_fips"] = df["area_fips"].str.zfill(5)
    keep = (df["own_code"] == str(q["own_code"])) & df["area_fips"].str.startswith(fips) & df["agglvl_code"].isin(lv)
    keep &= df["industry_code"].isin(cfg["industries"]["qcew_codes"])
    cols = [*KEYS, *NUM, *(["industry_title"] if "industry_title" in df else [])]
    return df.loc[keep, cols]


def read_zip_year(path: Path, cfg) -> pd.DataFrame:
    codes = set(cfg["industries"]["qcew_codes"])
    frames = []
    with zipfile.ZipFile(path) as zf:
        for m in zf.namelist():
            if not m.lower().endswith(".csv"):
                continue
            tokens = Path(m).name.split(" ")
            if len(tokens) > 1 and tokens[1] in codes:
                frames.append(_filter(pd.read_csv(io.BytesIO(zf.read(m)), dtype=str, low_memory=False), cfg))
    if not frames:
        raise ValueError(f"{path.name}: no members matched industry codes {sorted(codes)}")
    return pd.concat(frames, ignore_index=True)


def read_raw(cfg) -> pd.DataFrame:
    q = cfg["qcew"]
    frames = []
    if q["source"] == "zip":
        for y in range(int(q["first_year"]), int(q["last_year"]) + 1):
            path = p(cfg, "raw", "qcew", f"{y}_qtrly_by_industry.zip")
            if not path.exists():
                raise FileNotFoundError(f"missing {path} (run python -m src.download --source qcew)")
            frames.append(read_zip_year(path, cfg))
    else:
        for f in sorted(glob.glob(str(p(cfg, "raw", "qcew", "api", "*.csv")))):
            frames.append(_filter(pd.read_csv(f, dtype=str), cfg))
    raw = pd.concat(frames, ignore_index=True).drop_duplicates(KEYS)
    for c in NUM:
        raw[c] = pd.to_numeric(raw[c], errors="coerce")
    raw["year"] = raw["year"].astype(int)
    raw["qtr"] = raw["qtr"].astype(int)
    raw["disclosed"] = raw["disclosure_code"].ne("N")
    sup = ~raw["disclosed"]
    raw.loc[sup, ["month1_emplvl", "month2_emplvl", "month3_emplvl", "total_qtrly_wages", "avg_wkly_wage"]] = np.nan
    return raw


def build_groups(cfg, raw: pd.DataFrame) -> pd.DataFrame:
    q = cfg["qcew"]
    out = []
    for level, lvmap in (("county", q["agglvl_county"]), ("state", q["agglvl_state"])):
        lv = raw[raw["agglvl_code"].isin(set(lvmap.values()))]
        if level == "county":
            lv = lv[~lv["area_fips"].str.endswith("000")]
        else:
            lv = lv[lv["area_fips"].str.endswith("000")]
        by_code = {c: d.set_index(["area_fips", "year", "qtr"]) for c, d in lv.groupby("industry_code")}
        for g, spec in cfg["industries"]["groups"].items():
            qs = spec["qcew"]
            if "code" in qs:
                d = by_code.get(qs["code"])
                if d is None:
                    continue
                d = d[d["agglvl_code"] == str(lvmap[int(qs["level"])])]
                frame = d[["qtrly_estabs", "month1_emplvl", "month2_emplvl", "month3_emplvl", "total_qtrly_wages",
                           "disclosed", *(["industry_title"] if "industry_title" in d else [])]].copy()
            else:
                a, b = (by_code.get(c) for c in qs["minus"])
                if a is None:
                    continue
                cols = ["qtrly_estabs", "month1_emplvl", "month2_emplvl", "month3_emplvl", "total_qtrly_wages"]
                b = b.reindex(a.index) if b is not None else pd.DataFrame(index=a.index, columns=cols + ["disclosed"])
                b_missing = b["qtrly_estabs"].isna()
                bv = b[cols].astype(float).where(~b_missing, 0.0)
                frame = (a[cols] - bv).clip(lower=0)
                frame["disclosed"] = a["disclosed"] & (b["disclosed"].fillna(True).astype(bool) | b_missing)
                frame.loc[~frame["disclosed"], cols[1:]] = np.nan
            frame = frame.reset_index().assign(group=g, level=level)
            out.append(frame)
    m = pd.concat(out, ignore_index=True)
    m = m.rename(columns={"qtrly_estabs": "estab", "total_qtrly_wages": "wages"})
    m["emp"] = m[["month1_emplvl", "month2_emplvl", "month3_emplvl"]].mean(axis=1, skipna=False)
    m["aww"] = m["wages"] / (m["emp"] * 13)
    m["qi"] = qindex(m["year"], m["qtr"])
    inv = {v: k for k, v in cfg["scope"]["state_fips"].items()}
    m["state"] = m["area_fips"].str[:2].map(inv)
    m["unknown_county"] = m["area_fips"].str.endswith("999").astype(int)
    m = m[m["estab"].fillna(0) > 0]
    return m.drop(columns=["month1_emplvl", "month2_emplvl", "month3_emplvl"])


def main() -> int:
    cfg = load_config()
    raw = read_raw(cfg)
    if "industry_title" in raw:
        titles = raw.groupby(["industry_code", "year"])["industry_title"].agg(lambda s: " | ".join(sorted(set(s.dropna()))))
        write_table(titles.reset_index(), p(cfg, "outputs", "review", "qcew_titles_by_year.csv"))
    chk = raw.dropna(subset=["avg_wkly_wage", "total_qtrly_wages"])
    emp = chk[["month1_emplvl", "month2_emplvl", "month3_emplvl"]].mean(axis=1)
    diff = (chk["total_qtrly_wages"] / (emp * 13) - chk["avg_wkly_wage"]).abs()
    print(f"AWW recomputation check: median |diff| = {diff.median():.2f} dollars over {len(chk):,} disclosed rows")
    m = build_groups(cfg, raw)
    write_table(m, p(cfg, "interim", "qcew_master.parquet"))
    cty = m[m["level"] == "county"]
    print(f"QCEW master: {len(m):,} rows; county cells {len(cty):,}; employment disclosed {cty['disclosed'].mean():.1%}")
    print(cty.groupby("group")["disclosed"].mean().round(3).to_string())
    return 0


if __name__ == "__main__":
    sys.exit(main())
