# Deviation log

Every change to `config/prereg.yaml`, `config/lexicon.yaml` or a file in `data/manual/` after the freeze
(`outputs/freeze_record.md`) is recorded here **before** the affected analysis is re-run.
Entries are never deleted; a reversed decision gets its own entry.

| ID | Date (UTC) | Section / file | Change | Reason | Decided before or after seeing outcome-related results? | Affected outputs |
|---|---|---|---|---|---|---|
| DL-0 | (template) | - | - | - | - | - |
| DL-1 | 2026-12-08 04:01 | src/descriptive.py; README.md, README_KR.md; tests (no file of the freeze record) | Report numbers in plain notation with thousands separators instead of scientific notation; README section 4 filled with the descriptive results; tests copy prereg.yaml as a draft so the fixture freeze tests run after the study freeze | Readability; two tests failed after the freeze because they copied the frozen config | After (descriptive results seen); presentation only: counts, bins, exposure and rates unchanged, CSV tables checked by checksum | outputs/descriptive/descriptive_report.md; figure 10 redrawn from the same data |
| DL-2 | 2026-12-08 | README.md, README_KR.md, docs/PORTFOLIO_BRIEF.md, scripts/prepare_github.py, tests (no file of the freeze record) | Status text updated to the frozen descriptive study; figure 10 shown in README section 4; publication export script with checks added | Publication | After; presentation only, no output re-run | none |

Note: DL-1 was first written at 04:01 and 04:02 UTC as two identical free-form notes (one command run twice); they are replaced by the row above.
