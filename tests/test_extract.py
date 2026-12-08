import os
import subprocess
import sys
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parents[1]


def test_extract_rc_rm_on_fixture(fixture_root):
    env = {**os.environ, "PROJECT_ROOT": str(fixture_root), "PREREG_CONFIG": str(fixture_root / "prereg.yaml")}
    out = fixture_root / "extract_test"
    res = subprocess.run([sys.executable, "scripts/extract_rc_rm.py", "--out", str(out)], cwd=REPO, env=env,
                         capture_output=True, text=True)
    assert res.returncode == 0, res.stdout[-2000:] + res.stderr[-2000:]
    cases = pd.read_csv(out / "cases.csv", dtype=str)
    filing = pd.read_csv(out / "raw" / "filing.csv", dtype=str)
    part = pd.read_csv(out / "raw" / "participant.csv", dtype=str)
    assert set(cases["case_type"]) <= {"RC", "RM"} and len(cases) == len(filing) > 0
    assert set(part["case_number"]) <= set(filing["case_number"]) and "phone_number" not in part
    man = pd.read_csv(out / "MANIFEST.csv")
    assert {"cases.csv", "raw/filing.csv", "raw/participant.csv"} <= set(man["file"])
