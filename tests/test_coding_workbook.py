import os
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

import pandas as pd
from openpyxl import load_workbook

from src.naics_coding import is_reviewed, prior_entries

REPO = Path(__file__).resolve().parents[1]


def run(script: str, root: Path, *args: str) -> None:
    env = {**os.environ, "PROJECT_ROOT": str(root), "PREREG_CONFIG": str(root / "prereg.yaml")}
    res = subprocess.run([sys.executable, script, *args], cwd=REPO, env=env, capture_output=True, text=True)
    assert res.returncode == 0, res.stdout[-3000:] + res.stderr[-2000:]


def test_workbook_qa_and_merge(fixture_root, tmp_path, cfg_at):
    ext = tmp_path / "extract"
    run("scripts/extract_rc_rm.py", fixture_root, "--out", str(ext))
    shutil.copy(fixture_root / "prereg.yaml", tmp_path / "prereg.yaml")
    book = tmp_path / "data" / "manual" / "naics_review_RC_RM.xlsx"
    book.parent.mkdir(parents=True)
    run("scripts/build_coding_workbook.py", fixture_root, "--extract", str(ext), "--out", str(book))

    wb = load_workbook(book)
    assert wb.sheetnames == ["안내", "coding", "진행현황", "lists", "QA"]
    qa = pd.read_excel(book, sheet_name="QA", dtype=str).dropna(subset=["id"])
    qa = qa[qa["id"].str.match(r"S[1-4]-\d\d$")]
    assert len(qa) >= 30 and "FAIL" not in set(qa["result"])
    ws = wb["coding"]
    col = {c.value: c.column for c in ws[1]}
    n = len(pd.read_csv(ext / "cases.csv", dtype=str))
    assert ws.max_row == n + 1 and len(ws.data_validations.dataValidation) == 5
    tail = ["suggested_group", "suggested_confidence", "suggested_source", "osha_match", "seed_match", "assist_group",
            "assist_naics", "assist_alt", "assist_tier", "assist_reason", "assist_sources", "assist_flags",
            "assist_decision", "petition_items"]
    assert list(col)[-len(tail):] == tail
    assert col["industry_group"] == 17 and col["assist_group"] == 30 and {"S2-08", "S2-09", "S2-10", "S4-06"} <= set(qa["id"])

    first, second = ws.cell(row=2, column=1).value, ws.cell(row=3, column=1).value
    rows = {2: {"industry_group": "3363", "naics_assigned": "336390", "naics_level": 6, "naics_confidence": "High"},
            3: {"industry_group": "non-target", "naics_confidence": "Medium"}}
    for r, vals in rows.items():
        vals.update(naics_source="test", naics_reviewer="T", naics_review_date=date(2026, 11, 18))
        for k, v in vals.items():
            ws.cell(row=r, column=col[k], value=v)
    wb.save(book)

    got = prior_entries(cfg_at(tmp_path)).set_index("case_number")
    keep = ["industry_group", "naics_assigned", "naics_level", "naics_confidence", "naics_review_date"]
    assert got.loc[first, keep].tolist() == ["3363", "336390", "6", "High", "2026-11-18"]
    assert got.loc[second, keep].tolist() == ["non-target", "", "", "Medium", "2026-11-18"]
    assert (got.drop(index=[first, second])["naics_confidence"] == "").all()

    # a code without initials is a draft: carried over, flagged, never counted as reviewed
    ws.cell(row=4, column=col["industry_group"], value="3363")
    ws.cell(row=4, column=col["naics_confidence"], value="Medium")
    wb.save(book)
    run("scripts/build_coding_workbook.py", tmp_path, "--extract", str(ext), "--out", str(book))
    qa = pd.read_excel(book, sheet_name="QA", dtype=str).set_index("id")
    assert qa.loc["S2-11", "result"] == "FLAG" and "1 drafts without initials" in qa.loc["S2-11", "observed"]
    assert qa.loc["S2-05", "result"] == "PASS" and "naics_review_RC_RM.xlsx" in qa.loc["S2-05", "observed"]
    back = pd.read_excel(book, sheet_name="coding", dtype=str).fillna("")
    assert int(is_reviewed(back).sum()) == 2 and int((back["naics_confidence"] != "").sum()) == 3


def test_reviewed_needs_initials():
    d = pd.DataFrame({"naics_confidence": ["High", "Medium", "", "Low", "Bogus"],
                      "naics_reviewer": ["YK", "", "YK", " ", "YK"]})
    assert is_reviewed(d).tolist() == [True, False, False, False, False]

