# data/manual

Human coding inputs. All CSV, XLSX, JSON and B64 files here are hashed into `outputs/freeze_record.md` at the freeze;
later edits need a deviation-log entry first. Coding rules: `docs/CODING_MANUAL.md`.

| File | Who writes it | Purpose |
|---|---|---|
| `naics_review.csv` | pipeline creates rows; coder fills the last eight columns | NAICS group and confidence for every RC/RM case, flagged CA/RD cases and a random audit sample. Re-running `src.naics_coding` keeps coder entries and backs the sheet up to `backups/`. Not tracked by git by default. |
| `naics_review*.xlsx` | `scripts/build_coding_workbook.py` creates it; coder fills columns Q–X | Excel version of the review for RC/RM cases (dropdowns, pipeline suggestions in Y–AC, progress and QA sheets). Merged into `naics_review.csv` by `src.naics_coding`, oldest file first; a workbook replaces earlier entries for the cases it contains, so keep one. A row counts as reviewed only with a tier and initials in V; rows without initials are drafts. Contains petitioner names: not tracked by git. |
| `employer_naics_seed.csv` | coder | Documented employer-to-NAICS evidence (regex on normalised employer names, optional state, NAICS, confidence, source URL). Applied before OSHA and keyword evidence. |
| `county_overrides.csv` | coder | County FIPS for cases whose facility county was verified by hand (`case_number, county_fips, county_confidence, source, note`). |
| `assist_blind.json` | `scripts/assist_suggestions.py` (`draw`, `seal`, `exposure`, `unseal`) | Blind sample for the assisted suggestions: seed, strata sizes, case numbers, SHA-256 digest and times of sealing and release, and the exposure record (rule, exposed cases, history; it only grows). Drawn once; never redrawn. |
| `assist_sealed.b64` | `scripts/assist_suggestions.py seal` | Suggestions for the blind sample, base64-encoded until `unseal`. Do not decode by hand. |
| `assist_suggestions.csv` | `scripts/assist_suggestions.py seal` | Open first-pass suggestions shown in workbook columns AD–AJ (group, NAICS, alternative, tier, reason, sources, flags). Evidence only; company names and public sources, no personal data. |
| `second_coder_sample.json` | `scripts/second_coder.py draw` | Second-coder sample: seed, strata with $N_s$ and $n_s$, case numbers with stratum and boundary flag, draw time and agreement time. Drawn once; never redrawn. |
| `second_coder_RC_RM.xlsx` | `scripts/second_coder.py build`; second coder fills the eight coder columns | Evidence columns only (no first-coder codes, suggested group or assisted suggestions). Not named `naics_review*`, so the pipeline never reads it as coder input. Contains petitioner names: not tracked by git. |
