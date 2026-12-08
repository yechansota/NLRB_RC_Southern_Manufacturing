import os
import subprocess
import sys
from pathlib import Path

import pandas as pd

from tests.fixtures import simulate_review

REPO = Path(__file__).resolve().parents[1]


def run(args, env):
    res = subprocess.run([sys.executable, *args], cwd=REPO, env=env, capture_output=True, text=True)
    assert res.returncode == 0, res.stdout[-2000:] + res.stderr[-2000:]
    return res.stdout


def test_end_to_end_on_fixture(tmp_path):
    from tests.fixtures import draft_config, make
    make(tmp_path)
    (tmp_path / "prereg.yaml").write_text(draft_config((REPO / "config" / "prereg.yaml").read_text(encoding="utf-8")),
                                          encoding="utf-8")
    env = {**os.environ, "PROJECT_ROOT": str(tmp_path), "PREREG_CONFIG": str(tmp_path / "prereg.yaml")}
    run(["scripts/check_downloads.py"], env)
    run(["run_pipeline.py", "--stage", "build", "--no-geocoder"], env)
    assert simulate_review(tmp_path) > 0
    run(["run_pipeline.py", "--stage", "build", "--no-geocoder"], env)
    run(["run_pipeline.py", "--stage", "feasibility", "--draws", "5"], env)
    run(["scripts/freeze.py"], env)
    run(["run_pipeline.py", "--stage", "models"], env)
    audit = pd.read_csv(tmp_path / "outputs" / "audit" / "audit_report.csv")
    assert audit["pass"].all(), audit
    hyp = pd.read_csv(tmp_path / "outputs" / "models" / "hypotheses.csv")
    assert set(hyp["hypothesis"]) == {"H1", "H2", "H2a", "H2b", "H3", "H4"}
    panel = pd.read_parquet(tmp_path / "data" / "processed" / "panel_county_group_quarter.parquet")
    cases = pd.read_parquet(tmp_path / "data" / "interim" / "cases_coded.parquet")
    assert "TX" not in set(panel["state"]) and "TX" not in set(cases["unit_state"])
    ro = pd.read_csv(tmp_path / "outputs" / "validation" / "rolling_origin_summary.csv", dtype={"origin": str})
    assert set(ro["origin"]) == {"2018", "2019", "2020", "2021", "2022", "2023", "pooled"}
    assert ro.query("stratum == 'all' and origin == 'pooled'")[["improvement", "lo", "hi"]].notna().all().all()
    assert ro.query("origin == '2020'")["note"].str.contains("COVID-19").all()
    rm = pd.read_csv(tmp_path / "outputs" / "validation" / "rolling_origin_metrics.csv", dtype={"origin": str})
    assert rm.query("stratum.str.startswith('events=')", engine="python")["calibration_slope"].isna().all()
    assert (tmp_path / "figures" / "fig9_rolling_origin.png").exists()
    rev = tmp_path / "data" / "manual" / "naics_review.csv"
    rev.write_text(rev.read_text() + "\n")
    res = subprocess.run([sys.executable, "scripts/freeze.py", "--verify"], cwd=REPO, env=env, capture_output=True, text=True)
    assert res.returncode == 1 and "naics_review.csv" in res.stdout
