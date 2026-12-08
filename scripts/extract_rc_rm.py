"""Extract in-scope RC/RM cases and every raw labordata row that belongs to them.

    python scripts/extract_rc_rm.py                       # -> data/extracts/rc_rm/
    python scripts/extract_rc_rm.py --case-types RC,RM,RD --include-phone
"""
from __future__ import annotations

import argparse
import csv
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.config import load_config, p  # noqa: E402
from src.nlrb_cases import build, open_db  # noqa: E402
from src.utils import sha256, write_table  # noqa: E402

ELECTION_KEYED = ("election_result", "tally")


def case_numbers(con: sqlite3.Connection, cfg, types: list[str]) -> pd.DataFrame:
    states = cfg["scope"]["states"]
    q = (f"select case_number, case_type, state, date_filed from filing where state in ({','.join('?' * len(states))}) "
         f"and case_type in ({','.join('?' * len(types))}) and date_filed between ? and ? order by date_filed, case_number")
    return pd.read_sql_query(q, con, params=[*states, *types, cfg["nlrb"]["date_start"], cfg["nlrb"]["date_end"]])


def raw_tables(con: sqlite3.Connection, keys: pd.DataFrame, include_phone: bool) -> dict[str, pd.DataFrame]:
    con.execute("create temp table _keys (case_number text primary key)")
    con.executemany("insert into _keys values (?)", [(c,) for c in keys["case_number"]])
    names = [r[0] for r in con.execute("select name from sqlite_master where type='table' and name not like 'sqlite_%'")]
    out = {}
    for t in sorted(names):
        cols = [r[1] for r in con.execute(f"pragma table_info('{t}')")]
        if "case_number" in cols:
            out[t] = pd.read_sql_query(f"select t.* from '{t}' t join _keys k using (case_number)", con)
    if "election" in out:
        ids = out["election"]["election_id"].dropna().unique().tolist()
        con.execute("create temp table _elections (election_id integer primary key)")
        con.executemany("insert or ignore into _elections values (?)", [(int(i),) for i in ids])
        for t in ELECTION_KEYED:
            if t in names:
                out[t] = pd.read_sql_query(f"select t.* from '{t}' t join _elections e using (election_id)", con)
    if not include_phone and "participant" in out:
        out["participant"] = out["participant"].drop(columns=["phone_number"], errors="ignore")
    return out


def snapshot(con: sqlite3.Connection) -> dict[str, str]:
    row = con.execute("select max(date_filed), max(last_checked_at) from filing").fetchone()
    return {"latest_date_filed": str(row[0]), "latest_last_checked_at": str(row[1])}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--case-types", default="RC,RM")
    ap.add_argument("--out", default=None)
    ap.add_argument("--include-phone", action="store_true")
    args = ap.parse_args()
    cfg = load_config()
    types = [t.strip().upper() for t in args.case_types.split(",") if t.strip()]
    out = Path(args.out) if args.out else cfg["_root"] / "data" / "extracts" / "_".join(t.lower() for t in types)
    (out / "raw").mkdir(parents=True, exist_ok=True)
    con = open_db(cfg)
    keys = case_numbers(con, cfg, types)
    tables = raw_tables(con, keys, args.include_phone)
    snap = snapshot(con)
    con.close()
    master_path = p(cfg, "interim", "cases.parquet")
    master = pd.read_parquet(master_path) if master_path.exists() else build(cfg)
    master = master[master["case_type"].isin(types)].sort_values(["date_filed", "case_number"])
    files = {"cases.csv": master}
    files.update({f"raw/{t}.csv": d for t, d in tables.items()})
    rows = []
    for name, d in files.items():
        path = out / name
        write_table(d, path)
        rows.append({"file": name, "rows": len(d), "columns": d.shape[1], "sha256": sha256(path)})
    manifest = pd.DataFrame(rows)
    manifest.to_csv(out / "MANIFEST.csv", index=False, quoting=csv.QUOTE_MINIMAL)
    raw = p(cfg, "raw", cfg["nlrb"]["raw_file"])
    by_type = master.groupby("case_type").size().to_dict()
    by_state = master.pivot_table(index="unit_state", columns="case_type", values="case_number", aggfunc="count",
                                  fill_value=0)
    lines = [
        f"# NLRB {'/'.join(types)} extract", "",
        f"Created (UTC): {datetime.now(timezone.utc).isoformat(timespec='seconds')}  ",
        f"Source: `{raw.relative_to(cfg['_root']) if raw.is_relative_to(cfg['_root']) else raw}` "
        f"(SHA-256 `{sha256(raw) if raw.exists() else 'n/a'}`)  ",
        f"Snapshot: latest filing {snap['latest_date_filed']}, latest page check {snap['latest_last_checked_at']}  ",
        f"Filter: states {', '.join(cfg['scope']['states'])}; case types {', '.join(types)}; "
        f"filed {cfg['nlrb']['date_start']} to {cfg['nlrb']['date_end']}", "",
        "## Cases", "", "| case type | cases |", "|---|---|", *[f"| {k} | {v:,} |" for k, v in by_type.items()], "",
        "| state | " + " | ".join(by_state.columns) + " |", "|---|" + "---|" * len(by_state.columns),
        *[f"| {s} | " + " | ".join(f"{v:,}" for v in r) + " |" for s, r in by_state.iterrows()], "",
        "## Files", "", "| file | rows | columns |", "|---|---|---|",
        *[f"| `{r['file']}` | {r['rows']:,} | {r['columns']} |" for r in rows], "",
        "## Notes", "",
        "- `raw/*.csv` are the labordata tables restricted to these cases, values as stored (no cleaning). "
        "`election_result` and `tally` are joined through `election.election_id`.",
        "- Structured participant address fields often hold placeholder text such as 'Charged Party Address City'; "
        "the real address is in the free-text `address` column. `cases.csv` carries the parsed result.",
        "- `participant.phone_number` is omitted unless `--include-phone` is given.",
        "- The extract contains names and addresses of individual petitioners as published on nlrb.gov. "
        "Keep it out of public repositories (`data/extracts/` is git-ignored).",
        "- `cases.csv` = one row per case from `src/nlrb_cases.py` (before county and NAICS coding).",
    ]
    (out / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
