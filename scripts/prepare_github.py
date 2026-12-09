"""Assemble a clean copy of the project for publication and check it before anything is pushed.

    python scripts/prepare_github.py [--dest PATH] [--include-coding] [--force]

Copies code, configuration, documents, figures and the aggregate outputs into a new folder (default: a sibling
folder named <project>_github). Raw downloads, interim and processed data, extracts, workbook backups and the
case-level review outputs are never copied. With --include-coding the RC/RM coding workbook is copied as well and the
copy's .gitignore lets git track it; the workbook holds public NLRB case records and the coder's codes, and the freeze
record lists its digest, so readers can only check the codes against the freeze when it is published.

The checks stop the export (exit code 1) on any file from a never-publish location, any file of 50 MB or more, and
any raw download type (PDF, database, archive, parquet). Text that may need a second look (e-mail addresses outside
the synthetic test data, the names of the author's employer group outside the case records) is listed as a warning;
employer names in the public NLRB records are expected in the coding files.
"""
from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

TOP_FILES = ["README.md", "README_KR.md", "LICENSE", "CITATION.cff", ".gitignore", "requirements.txt", "pytest.ini",
             "run_pipeline.py"]
TREES = ["config", "docs", "scripts", "src", "tests"]
OUTPUT_FILES = ["outputs/freeze_record.md", "outputs/deviation_log.md"]
OUTPUT_TREES = ["outputs/audit", "outputs/coding", "outputs/descriptive", "outputs/exploratory", "outputs/feasibility",
                "outputs/figures_data"]
MANUAL_ALWAYS = ["README.md", "assist_blind.json", "assist_sealed.b64", "assist_suggestions.csv", "county_overrides.csv",
                 "employer_naics_seed.csv", "second_coder_sample.json"]
CODING_FILES = ["naics_review_RC_RM.xlsx"]
KEEP_EMPTY = ["data/raw", "data/interim", "data/processed", "data/manual", "figures", "outputs"]

NEVER = [re.compile(p) for p in (r"^data/raw/(?!README\.md$)(?!.*\.gitkeep$)", r"^data/interim/(?!\.gitkeep$)",
                                 r"^data/processed/(?!\.gitkeep$)", r"^data/extracts/", r"nlrb_petitions",
                                 r"^data/manual/backups/", r"^outputs/review/", r"(^|/)\.env$", r"\.key$",
                                 r"(^|/)__pycache__/", r"\.pyc$", r"(^|/)\.DS_Store$", r"(^|/)~\$")]
RAW_SUFFIXES = {".pdf", ".db", ".sqlite", ".zip", ".gz", ".parquet", ".7z"}
MAX_BYTES = 50 * 1024 * 1024
TEXT_SUFFIXES = {".md", ".py", ".yaml", ".yml", ".csv", ".txt", ".json", ".cff", ".ini", ""}
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
EMAIL_OK = {"you@example.org", "noreply@anthropic.com"}
REVIEW_TERMS = re.compile(r"\b(mobis|hyundai)\b", re.I)
CODING_IGNORE = re.compile(r"^data/manual/naics_review\*\.xlsx\s*$", re.M)


def collect(root: Path, include_coding: bool) -> list[Path]:
    files: list[Path] = [root / f for f in TOP_FILES if (root / f).is_file()]
    for t in TREES + OUTPUT_TREES:
        d = root / t
        if d.is_dir():
            files += [f for f in sorted(d.rglob("*")) if f.is_file()]
    files += [root / f for f in OUTPUT_FILES if (root / f).is_file()]
    files += sorted((root / "figures").glob("*.png")) if (root / "figures").is_dir() else []
    manual = MANUAL_ALWAYS + (CODING_FILES if include_coding else [])
    files += [root / "data" / "manual" / f for f in manual if (root / "data" / "manual" / f).is_file()]
    if (root / "data" / "raw" / "README.md").is_file():
        files.append(root / "data" / "raw" / "README.md")
    return [f for f in files if "__pycache__" not in f.parts and f.suffix != ".pyc" and f.name != ".DS_Store"]


def check(root: Path, files: list[Path]) -> tuple[list[str], list[str]]:
    errors, warnings = [], []
    for f in files:
        rel = f.relative_to(root).as_posix()
        if any(p.search(rel) for p in NEVER):
            errors.append(f"never-publish location: {rel}")
        if f.suffix.lower() in RAW_SUFFIXES:
            errors.append(f"raw download type: {rel}")
        if f.stat().st_size >= MAX_BYTES:
            errors.append(f"{f.stat().st_size / 1e6:.0f} MB (GitHub refuses files of 100 MB and warns at 50 MB): {rel}")
        if f.suffix.lower() in TEXT_SUFFIXES and f.stat().st_size < 5_000_000:
            text = f.read_text(encoding="utf-8", errors="ignore")
            mails = sorted({m for m in EMAIL.findall(text) if m.lower() not in EMAIL_OK})
            if mails and not rel.startswith("tests/"):
                warnings.append(f"e-mail address in {rel}: {', '.join(mails[:5])}")
            hits = len(REVIEW_TERMS.findall(text))
            if hits and not rel.startswith(("data/manual/", "outputs/coding/")) and rel != "scripts/prepare_github.py":
                warnings.append(f"'Mobis'/'Hyundai' appears {hits}x in {rel}: confirm it is public context, not company data")
    return errors, warnings


def export(root: Path, dest: Path, files: list[Path], include_coding: bool) -> None:
    for f in files:
        out = dest / f.relative_to(root)
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(f, out)
    for d in KEEP_EMPTY:
        (dest / d).mkdir(parents=True, exist_ok=True)
        if not any((dest / d).iterdir()):
            (dest / d / ".gitkeep").touch()
    if include_coding and (dest / ".gitignore").is_file():
        g = dest / ".gitignore"
        g.write_text(CODING_IGNORE.sub("", g.read_text(encoding="utf-8")), encoding="utf-8")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dest", type=Path, default=None)
    ap.add_argument("--include-coding", action="store_true")
    ap.add_argument("--force", action="store_true", help="replace an existing destination folder")
    a = ap.parse_args(argv)
    root = ROOT
    dest = (a.dest or root.parent / f"{root.name}_github").resolve()
    if dest == root or root in dest.parents:
        print(f"Destination must be outside the project folder: {dest}")
        return 1
    files = collect(root, a.include_coding)
    errors, warnings = check(root, files)
    if errors:
        print("NOT EXPORTED - fix these first:\n  - " + "\n  - ".join(errors))
        return 1
    if dest.exists():
        if not a.force:
            print(f"{dest} exists; rerun with --force to replace it.")
            return 1
        shutil.rmtree(dest)
    export(root, dest, files, a.include_coding)
    size = sum(f.stat().st_size for f in files) / 1e6
    print(f"Exported {len(files)} files ({size:.1f} MB) to {dest}")
    print("Coding workbook: " + ("included and tracked" if a.include_coding else "not included (use --include-coding)"))
    if (root / "outputs" / "freeze_record.md").is_file():
        print("Freeze record: included")
    else:
        print("WARNING: outputs/freeze_record.md not found; the export carries no freeze record")
    if warnings:
        print("Check before pushing:\n  - " + "\n  - ".join(warnings))
    return 0


if __name__ == "__main__":
    sys.exit(main())
