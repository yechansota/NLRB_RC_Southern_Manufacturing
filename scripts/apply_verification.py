"""Apply a verification sheet to the coding workbook, row by row, only where the reviewer confirmed the evidence.

    python scripts/apply_verification.py --file ~/Downloads/verification_86.xlsx            # write
    python scripts/apply_verification.py --file ~/Downloads/verification_86.xlsx --dry-run  # show only
    python scripts/apply_verification.py --file ~/Downloads/verification_86.xlsx --accept-suggestions YK
        # the reviewer accepts the suggested industry groups: rows not marked Y whose suggested group differs from the
        # current group are written with the suggested code and a note that no row-by-row source check was recorded;
        # rows whose group stays the same are left as they are (add --all-fields to take suggested NAICS and tiers too)

The sheet "검토" holds, per case, the current code, a suggested code with reasons and sources, and input columns.
A row is written to data/manual/naics_review_RC_RM.xlsx (columns Q-X) only when:
  - 확인(Y) is Y (the reviewer opened the sources for this row),
  - 최종_group and 최종_tier are filled, and
  - 이니셜 is filled.
Blank 최종_NAICS / 최종_근거 / 최종_메모 take the suggested values when 최종_group equals the suggested group, else the
current values. A row whose current notes carry "decision:" keeps that prefix (boundary flag). The workbook is backed
up to data/manual/backups/ first. Close Excel before running, then rebuild the workbook:
    python scripts/build_coding_workbook.py
"""
from __future__ import annotations

import argparse
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.config import load_config, p  # noqa: E402

GROUPS = {"3361", "3362", "3363", "3364", "333", "3359", "335R", "non-target"}
TIERS = {"High", "Medium", "Low", "Unclassified"}
SHEET = "검토"


def clean(v) -> str:
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return ""
    s = str(v).strip()
    return s[:-2] if re.fullmatch(r"\d+\.0", s) else s


def decide(r: dict) -> tuple[dict | None, str]:
    """Final coder values for one sheet row, or None with the reason it is skipped."""
    if clean(r.get("확인(Y)")).upper() != "Y":
        return None, "not confirmed"
    g, tier, ini = clean(r.get("최종_group")), clean(r.get("최종_tier")), clean(r.get("이니셜"))
    if not (g and tier and ini):
        return None, "missing group, tier or initials"
    if g not in GROUPS or tier not in TIERS:
        return None, f"invalid group or tier ({g}, {tier})"
    base = "제안" if g == clean(r.get("제안_group")) else ("현재" if g == clean(r.get("현재_group")) else None)
    pick = lambda col: clean(r.get(f"최종_{col}")) or (clean(r.get(f"{base}_{col}")) if base else "")
    naics = pick("NAICS")
    if naics and not re.fullmatch(r"\d{2,6}", naics):
        return None, f"invalid NAICS ({naics})"
    notes = pick("메모")
    if "decision:" in clean(r.get("현재_메모")) and "decision:" not in notes:
        notes = "decision: " + notes
    date = clean(r.get("날짜"))[:10] or datetime.now().strftime("%Y-%m-%d")
    return {"industry_group": g, "naics_assigned": naics, "naics_level": clean(r.get("최종_level")) or (str(len(naics)) if naics else ""),
            "naics_confidence": tier, "naics_source": pick("근거"), "naics_reviewer": ini,
            "naics_review_date": datetime.strptime(date, "%Y-%m-%d"), "naics_notes": notes}, "applied"


BULK = "[suggestion accepted in bulk {date}; no row-by-row source check recorded]"


