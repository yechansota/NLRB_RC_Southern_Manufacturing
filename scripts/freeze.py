"""Freeze the pre-registration after the build and feasibility stages, or verify it is still frozen.

    python scripts/freeze.py                 # freeze (only if the pre-analysis checks passed)
    python scripts/freeze.py --verify        # exit 1 if prereg.yaml, lexicon, manual coding or raw inputs changed
    python scripts/freeze.py --allow-open-review   # freeze with unreviewed RC/RM rows, recorded in the freeze record
    python scripts/freeze.py --descriptive   # stop-rule fallback: a coding-limited rule fails with every RC case
                                             # reviewed; records analysis_mode "descriptive" (protocol section 7)
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.config import LEXICON, load_config, p  # noqa: E402
from src.utils import sha256  # noqa: E402

TIERS = {"High", "Medium", "Low", "Unclassified"}
ACCESS_LOG = ROOT / "docs" / "DATA_ACCESS_LOG.md"


def read_csv(path: Path) -> list[dict[str, str]]:
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def stop_rule_verdict(rows: list[dict[str, str]]) -> tuple[list[dict[str, str]], bool, str]:
    """Failing blocking rules, whether the descriptive fallback applies, and why (protocol section 7)."""
    failing = [r for r in rows if r.get("action", "block") == "block" and r["rule"] in (">=", "<=") and r["pass"] == "False"]
    review = next((r for r in rows if r["check"] == "rc_review_complete_share"), None)
    complete = review is not None and float(review["value"] or 0) >= 1
    coding = [r for r in failing if r.get("remedy") == "coding"]
    inputs = [r for r in failing if r.get("remedy") == "inputs"]
    if inputs:
        return failing, False, "input checks fail (fix the inputs first): " + ", ".join(r["check"] for r in inputs)
    if not coding:
        return failing, False, "no coding-limited rule fails" + (" (aggregation-fixable rules: take the next simplification)"
                                                                  if failing else "")
    if not complete:
        return failing, False, "a coding-limited rule fails but RC review is incomplete: review the remaining cases"
    return failing, True, "coding-limited rule(s) fail with every RC case in the period reviewed: " + \
        ", ".join(f"{r['check']} = {r['value']} (threshold {r['threshold']})" for r in coding)


def preconditions(cfg, allow_open_review: bool, descriptive: bool = False) -> tuple[list[str], list[str]]:
    problems, notes = [], []
    manifest = p(cfg, "raw", "MANIFEST.csv")
    feas = p(cfg, "outputs", "feasibility", "feasibility_checks.csv")
    review = p(cfg, "manual", "naics_review.csv")
    if not ACCESS_LOG.exists():
        problems.append("missing docs/DATA_ACCESS_LOG.md (pre-freeze data access log)")
    for f in (manifest, feas, review):
        if not f.exists():
            problems.append(f"missing {f.relative_to(cfg['_root'])} (run the data, build and feasibility stages)")
    if problems:
        return problems, notes
    failing, fallback, why = stop_rule_verdict(read_csv(feas))
    if descriptive:
        if not fallback:
            problems.append(f"--descriptive does not apply: {why}")
        else:
            notes.append(f"analysis mode descriptive: {why}")
            notes += [f"stop rule failed: {r['check']} = {r['value']} (threshold {r['threshold']})" for r in failing]
    else:
        problems += [f"feasibility rule failed: {r['check']} = {r['value']} (threshold {r['threshold']})" for r in failing]
        if fallback:
            problems.append(f"{why}; the pre-specified fallback is descriptive only: python scripts/freeze.py --descriptive")
    must = set(cfg["naics_coding"]["review_all_case_types"])
    rows = [r for r in read_csv(review) if r["case_type"] in must]
    open_rows = [r["case_number"] for r in rows if r["naics_confidence"] not in TIERS]
    drafts = [r["case_number"] for r in rows if r["naics_confidence"] in TIERS and not r.get("naics_reviewer", "").strip()]
    if open_rows or drafts:
        msg = (f"{len(open_rows)} RC/RM rows in data/manual/naics_review.csv have no naics_confidence and {len(drafts)} "
               "are drafts without reviewer initials (naics_reviewer); a code counts as reviewed only with initials")
        (notes if allow_open_review else problems).append(msg)
    if len(books := sorted(p(cfg, "manual", mkdir=False).glob("naics_review*.xlsx"))) > 1:
        notes.append(f"{len(books)} coding workbooks in data/manual ({', '.join(b.name for b in books)}); the newest "
                     "file wins for every case it contains. Keep one.")
    manual = p(cfg, "manual", mkdir=False)
    blind = manual / "assist_blind.json"
    if blind.exists() and not json.loads(blind.read_text()).get("unsealed_at"):
        notes.append("blind sample still sealed: code the blind cases and run scripts/assist_suggestions.py unseal")
    sc = manual / cfg.get("second_coder", {}).get("sample_file", "second_coder_sample.json")
    if not (sc.exists() and json.loads(sc.read_text()).get("agreement_at")):
        notes.append("second-coder agreement not computed (scripts/second_coder.py); report this in the README "
                     "limitations as the main measurement limitation")
    return problems, notes


def tracked(cfg) -> list[Path]:
    files = [cfg["_config_path"], LEXICON, ACCESS_LOG]
    manual = p(cfg, "manual", mkdir=False)
    files += sorted(f for f in [*manual.glob("*.csv"), *manual.glob("*.xlsx"), *manual.glob("*.json"),
                                *manual.glob("*.b64")] if not f.name.startswith("~$"))
    return [Path(f) for f in files if Path(f).exists()]


def freeze(cfg, allow_open_review: bool, descriptive: bool = False) -> int:
    problems, notes = preconditions(cfg, allow_open_review, descriptive)
    if problems:
        print("NOT FROZEN - pre-analysis checks incomplete:\n  - " + "\n  - ".join(problems))
        return 1
    path = Path(cfg["_config_path"])
    text = path.read_text(encoding="utf-8")
    if re.search(r'^\s*status:\s*"frozen"', text, flags=re.M):
        print("Already frozen; use --verify.")
        return 1
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    text, n1 = re.subn(r'^(\s*status:\s*)"draft"', r'\1"frozen"', text, count=1, flags=re.M)
    text, n2 = re.subn(r'^(\s*frozen_at_utc:\s*)null', rf'\1"{ts}"', text, count=1, flags=re.M)
    mode = "descriptive" if descriptive else "confirmatory"
    text, n3 = re.subn(r'^(\s*analysis_mode:\s*)null', rf'\1"{mode}"', text, count=1, flags=re.M)
    if n1 != 1 or n2 != 1 or n3 != 1:
        print("Could not locate meta.status / meta.frozen_at_utc / meta.analysis_mode in prereg.yaml")
        return 1
    path.write_text(text, encoding="utf-8")
    root = cfg["_root"]
    rel = lambda f: Path(f).resolve().relative_to(root).as_posix() if Path(f).resolve().is_relative_to(root) else str(f)
    lines = ["# Freeze record", "", f"Frozen at (UTC): {ts}  ", f"Analysis mode: {mode}  ",
             f"prereg.yaml SHA-256: `{sha256(path)}`", "",
             "Any change to a file below after this point must be logged in `outputs/deviation_log.md` before the "
             "affected analysis is run. `python scripts/freeze.py --verify` checks every hash.",
             "Data viewed before the freeze are listed in `docs/DATA_ACCESS_LOG.md` (hashed below).", ""]
    if notes:
        lines += ["## Open items at freeze", "", *[f"- {n}" for n in notes], ""]
    lines += ["## Configuration and manual coding", "", "| path | sha256 |", "|---|---|"]
    lines += [f"| {rel(f)} | `{sha256(f)}` |" for f in tracked(cfg)]
    lines += ["", "## Raw inputs (from data/raw/MANIFEST.csv)", "", "| path | bytes | sha256 |", "|---|---|---|"]
    lines += [f"| {r['path']} | {r['bytes']} | `{r['sha256']}` |" for r in read_csv(p(cfg, "raw", "MANIFEST.csv"))]
    lines += ["", "## Feasibility outputs", "", "| path | sha256 |", "|---|---|"]
    lines += [f"| {rel(f)} | `{sha256(f)}` |" for f in sorted(p(cfg, "outputs", "feasibility").glob("*")) if f.is_file()]
    p(cfg, "outputs", "freeze_record.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"FROZEN at {ts} (analysis mode: {mode})\nRecord: outputs/freeze_record.md")
    return 0


def verify(cfg) -> int:
    rec = p(cfg, "outputs", "freeze_record.md")
    if not rec.exists():
        print("No freeze record found (outputs/freeze_record.md).")
        return 1
    text = rec.read_text(encoding="utf-8")
    problems = []
    m = re.search(r"prereg\.yaml SHA-256: `([0-9a-f]{64})`", text)
    if not m or m.group(1) != sha256(Path(cfg["_config_path"])):
        problems.append("config/prereg.yaml changed since freeze -> log it in outputs/deviation_log.md")
    for path, digest in re.findall(r"^\| (\S+) \| (?:\d+ \| )?`([0-9a-f]{64})` \|$", text, flags=re.M):
        if path.startswith("outputs/"):
            continue
        f = cfg["_root"] / path if not Path(path).is_absolute() else Path(path)
        if not f.exists():
            f = ROOT / path
        if not f.exists() or sha256(f) != digest:
            problems.append(f"changed or missing since freeze: {path}")
    if problems:
        print("VERIFY FAILED:\n  - " + "\n  - ".join(problems))
        return 1
    print("VERIFY OK: prereg.yaml, lexicon, access log, manual coding and raw inputs match the freeze record.")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--allow-open-review", action="store_true")
    ap.add_argument("--descriptive", action="store_true", help="stop-rule fallback: descriptive analysis only")
    a = ap.parse_args()
    c = load_config()
    sys.exit(verify(c) if a.verify else freeze(c, a.allow_open_review, a.descriptive))
