# data/raw

Immutable inputs. `python -m src.download --source all` fills these folders; `python scripts/check_downloads.py`
verifies them and writes `MANIFEST.csv` (path, bytes, SHA-256). Never edit a raw file: re-download instead.

| Folder | Source | File(s) |
|---|---|---|
| `nlrb/` | labordata/nlrb-data nightly SQLite mirror of nlrb.gov case pages | `nlrb.db.zip` (or `exports/*.csv` from NLRB case search, see docs/DATA_SOURCES.md) |
| `qcew/` | BLS QCEW quarterly files by industry | `{year}_qtrly_by_industry.zip`, 2013-2025 |
| `cpi/` | BLS Public Data API, CPI-U NSA (national, South, South Atlantic and East South Central divisions) | `bls_cpi_{start}_{end}.json` |
| `geo/` | Census 2020 county list, place-by-county, ZCTA-to-county relationship | three `.txt` files |
| `osha/` | OSHA ITA Form 300A establishment summaries | `{year}_*.zip` / `.csv` (optional; Tier 3 NAICS evidence) |
| `nlrb_petitions/` | nlrb.gov: Region 10 monthly "Representation Petitions" PDFs and docket petitions/decisions (`scripts/fetch_industry_evidence.py`) | `monthly/*.pdf`, `docket/*.pdf`, `manual/*.pdf` (saved by hand), `MANIFEST.csv`; petitions name contacts, so the folder stays local |
