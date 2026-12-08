"""Protocol v2.3 additions: exclusions, boundary bounds, new panel measures, second coder."""
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.config import load_config
from src.models import spec_list
from src.panel import other_county_windows
from src.second_coder import agreement, draw

REPO = Path(__file__).resolve().parents[1]


def test_exclusion_list_applies_to_every_table():
    from src.nlrb_cases import apply_exclusions, exclusions
    cfg = load_config()
    assert "10-RC-305694" in exclusions(cfg)
    df = pd.DataFrame({"case_number": ["10-RC-305694", "10-RC-000001"]})
    assert apply_exclusions(cfg, df)["case_number"].tolist() == ["10-RC-000001"]
    sys.path.insert(0, str(REPO / "scripts"))
    from build_coding_workbook import load_extract
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        (d / "raw").mkdir()
        df.assign(case_type="RC").to_csv(d / "cases.csv", index=False)
        df.to_csv(d / "raw" / "filing.csv", index=False)
        t = load_extract(d, exclusions(cfg))
        assert t["_excluded"] == ["10-RC-305694"] and len(t["cases"]) == len(t["filing"]) == 1


def test_new_sensitivities_resolve():
    specs = {s["id"]: s for s in spec_list(load_config())}
    a = specs["S_emp_asymmetry"]
    assert "emp_growth_l1" not in a["x"] and a["x"][-2:] == ["emp_growth_pos_l1", "emp_growth_neg_l1"]
    assert a["wald_equal"] == ["emp_growth_pos_l1", "emp_growth_neg_l1"]
    assert {"prior_ca_a13_d24", "prior_ca_a5_d24"} <= set(specs["S_ca_donut"]["x"])
    assert "prior_ca_a13_4q" in specs["S_ca_spillover"]["x"] and "prior_ca_a13_other_4q" in specs["S_ca_spillover"]["x"]
    assert specs["S_rc_rm_post_cemex"]["outcome"] == "rc_rm_count" and specs["S_rc_rm_post_cemex"]["sample"]["start"] == "2023Q3"
    assert specs["S_boundary_excl"]["outcome"] == "rc_count_nobd"
    assert "S_qwi_fill" not in specs  # conditional: never run by the model runner


def test_other_county_window_excludes_nothing_but_time():
    # two counties in state 13, one in 01; charges in county 13001 (q 100) and 13003 (q 101)
    counts = pd.DataFrame({"area": ["13001", "13003", "01001"], "group": ["3364"] * 3, "qi": [100, 101, 101],
                           "ca_a13": [1, 2, 5], "ca_a13_h": [1, 0, 0], "ca_a13_hml": [1, 2, 5]})
    panel = pd.DataFrame({"area": ["13001", "13003", "01001"], "group": ["3364"] * 3, "qi": [102, 102, 102]})
    out = other_county_windows(counts, panel, 96, 106, 4).set_index("area")
    # state totals over [t-4, t-1] = 3 in state 13, 5 in state 01; the own county is subtracted in assemble
    assert out.loc["13001", "st_ca_a13_4q"] == 3 and out.loc["01001", "st_ca_a13_4q"] == 5
    assert out.loc["13003", "st_ca_a13_h_4q"] == 1


def test_feasibility_reports_boundary_bounds():
    from src.feasibility import stop_rules
    cfg = load_config()
    panel = pd.DataFrame({"rc_count": [2.0, 1.0], "state": ["GA", "AL"], "group": ["3364", "3361"],
                          "emp_growth_l1": [0.1, 0.0], "wage_growth_l1": [0.0, 0.1]})
    events = pd.DataFrame({"assignment": ["in_panel"] * 3 + ["not_target_industry"],
                           "naics_status": ["target"] * 3 + ["non_target"], "naics_confidence": ["High"] * 4,
                           "county_confidence": ["High"] * 4, "boundary_flag": [1, 0, 0, 1]})
    r = {x["check"]: x for x in stop_rules(cfg, panel, events)}
    assert r["boundary_events_in_panel"]["value"] == 1 and r["total_rc_events_without_boundary"]["value"] == 2
    assert r["boundary_cases_coded_non_target"]["value"] == 1 and r["total_rc_events_in_panel"]["value"] == 3


def test_second_coder_draw_and_weighted_agreement():
    cases = pd.DataFrame({"case_number": [f"10-RC-{i:06d}" for i in range(40)]})
    sig = pd.Series([i < 10 for i in range(40)])
    meta = draw(cases, sig, boundary={"10-RC-000035", "10-RC-999999"}, seed=1, frac=0.2)
    assert meta["strata"] == {"signal": {"N": 10, "n": 4}, "no_signal": {"N": 30, "n": 4}} and meta["n_boundary"] == 1
    assert draw(cases, sig, {"10-RC-000035"}, 1, 0.2)["cases"] == meta["cases"]  # same seed, same sample
    picked = pd.DataFrame(meta["cases"])
    first = picked.assign(industry_group=np.where(picked["stratum"] == "signal", "3363", "non-target"),
                          naics_confidence="High")
    second = first.copy()
    flip = second.index[second["stratum"] == "no_signal"][0]
    second.loc[flip, "industry_group"] = "3363"
    summary, rows = agreement(first, second, meta, ["3363"], ["High", "Medium"])
    s = summary.set_index(["part", "measure"])
    # one of 4 no_signal cases differs; weights N/n = 2.5 (signal) and 7.5 (no_signal)
    assert s.loc[("no_signal", "industry group"), "agreement"] == pytest.approx(0.75)
    assert s.loc[("random sample (weighted)", "industry group"), "agreement"] == pytest.approx(1 - 7.5 / 40)
    assert s.loc[("boundary census (unweighted)", "industry group"), "n"] == 1


