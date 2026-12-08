import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from openpyxl import load_workbook

from src.assist import (ASSIST_COLS, SEALED_NOTE, agreement, draw_blind, for_workbook, kappa, pack, unpack,
                        write_blind)

REPO = Path(__file__).resolve().parents[1]


def _cases(n=200):
    rng = np.random.default_rng(1)
    years = rng.integers(2013, 2026, n)
    cases = pd.DataFrame({"case_number": [f"10-{'RC' if i % 9 else 'RM'}-{100000 + i}" for i in range(n)],
                          "case_type": ["RC" if i % 9 else "RM" for i in range(n)],
                          "date_filed": [f"{y}-06-01" for y in years]})
    screen = pd.DataFrame({"keyword_group": [("3363" if i % 4 == 0 else None) for i in range(n)],
                           "keyword_hits": ["" for _ in range(n)], "generic_mfg": [int(i % 7 == 0) for i in range(n)]})
    return cases, screen


def test_draw_blind_is_deterministic_and_balanced():
    cases, screen = _cases()
    a = draw_blind(cases, screen, 20261117, 0.10, 2015, 2025)
    b = draw_blind(cases, screen, 20261117, 0.10, 2015, 2025)
    assert [c["case_number"] for c in a["cases"]] == [c["case_number"] for c in b["cases"]]
    window = cases[(cases.case_type == "RC") & pd.to_datetime(cases.date_filed).dt.year.between(2015, 2025)]
    assert len(a["cases"]) == int(0.10 * len(window))
    assert set(c["case_number"] for c in a["cases"]) <= set(window.case_number)
    n = {k: v["n"] for k, v in a["strata"].items()}
    assert abs(n["signal"] - n["no_signal"]) <= 1  # equal allocation
    assert sum(v["N"] for v in a["strata"].values()) == len(window)
    c = draw_blind(cases, screen, 1, 0.10, 2015, 2025)
    assert [x["case_number"] for x in c["cases"]] != [x["case_number"] for x in a["cases"]]


def test_kappa_values():
    a = pd.Series(list("aabb"))
    assert kappa(a, a) == pytest.approx(1.0)
    # po = 0.5, pe = 0.5 -> 0
    assert kappa(pd.Series(list("aabb")), pd.Series(list("abab"))) == pytest.approx(0.0)
    # hand computation: po = 3/4; pe = (3/4)(1/2) + (1/4)(1/2) = 1/2 -> (0.75 - 0.5) / 0.5 = 0.5
    assert kappa(pd.Series(list("aaab")), pd.Series(list("aabb"))) == pytest.approx(0.5)
    assert np.isnan(kappa(pd.Series(list("aaaa")), pd.Series(list("aaaa"))))
    # weights 3,1,1,1 (normalised 1/2, 1/6, 1/6, 1/6): po = 5/6; P_x(a) = 5/6, P_y(a) = 4/6
    # pe = (5/6)(4/6) + (1/6)(2/6) = 22/36 -> kappa = (30/36 - 22/36) / (14/36) = 8/14
    w = pd.Series([3.0, 1.0, 1.0, 1.0])
    assert kappa(pd.Series(list("aaab")), pd.Series(list("aabb")), w) == pytest.approx(8 / 14)


def test_pack_unpack_detects_changes():
    df = pd.DataFrame({"case_number": ["10-RC-1"], **{c: ["x"] for c in ASSIST_COLS}})
    text, sha = pack(df)
    assert unpack(text, sha).equals(df.astype(str))
    tampered, _ = pack(df.assign(assist_group="y"))
    with pytest.raises(ValueError):
        unpack(tampered, sha)


def test_for_workbook_keeps_blind_rows_sealed(tmp_path):
    rows = pd.DataFrame({"case_number": ["A", "B", "C"], "assist_group": ["3361", "non-target", "333"],
                         "assist_naics": ["3361", "", "333415"], "assist_alt": "", "assist_tier": "Medium",
                         "assist_reason": "r", "assist_sources": "s", "assist_flags": ""})
    rows[rows.case_number != "B"].to_csv(tmp_path / "assist_suggestions.csv", index=False)
    text, sha = pack(rows[rows.case_number == "B"])
    (tmp_path / "assist_sealed.b64").write_text(text + "\n")
    meta = {"cases": [{"case_number": "B", "stratum": "signal"}], "strata": {"signal": {"N": 1, "n": 1}},
            "sealed_sha256": sha, "unsealed_at": None}
    write_blind(tmp_path, meta)
    out, status = for_workbook(tmp_path, pd.Series(["A", "B", "C", "D"]))
    out = out.set_index("case_number")
    assert out.loc["B", "assist_reason"] == SEALED_NOTE and (out.loc["B", ASSIST_COLS[:4]] == "").all()
    assert out.loc["A", "assist_group"] == "3361" and (out.loc["D"] == "").all()
    assert "1 blind cases sealed" in status
    write_blind(tmp_path, {**meta, "unsealed_at": "2026-12-01T00:00:00Z"})
    out = for_workbook(tmp_path, pd.Series(["B"]))[0].set_index("case_number")
    assert out.loc["B", "assist_group"] == "non-target"


