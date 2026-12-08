import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pandas as pd
from openpyxl import Workbook, load_workbook

from tests.fixtures import draft_config, make, simulate_review

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))


def rows(**kw):
    base = [{"check": "total_rc_events_in_panel", "value": "35", "threshold": "50", "rule": ">=", "pass": "False",
             "action": "block", "remedy": "coding"},
            {"check": "event_weighted_x_missing_share", "value": "0.7", "threshold": "0.35", "rule": "<=", "pass": "False",
             "action": "block", "remedy": "aggregation"},
            {"check": "rc_review_complete_share", "value": "1", "threshold": "", "rule": "report", "pass": "",
             "action": "report", "remedy": ""}]
    for r in base:
        r.update(kw.get(r["check"], {}))
    return base + kw.get("extra", [])


def test_stop_rule_verdict():
    from freeze import stop_rule_verdict
    failing, ok, why = stop_rule_verdict(rows())
    assert ok and len(failing) == 2 and "every RC case" in why
    assert not stop_rule_verdict(rows(rc_review_complete_share={"value": "0.9"}))[1]
    assert not stop_rule_verdict(rows(total_rc_events_in_panel={"pass": "True"}))[1]
    inputs = {"check": "x_distinct_values:prior_ca_a13_4q", "value": "1", "threshold": "2", "rule": ">=", "pass": "False",
              "action": "block", "remedy": "inputs"}
    assert not stop_rule_verdict(rows(extra=[inputs]))[1]


def test_apply_verification_only_confirmed_rows(tmp_path):
    from apply_verification import apply
    book = tmp_path / "naics_review_RC_RM.xlsx"
    wb = Workbook()
    ws = wb.active
    ws.title = "coding"
    cols = ["case_number", "industry_group", "naics_assigned", "naics_level", "naics_confidence", "naics_source",
            "naics_reviewer", "naics_review_date", "naics_notes"]
    ws.append(cols)
    ws.append(["10-RC-000001", "non-target", "488190", "6", "Medium", "old", "YK", None, "decision: old"])
    ws.append(["10-RC-000002", "3361", "336110", "6", "High", "old", "YK", None, ""])
    wb.save(book)
    sheet = tmp_path / "v.xlsx"
    v = pd.DataFrame([
        {"case_number": "10-RC-000001", "현재_group": "non-target", "현재_NAICS": "488190", "현재_근거": "old",
         "현재_메모": "decision: old", "제안_group": "3364", "제안_NAICS": "336411", "제안_근거": "new src",
         "제안_메모": "rebuild program", "확인(Y)": "Y", "최종_group": "3364", "최종_tier": "Medium", "이니셜": "AB",
         "날짜": "2026-12-07"},
        {"case_number": "10-RC-000002", "현재_group": "3361", "제안_group": "3361", "확인(Y)": "", "최종_group": "3361",
         "최종_tier": "High", "이니셜": "AB"}])
    with pd.ExcelWriter(sheet) as xw:
        v.to_excel(xw, sheet_name="검토", index=False)
    log = apply(sheet, book)
    assert log.set_index("case_number")["result"].to_dict() == {"10-RC-000001": "applied", "10-RC-000002": "not confirmed"}
    ws = load_workbook(book)["coding"]
    assert [c.value for c in ws[2]][:7] == ["10-RC-000001", "3364", "336411", "6", "Medium", "new src", "AB"]
    assert ws.cell(2, 9).value == "decision: rebuild program"
    assert ws.cell(3, 7).value == "YK"  # unconfirmed row untouched
    assert any((tmp_path / "backups").glob("*.xlsx"))