def _run(script, root, *args, ok=True):
    env = {**os.environ, "PROJECT_ROOT": str(root), "PREREG_CONFIG": str(root / "prereg.yaml")}
    res = subprocess.run([sys.executable, script, *args], cwd=REPO, env=env, capture_output=True, text=True)
    if ok:
        assert res.returncode == 0, res.stdout[-3000:] + res.stderr[-2000:]
    return res


def test_second_coder_cli(fixture_root, tmp_path):
    import shutil
    ext = tmp_path / "extract"
    _run("scripts/extract_rc_rm.py", fixture_root, "--out", str(ext))
    root = tmp_path / "root"
    (root / "data" / "manual").mkdir(parents=True)
    shutil.copy(fixture_root / "prereg.yaml", root / "prereg.yaml")
    book = root / "data" / "manual" / "naics_review_RC_RM.xlsx"
    _run("scripts/build_coding_workbook.py", root, "--extract", str(ext), "--out", str(book))
    _run("scripts/second_coder.py", root, "draw", "--extract", str(ext))
    assert _run("scripts/second_coder.py", root, "draw", "--extract", str(ext), ok=False).returncode == 1
    meta = json.loads((root / "data" / "manual" / "second_coder_sample.json").read_text())
    sample = [c["case_number"] for c in meta["cases"]]
    _run("scripts/second_coder.py", root, "build")
    book2 = root / "data" / "manual" / "second_coder_RC_RM.xlsx"
    d2 = pd.read_excel(book2, sheet_name="coding", dtype=str)
    assert sorted(d2["case_number"]) == sorted(sample)
    assert not {"assist_group", "suggested_group", "assist_decision"} & set(d2.columns)
    assert _run("scripts/second_coder.py", root, "agree", ok=False).returncode == 1  # nobody has coded
    # second coder codes everything; the first coder codes in the main workbook
    from openpyxl import load_workbook
    for path, initials in ((book2, "S2"), (book, "T")):
        wb = load_workbook(path)
        ws = wb["coding"]
        col = {c.value: c.column for c in ws[1]}
        for r in range(2, ws.max_row + 1):
            if ws.cell(row=r, column=col["case_number"]).value in sample:
                ws.cell(row=r, column=col["industry_group"], value="non-target")
                ws.cell(row=r, column=col["naics_confidence"], value="Medium")
                ws.cell(row=r, column=col["naics_reviewer"], value=initials)
        wb.save(path)
    assert _run("scripts/second_coder.py", root, "build", ok=False).returncode == 1  # would discard entries
    _run("scripts/second_coder.py", root, "agree")
    s = pd.read_csv(root / "outputs" / "coding" / "second_coder_agreement.csv")
    assert (s["agreement"].dropna() == 1.0).all()
    assert _run("scripts/second_coder.py", root, "agree", ok=False).returncode == 1  # once, before adjudication


def test_boundary_bounds_read_from_csv_text():
    """rc_event_assignment_plan*.csv is read with dtype=str; the boundary flag must still be recognised."""
    from src.feasibility import stop_rules
    cfg = load_config()
    panel = pd.DataFrame({"rc_count": [2.0, 1.0], "state": ["GA", "AL"], "group": ["3364", "3361"],
                          "emp_growth_l1": [0.1, 0.0], "wage_growth_l1": [0.0, 0.1]})
    events = pd.DataFrame({"assignment": ["in_panel"] * 3 + ["not_target_industry"],
                           "naics_status": ["target"] * 3 + ["non_target"], "naics_confidence": ["High"] * 4,
                           "county_confidence": ["High"] * 4, "boundary_flag": ["1", "0", "0", "1"]})
    r = {x["check"]: x for x in stop_rules(cfg, panel, events)}
    assert r["boundary_events_in_panel"]["value"] == 1 and r["boundary_cases_coded_non_target"]["value"] == 1


def test_flat_covariate_blocks_as_input_problem():
    from src.feasibility import classify, recommend, stop_rules
    cfg = load_config()
    panel = pd.DataFrame({"rc_count": [2.0, 1.0, 0.0], "state": ["GA", "AL", "GA"], "group": ["3364", "3361", "3364"],
                          "emp_growth_l1": [0.1, 0.0, 0.2], "wage_growth_l1": [0.0, 0.1, 0.3],
                          "prior_ca_a13_4q": [0.0, 0.0, 0.0], "prior_ca_a5_4q": [0.0, 1.0, 0.0],
                          "prior_rc_4q": [0.0, 1.0, 2.0]})
    events = pd.DataFrame({"assignment": ["in_panel"] * 3, "naics_status": ["target"] * 3,
                           "naics_confidence": ["High"] * 3, "county_confidence": ["High"] * 3})
    rows = classify(cfg, stop_rules(cfg, panel, events))
    r = {x["check"]: x for x in rows}
    assert r["x_distinct_values:prior_ca_a13_4q"]["pass"] is False
    assert r["x_distinct_values:prior_ca_a13_4q"]["remedy"] == "inputs"
    assert r["x_distinct_values:emp_growth_l1"]["pass"] is True
    assert "Input checks fail" in recommend(cfg, rows)