def test_agreement_uses_stratum_weights():
    meta = {"cases": [{"case_number": c, "stratum": s} for c, s in
                      [("a", "signal"), ("b", "signal"), ("c", "no_signal"), ("d", "no_signal")]],
            "strata": {"signal": {"N": 10, "n": 2}, "no_signal": {"N": 90, "n": 2}}}
    coder = pd.DataFrame({"case_number": list("abcd"), "industry_group": ["3361", "333", "non-target", "non-target"]})
    sealed = pd.DataFrame({"case_number": list("abcd"), "assist_group": ["3361", "3363", "non-target", "3363"],
                           "assist_tier": "Medium"})
    summary, rows = agreement(coder, sealed, meta, ["3361", "3363", "333"])
    s = summary.set_index(["stratum", "measure"])["agreement"]
    assert s[("signal", "industry group")] == pytest.approx(0.5)
    assert s[("no_signal", "industry group")] == pytest.approx(0.5)
    # weights 5 (signal) and 45 (no_signal): target-vs-not agrees on a, b, c -> (5 + 5 + 45) / 100
    assert s[("overall (weighted)", "target vs not")] == pytest.approx(0.55)
    assert len(rows) == 4


def _run(script, root, *args, ok=True):
    env = {**os.environ, "PROJECT_ROOT": str(root), "PREREG_CONFIG": str(root / "prereg.yaml")}
    res = subprocess.run([sys.executable, script, *args], cwd=REPO, env=env, capture_output=True, text=True)
    if ok:
        assert res.returncode == 0, res.stdout[-3000:] + res.stderr[-2000:]
    return res


