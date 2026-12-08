"""Quarterly CPI-U (NSA) for the nation, the South and the two divisions covering the study states, with year-over-year inflation.

    python -m src.cpi
"""
from __future__ import annotations

import glob
import json
import sys

import numpy as np
import pandas as pd

from .config import load_config, p
from .utils import qindex, write_table


def monthly(cfg) -> pd.DataFrame:
    name_of = {v: k for k, v in cfg["cpi"]["series"].items()}
    rows = []
    for f in sorted(glob.glob(str(p(cfg, "raw", "cpi", "bls_cpi_*.json")))):
        res = json.loads(open(f, encoding="utf-8").read())
        for s in res["Results"]["series"]:
            for d in s["data"]:
                if not d["period"].startswith("M") or d["period"] == "M13":
                    continue
                rows.append({"series": name_of.get(s["seriesID"], s["seriesID"]), "year": int(d["year"]),
                             "month": int(d["period"][1:]), "value": pd.to_numeric(d["value"], errors="coerce")})
    if not rows:
        raise FileNotFoundError("no CPI files in data/raw/cpi (run python -m src.download --source cpi)")
    return pd.DataFrame(rows).drop_duplicates(["series", "year", "month"])


def quarterly(cfg, m: pd.DataFrame) -> pd.DataFrame:
    m = m.assign(qtr=(m["month"] - 1) // 3 + 1)
    q = m.groupby(["series", "year", "qtr"]).agg(cpi=("value", "mean"), n_months=("value", "count")).reset_index()
    q["qi"] = qindex(q["year"], q["qtr"])
    q = q.sort_values(["series", "qi"])
    prev = q[["series", "qi", "cpi"]].assign(qi=lambda d: d["qi"] + 4).rename(columns={"cpi": "cpi_l4"})
    q = q.merge(prev, on=["series", "qi"], how="left")
    q["infl_yoy"] = q["cpi"] / q["cpi_l4"] - 1
    q["infl_yoy_log"] = np.log(q["cpi"] / q["cpi_l4"])
    base = q[q["year"] == int(cfg["cpi"]["base_year"])].groupby("series")["cpi"].mean().rename("cpi_base")
    q = q.join(base, on="series")
    q["deflator"] = q["cpi_base"] / q["cpi"]
    return q


def main() -> int:
    cfg = load_config()
    q = quarterly(cfg, monthly(cfg))
    write_table(q, p(cfg, "interim", "cpi_quarterly.parquet"))
    partial = q[q["n_months"] < 3]
    if len(partial):
        print("Quarters averaged over fewer than 3 months (e.g., Oct 2025 not published):")
        print(partial[["series", "year", "qtr", "n_months"]].to_string(index=False))
    print(q.pivot_table(index="year", columns="series", values="infl_yoy", aggfunc="mean").round(4).tail(8).to_string())
    return 0


if __name__ == "__main__":
    sys.exit(main())
