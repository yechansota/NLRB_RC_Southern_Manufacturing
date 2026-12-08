"""Blind sample, sealing and agreement for the assisted NAICS suggestions (see docs/CODING_MANUAL.md, section 7).

    python scripts/assist_suggestions.py draw                  # once, before any suggestion is written
    python scripts/assist_suggestions.py seal --working FILE   # split suggestions: open rows / sealed blind rows
    python scripts/assist_suggestions.py exposure [--books F]  # record blind cases whose employer shows a suggestion
    python scripts/assist_suggestions.py status
    python scripts/assist_suggestions.py unseal                # after every blind case has been coded

A blind case counts as coded only with industry_group or naics_confidence AND the reviewer's initials (naics_reviewer).

Files in data/manual/: assist_blind.json (sample, seed, digest), assist_sealed.b64 (blind rows, do not decode by
hand), assist_suggestions.csv (open rows). Agreement goes to outputs/coding/.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.assist import (ASSIST_COLS, ASSIST_TIERS, BLIND_FILE, EXPOSURE_RULE, OPEN_FILE, SEALED_FILE,  # noqa: E402
                        agreement, draw_blind, exposed_cases, now, pack, read_blind, unpack, write_blind)
from src.config import load_config, load_lexicon, p  # noqa: E402
from src.naics_coding import _norm_review, keyword_screen, prior_entries  # noqa: E402

SEED, FRAC, WINDOW = 20261117, 0.10, (2015, 2025)


def validate(cfg, s: pd.DataFrame) -> list[str]:
    groups = {*cfg["industries"]["groups"], "non-target", ""}
    bad = []
    if missing := [c for c in ["case_number", *ASSIST_COLS] if c not in s]:
        return [f"missing columns: {missing}"]
    if (x := ~s["assist_group"].isin(groups)).any():
        bad.append(f"unknown assist_group in {int(x.sum())} rows")
    if (x := ~s["assist_tier"].isin([*ASSIST_TIERS, ""])).any():
        bad.append(f"unknown assist_tier in {int(x.sum())} rows (High is never suggested)")
    if (x := (s["assist_group"] != "") & (s["assist_sources"].str.strip() == "")).any():
        bad.append(f"{int(x.sum())} suggestions without a source")
    if (x := s["case_number"].duplicated()).any():
        bad.append(f"{int(x.sum())} duplicated case numbers")
    return bad


def record_exposure(cfg, manual: Path, meta: dict, extract: Path, books: list[str], coder: pd.DataFrame) -> list[str]:
    """Add blind cases whose employer shows a suggestion or a draft elsewhere; exposure only grows."""
    blind = {c["case_number"] for c in meta["cases"]}
    visible = set(pd.read_csv(manual / OPEN_FILE, dtype=str)["case_number"]) if (manual / OPEN_FILE).exists() else set()
    entered = coder[(coder[["industry_group", "naics_confidence", "naics_assigned"]] != "").any(axis=1)]
    visible |= set(entered["case_number"])
    for b in books:
        d = _norm_review(pd.read_excel(b, sheet_name="coding", dtype=object))
        visible |= set(d.loc[(d[["industry_group", "naics_confidence"]] != "").any(axis=1), "case_number"])
    cases = pd.read_csv(extract / "cases.csv", dtype=str)
    ex = meta.get("exposure") or {"rule": EXPOSURE_RULE, "exposed": [], "history": []}
    new = sorted(set(exposed_cases(cases, blind, visible)) - set(ex["exposed"]))
    ex["exposed"] = sorted(set(ex["exposed"]) | set(new))
    ex["history"].append({"at": now(), "added": new, "basis": [OPEN_FILE, "coder columns", *map(lambda x: Path(x).name, books)]})
    meta["exposure"] = ex
    write_blind(manual, meta)
    return new


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=["draw", "seal", "exposure", "status", "unseal"])
    ap.add_argument("--books", nargs="*", default=[], help="workbooks whose coder columns were seen (exposure)")
    ap.add_argument("--working", help="CSV with case_number and the assist_* columns (seal)")
    ap.add_argument("--extract", help="extract folder (default data/extracts/rc_rm)")
    a = ap.parse_args()
    cfg = load_config()
    manual = p(cfg, "manual")
    meta = read_blind(manual)

    if a.action == "draw":
        if meta:
            print(f"{BLIND_FILE} exists (drawn {meta['drawn_at']}); a blind sample is never redrawn")
            return 1
        src = Path(a.extract) if a.extract else cfg["_root"] / "data" / "extracts" / "rc_rm"
        cases = pd.read_csv(src / "cases.csv", dtype=str)
        meta = draw_blind(cases, keyword_screen(cases, load_lexicon()), SEED, FRAC, *WINDOW)
        write_blind(manual, meta)
        print(f"drew {len(meta['cases'])} cases: {meta['strata']} -> {manual / BLIND_FILE}")
        return 0
    if not meta:
        print(f"{BLIND_FILE} not found: run `draw` first")
        return 1
    blind = {c["case_number"] for c in meta["cases"]}

    if a.action == "seal":
        s = pd.read_csv(a.working, dtype=str).fillna("")
        if bad := validate(cfg, s):
            print("not sealed: " + "; ".join(bad))
            return 1
        b = s[s["case_number"].isin(blind)].sort_values("case_number")[["case_number", *ASSIST_COLS]]
        if meta.get("sealed_sha256"):
            if pack(b)[1] != meta["sealed_sha256"]:
                print("blind suggestions differ from the sealed version; sealed rows cannot change")
                return 1
        else:
            if len(b) != len(blind):
                print(f"{len(blind) - len(b)} blind cases have no suggestion row; seal only when all are written")
                return 1
            text, sha = pack(b)
            (manual / SEALED_FILE).write_text(text + "\n")
            meta.update(sealed_sha256=sha, sealed_at=now())
            write_blind(manual, meta)
        o = s[~s["case_number"].isin(blind)].sort_values("case_number")[["case_number", *ASSIST_COLS]]
        o.to_csv(manual / OPEN_FILE, index=False)
        print(f"sealed {len(b)} blind rows (sha256 {meta['sealed_sha256'][:12]}...); {len(o)} open rows -> {OPEN_FILE}")
        return 0

    extract = Path(a.extract) if a.extract else cfg["_root"] / "data" / "extracts" / "rc_rm"
    entries = prior_entries(cfg)
    if a.action == "exposure":
        if meta.get("unsealed_at"):
            print("already released; exposure is recorded before unsealing only")
            return 1
        new = record_exposure(cfg, manual, meta, extract, a.books, entries[~entries["case_number"].isin(blind)])
        print(f"exposed blind cases: {len(meta['exposure']['exposed'])} of {len(blind)} ({len(new)} added) -> {BLIND_FILE}")
        return 0
    coder = entries[entries["case_number"].isin(blind)]
    done = coder[((coder["industry_group"] != "") | (coder["naics_confidence"] != "")) & (coder["naics_reviewer"] != "")]
    todo = sorted(blind - set(done["case_number"]))
    if a.action == "status":
        n_ex = len((meta.get("exposure") or {}).get("exposed", []))
        print(f"blind cases {len(blind)}; coded with initials {len(blind) - len(todo)}; exposed {n_ex}; "
              f"sealed {bool(meta.get('sealed_sha256'))}; released {meta.get('unsealed_at') or 'no'}")
        return 0
    if todo:
        print(f"{len(todo)} blind cases not coded yet (need industry_group or naics_confidence, and naics_reviewer "
              f"initials): {', '.join(todo[:10])}" + (" ..." if len(todo) > 10 else ""))
        return 1
    if extract.exists():
        record_exposure(cfg, manual, meta, extract, a.books, entries[~entries["case_number"].isin(blind)])
    sealed = unpack((manual / SEALED_FILE).read_text().strip(), meta["sealed_sha256"])
    summary, rows = agreement(coder, sealed, meta, list(cfg["industries"]["groups"]))
    out = p(cfg, "outputs", "coding")
    summary.assign(sealed_sha256=meta["sealed_sha256"], released_at=now()).to_csv(out / "blind_agreement.csv", index=False)
    rows.drop(columns=["naics_source", "naics_notes"], errors="ignore").to_csv(out / "blind_agreement_cases.csv", index=False)
    meta["unsealed_at"] = now()
    write_blind(manual, meta)
    print(summary.round(3).to_string(index=False))
    print(f"-> {out / 'blind_agreement.csv'}; rebuild the workbook to see the released suggestions")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