def accept(r: dict, initials: str, date: str) -> tuple[dict | None, str]:
    """Suggested values for a row the reviewer accepted without a recorded row-by-row check."""
    g, tier = clean(r.get("제안_group")), clean(r.get("제안_tier"))
    if g not in GROUPS or tier not in TIERS:
        return None, f"invalid suggestion ({g}, {tier})"
    notes = clean(r.get("제안_메모"))
    if "decision:" in clean(r.get("현재_메모")) and "decision:" not in notes:
        notes = "decision: " + notes
    naics = clean(r.get("제안_NAICS"))
    return {"industry_group": g, "naics_assigned": naics, "naics_level": clean(r.get("제안_level")) or (str(len(naics)) if naics else ""),
            "naics_confidence": tier, "naics_source": clean(r.get("제안_근거")), "naics_reviewer": initials,
            "naics_review_date": datetime.strptime(date, "%Y-%m-%d"),
            "naics_notes": (notes + " " + BULK.format(date=date)).strip()}, "accepted in bulk"


def apply(sheet: Path, book: Path, dry_run: bool = False, accept_initials: str = "", all_fields: bool = False) -> pd.DataFrame:
    rows = pd.read_excel(sheet, sheet_name=SHEET, dtype=str).to_dict("records")
    today = datetime.now().strftime("%Y-%m-%d")
    plan = {}
    log = []
    for r in rows:
        cn = clean(r.get("case_number"))
        vals, why = decide(r)
        if vals is None and why == "not confirmed" and accept_initials:
            same = clean(r.get("제안_group")) == clean(r.get("현재_group"))
            unchanged = same and clean(r.get("제안_NAICS")) == clean(r.get("현재_NAICS")) and \
                clean(r.get("제안_tier")) == clean(r.get("현재_tier"))
            if unchanged or (same and not all_fields):
                vals, why = None, "group unchanged: kept"
            else:
                vals, why = accept(r, accept_initials, today)
        log.append({"case_number": cn, "result": why})
        if vals:
            plan[cn] = vals
    wb = load_workbook(book)
    ws = wb["coding"]
    hdr = {ws.cell(1, c).value: c for c in range(1, ws.max_column + 1)}
    found = set()
    for i in range(2, ws.max_row + 1):
        cn = clean(ws.cell(i, hdr["case_number"]).value)
        if cn not in plan:
            continue
        found.add(cn)
        for col, v in plan[cn].items():
            cell = ws.cell(i, hdr[col])
            cell.value = v if v != "" else None
            if col == "naics_review_date":
                cell.number_format = "yyyy-mm-dd"
    for e in log:
        if e["result"] in ("applied", "accepted in bulk") and e["case_number"] not in found:
            e["result"] = "case not in workbook"
    if not dry_run and found:
        bak = book.parent / "backups"
        bak.mkdir(exist_ok=True)
        shutil.copy2(book, bak / f"{book.stem}_before_verification_{datetime.now():%Y%m%d_%H%M%S}.xlsx")
        wb.save(book)
    return pd.DataFrame(log)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--file", required=True, help="verification workbook (sheet 검토)")
    ap.add_argument("--book", default=None, help="coding workbook (default data/manual/naics_review_RC_RM.xlsx)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--accept-suggestions", metavar="INITIALS", default="",
                    help="accept the suggested groups for rows not marked Y, noting that no row-by-row check was recorded")
    ap.add_argument("--all-fields", action="store_true", help="with --accept-suggestions: also take suggested NAICS and tiers "
                    "where the group stays the same")
    a = ap.parse_args()
    cfg = load_config()
    book = Path(a.book) if a.book else p(cfg, "manual", "naics_review_RC_RM.xlsx", mkdir=False)
    log = apply(Path(a.file).expanduser(), book, a.dry_run, a.accept_suggestions.strip(), a.all_fields)
    print(log["result"].value_counts().to_string())
    skipped = log[~log["result"].isin(["applied", "accepted in bulk", "group unchanged: kept"])]
    if len(skipped):
        print("\nnot applied:\n" + skipped.to_string(index=False))
    n = int(log["result"].isin(["applied", "accepted in bulk"]).sum())
    print(f"\n{'[dry run] would write' if a.dry_run else 'written'}: {n} rows -> {book}")
    if n and not a.dry_run:
        print("next: python scripts/build_coding_workbook.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