def test_draw_seal_build_unseal(fixture_root, tmp_path):
    import shutil
    ext = tmp_path / "extract"
    _run("scripts/extract_rc_rm.py", fixture_root, "--out", str(ext))
    root = tmp_path / "root"
    (root / "data" / "manual").mkdir(parents=True)
    shutil.copy(fixture_root / "prereg.yaml", root / "prereg.yaml")
    _run("scripts/assist_suggestions.py", root, "draw", "--extract", str(ext))
    assert _run("scripts/assist_suggestions.py", root, "draw", "--extract", str(ext), ok=False).returncode == 1
    meta = json.loads((root / "data" / "manual" / "assist_blind.json").read_text())
    blind = [c["case_number"] for c in meta["cases"]]
    cases = pd.read_csv(ext / "cases.csv", dtype=str)
    win = cases[(cases.case_type == "RC") & pd.to_datetime(cases.date_filed).dt.year.between(2015, 2025)]
    work = pd.DataFrame({"case_number": win.case_number.to_numpy()})
    work["assist_group"] = np.where(np.arange(len(work)) % 2 == 0, "3363", "non-target")
    work = work.assign(assist_naics="", assist_alt="", assist_tier="Medium", assist_reason="test",
                       assist_sources="case record", assist_flags="")
    bad = work.assign(assist_tier="High")
    bad.to_csv(tmp_path / "bad.csv", index=False)
    assert _run("scripts/assist_suggestions.py", root, "seal", "--working", str(tmp_path / "bad.csv"),
                ok=False).returncode == 1
    work.to_csv(tmp_path / "work.csv", index=False)
    _run("scripts/assist_suggestions.py", root, "seal", "--working", str(tmp_path / "work.csv"))
    # the blind rows can be re-sealed unchanged but never changed
    _run("scripts/assist_suggestions.py", root, "seal", "--working", str(tmp_path / "work.csv"))
    flipped = work.assign(assist_group=np.where(work.case_number.isin(blind), "3361", work.assist_group))
    flipped.to_csv(tmp_path / "flip.csv", index=False)
    assert _run("scripts/assist_suggestions.py", root, "seal", "--working", str(tmp_path / "flip.csv"),
                ok=False).returncode == 1

    book = root / "data" / "manual" / "naics_review_RC_RM.xlsx"
    _run("scripts/build_coding_workbook.py", root, "--extract", str(ext), "--out", str(book))
    d = pd.read_excel(book, sheet_name="coding", dtype=str).fillna("").set_index("case_number")
    assert (d.loc[blind, "assist_reason"] == SEALED_NOTE).all() and (d.loc[blind, "assist_group"] == "").all()
    open_rows = d.index.isin(work.case_number) & ~d.index.isin(blind)
    assert (d.loc[open_rows, "assist_group"] != "").all() and (d.loc[~d.index.isin(work.case_number), "assist_group"] == "").all()
    qa = pd.read_excel(book, sheet_name="QA", dtype=str).set_index("id")
    assert qa.loc["S2-09", "result"] == "PASS" and qa.loc["S4-06", "result"] == "PASS"
    ws = load_workbook(book)["coding"]
    assert ws["AK2"].value == '=IF(OR(Q2="",AD2="",V2=""),"",IF(Q2=AD2,"match","changed"))'

    assert _run("scripts/assist_suggestions.py", root, "unseal", ok=False).returncode == 1  # nothing coded yet
    sealed = work.set_index("case_number").loc[blind, "assist_group"]
    coder = pd.DataFrame({"case_number": blind, "industry_group": [g if i % 2 else "333" for i, g in enumerate(sealed)],
                          "naics_confidence": "Medium"})
    for c in ("naics_assigned", "naics_source", "naics_level", "naics_reviewer", "naics_review_date", "naics_notes"):
        coder[c] = ""
    book.unlink()  # coder entries now come from the CSV
    coder.to_csv(root / "data" / "manual" / "naics_review.csv", index=False)
    # codes without the reviewer's initials are drafts: they do not count as coded
    assert _run("scripts/assist_suggestions.py", root, "unseal", ok=False).returncode == 1
    _run("scripts/assist_suggestions.py", root, "exposure", "--extract", str(ext))
    meta = json.loads((root / "data" / "manual" / "assist_blind.json").read_text())
    exposed = meta["exposure"]["exposed"]
    assert set(exposed) <= set(blind) and meta["exposure"]["rule"] and len(meta["exposure"]["history"]) == 1
    coder["naics_reviewer"] = "T"
    coder.to_csv(root / "data" / "manual" / "naics_review.csv", index=False)
    _run("scripts/assist_suggestions.py", root, "unseal", "--extract", str(ext))
    summary = pd.read_csv(root / "outputs" / "coding" / "blind_agreement.csv")
    strata = {"signal", "no_signal", "overall (weighted)"} | ({"unexposed (unweighted)"} if exposed else set())
    assert len(summary) == 2 * len(strata) and set(summary.stratum) == strata
    assert summary.sealed_sha256.nunique() == 1
    meta = json.loads((root / "data" / "manual" / "assist_blind.json").read_text())
    assert meta["unsealed_at"] and set(exposed) <= set(meta["exposure"]["exposed"])  # exposure only grows
    assert _run("scripts/assist_suggestions.py", root, "exposure", ok=False).returncode == 1  # not after release
    _run("scripts/build_coding_workbook.py", root, "--extract", str(ext), "--out", str(book))
    d = pd.read_excel(book, sheet_name="coding", dtype=str).fillna("").set_index("case_number")
    assert (d.loc[blind, "assist_group"] == sealed.reindex(blind).to_numpy()).all()


def test_exposure_rule():
    from src.assist import exposed_cases, first_word
    cases = pd.DataFrame({"case_number": list("ABCDEFG"),
                          "employer_key": ["k1", "k1", "k2", "k3", "k4", "k5", "k6"],
                          "employer_name_raw": ["Starbucks Corporation", "Starbucks Corp", "Acme Tool Co",
                                                "ACME Forge, LLC", "Savannah Steel", "Memphis Light Gas", "Memphis Tool"]})
    # B shares A's employer_key; D shares C's first distinctive word; G and F differ once the city word is dropped
    assert exposed_cases(cases, blind={"B", "D", "E", "G"}, visible={"A", "C", "F"}) == ["B", "D"]
    assert first_word("The Memphis Light, Gas & Water") == "light" and first_word("Inc.") == ""
    # a blind case never exposes itself
    assert exposed_cases(cases, blind={"A", "B"}, visible={"A", "B"}) == []