def test_apply_verification_bulk_acceptance_is_labelled(tmp_path):
    from apply_verification import apply
    book = tmp_path / "naics_review_RC_RM.xlsx"
    wb = Workbook()
    ws = wb.active
    ws.title = "coding"
    ws.append(["case_number", "industry_group", "naics_assigned", "naics_level", "naics_confidence", "naics_source",
               "naics_reviewer", "naics_review_date", "naics_notes"])
    ws.append(["10-RC-000003", "non-target", "238220", "6", "High", "old", "YK", None, "decision: old"])
    ws.append(["10-RC-000004", "3361", "336110", "6", "High", "old", "YK", None, ""])
    wb.save(book)
    sheet = tmp_path / "v.xlsx"
    v = pd.DataFrame([
        {"case_number": "10-RC-000003", "현재_group": "non-target", "현재_메모": "decision: old", "제안_group": "333",
         "제안_NAICS": "333415", "제안_level": "6", "제안_tier": "Medium", "제안_근거": "plant page", "제안_메모": "plant rule"},
        {"case_number": "10-RC-000004", "현재_group": "3361", "제안_group": "3361", "제안_NAICS": "336110", "제안_tier": "High",
         "확인(Y)": "Y", "최종_group": "3361", "최종_tier": "High", "이니셜": "YK", "날짜": "2026-12-07"}])
    with pd.ExcelWriter(sheet) as xw:
        v.to_excel(xw, sheet_name="검토", index=False)
    log = apply(sheet, book, accept_initials="YK").set_index("case_number")["result"].to_dict()
    assert log == {"10-RC-000003": "accepted in bulk", "10-RC-000004": "applied"}
    same = sheet.parent / "same.xlsx"
    with pd.ExcelWriter(same) as xw:
        pd.DataFrame([{"case_number": "10-RC-000004", "현재_group": "3361", "현재_NAICS": "336110", "현재_tier": "High",
                       "제안_group": "3361", "제안_NAICS": "336110", "제안_tier": "Medium"}]).to_excel(xw, sheet_name="검토", index=False)
    assert apply(same, book, dry_run=True, accept_initials="YK")["result"].tolist() == ["group unchanged: kept"]
    assert apply(same, book, dry_run=True, accept_initials="YK", all_fields=True)["result"].tolist() == ["accepted in bulk"]
    ws = load_workbook(book)["coding"]
    assert [c.value for c in ws[2]][1:5] == ["333", "333415", "6", "Medium"]
    assert ws.cell(2, 9).value.startswith("decision: plant rule") and "no row-by-row source check" in ws.cell(2, 9).value
    assert "in bulk" not in (ws.cell(3, 9).value or "")


def run(args, env, ok=True):
    res = subprocess.run([sys.executable, *args], cwd=REPO, env=env, capture_output=True, text=True)
    if ok:
        assert res.returncode == 0, res.stdout[-2000:] + res.stderr[-2000:]
    return res


def test_descriptive_path_on_fixture(tmp_path):
    make(tmp_path)
    cfg = draft_config((REPO / "config" / "prereg.yaml").read_text(encoding="utf-8"))
    cfg = re.sub(r"^(\s*min_total_rc:\s*)\d+", r"\g<1>100000", cfg, count=1, flags=re.M)  # force the coding-limited rule
    (tmp_path / "prereg.yaml").write_text(cfg, encoding="utf-8")
    env = {**os.environ, "PROJECT_ROOT": str(tmp_path), "PREREG_CONFIG": str(tmp_path / "prereg.yaml")}
    run(["scripts/check_downloads.py"], env)
    run(["run_pipeline.py", "--stage", "build", "--no-geocoder"], env)
    simulate_review(tmp_path)
    run(["run_pipeline.py", "--stage", "build", "--no-geocoder"], env)
    run(["run_pipeline.py", "--stage", "feasibility", "--draws", "2"], env)
    plain = run(["scripts/freeze.py"], env, ok=False)
    assert plain.returncode == 1 and "freeze.py --descriptive" in plain.stdout
    run(["scripts/freeze.py", "--descriptive"], env)
    text = (tmp_path / "prereg.yaml").read_text(encoding="utf-8")
    assert 'analysis_mode: "descriptive"' in text and 'status: "frozen"' in text
    assert "Analysis mode: descriptive" in (tmp_path / "outputs" / "freeze_record.md").read_text(encoding="utf-8")
    run(["run_pipeline.py", "--stage", "models"], env)
    out = tmp_path / "outputs" / "descriptive"
    rb = pd.read_csv(out / "rate_by_bin.csv")
    assert {"emp_growth_l1", "prior_ca_a13_4q"} <= set(rb["covariate"]) and "missing" in set(rb["bin"]) | {"missing"}
    assert (out / "descriptive_report.md").exists() and (tmp_path / "figures" / "fig10_descriptive_rates.png").exists()
    assert not (tmp_path / "outputs" / "models").exists()
    audit = pd.read_csv(tmp_path / "outputs" / "audit" / "audit_report.csv")
    assert audit["pass"].all(), audit
    assert run(["-m", "src.models"], env, ok=False).returncode == 1
    shutil.rmtree(tmp_path / "data" / "raw" / "osha", ignore_errors=True)


def test_report_numbers_in_plain_notation():
    import numpy as np
    from src.descriptive import fmt_number, md_table
    assert fmt_number(53755.0) == "53,755"
    assert fmt_number(np.int64(235355)) == "235,355"
    assert fmt_number(22403.6) == "22,404"
    assert fmt_number(0.04464) == "0.04464"
    assert fmt_number(1.18) == "1.18"
    assert fmt_number(0.00001) == "0.00001"
    assert fmt_number(float("nan")) == ""
    assert fmt_number(2015, "year") == "2015"
    table = md_table(pd.DataFrame({"year": [2024], "cells": [53755.0], "rate": [0.1699]}))
    assert "e+" not in table and "| 2024 | 53,755 | 0.1699 |" in table
