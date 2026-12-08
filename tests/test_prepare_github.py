"""Publication export: only whitelisted files are copied, and never-publish files stop the export."""
from scripts.prepare_github import check, collect, export


def _project(root):
    for rel, text in {
        "README.md": "readme", ".gitignore": "data/raw/**\ndata/manual/naics_review*.xlsx\n", "run_pipeline.py": "",
        "src/a.py": "x = 1", "config/prereg.yaml": "status: \"frozen\"", "docs/PROTOCOL.md": "protocol",
        "outputs/freeze_record.md": "record", "outputs/descriptive/overview.csv": "measure,value\n",
        "outputs/review/case_review_log.csv": "case_number\n", "data/raw/nlrb/nlrb.db.zip": "zip",
        "data/raw/README.md": "raw", "data/manual/county_overrides.csv": "case_number\n",
        "data/manual/naics_review_RC_RM.xlsx": "xlsx", "data/manual/backups/old.xlsx": "old",
        "figures/fig10_descriptive_rates.png": "png",
    }.items():
        f = root / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text)


def test_whitelist_excludes_raw_review_backups_and_coding(tmp_path):
    root = tmp_path / "proj"
    _project(root)
    rels = {f.relative_to(root).as_posix() for f in collect(root, include_coding=False)}
    assert "outputs/descriptive/overview.csv" in rels and "figures/fig10_descriptive_rates.png" in rels
    assert "data/raw/README.md" in rels and "config/prereg.yaml" in rels
    assert not {"data/raw/nlrb/nlrb.db.zip", "outputs/review/case_review_log.csv", "data/manual/backups/old.xlsx",
                "data/manual/naics_review_RC_RM.xlsx"} & rels
    errors, _ = check(root, collect(root, include_coding=False))
    assert errors == []


def test_never_publish_files_are_errors(tmp_path):
    root = tmp_path / "proj"
    _project(root)
    bad = [root / "data/raw/nlrb/nlrb.db.zip", root / "outputs/review/case_review_log.csv"]
    errors, _ = check(root, bad)
    assert len(errors) == 3  # location twice, raw type once


def test_include_coding_tracks_the_workbook(tmp_path):
    root, dest = tmp_path / "proj", tmp_path / "out"
    _project(root)
    files = collect(root, include_coding=True)
    export(root, dest, files, include_coding=True)
    assert (dest / "data/manual/naics_review_RC_RM.xlsx").is_file()
    assert "naics_review*.xlsx" not in (dest / ".gitignore").read_text()
    assert (dest / "data/interim/.gitkeep").is_file() and not (dest / "data/raw/nlrb").exists()
