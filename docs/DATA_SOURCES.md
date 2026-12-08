# Data sources, download and manual fallbacks

All inputs are public. `python -m src.download --source all` fetches them; `python scripts/check_downloads.py`
checks them and writes `data/raw/MANIFEST.csv` with SHA-256 hashes. Set two environment variables first:

```bash
export CONTACT_EMAIL="you@example.org"   # sent in the User-Agent; federal sites may refuse anonymous scripted requests
export BLS_API_KEY="..."                 # optional; free BLS API v2 key (without it the v1 API is used)
```

If an automated download fails (network policy, site change), download the file by hand into the folder shown and
re-run `scripts/check_downloads.py`. File names must match the table, because the freeze record hashes them.

## 1. NLRB cases (outcome and ULP history)

| | |
|---|---|
| Primary | labordata/nlrb-data nightly SQLite build of the case pages published on nlrb.gov (tables `filing`, `participant`, `allegation`, `sought_unit`, `voting_unit`, `docket`, `filing_group`) |
| URL | https://github.com/labordata/nlrb-data/releases/download/nightly/nlrb.db.zip |
| Saved as | `data/raw/nlrb/nlrb.db.zip` |
| Command | `python -m src.download --source nlrb` |
| Fallback | NLRB case search (https://www.nlrb.gov/search/case): filter by state and case type, export CSV, save to `data/raw/nlrb/exports/*.csv`, set `nlrb.source: exports` in `config/prereg.yaml`. Exports carry fewer fields (no participant addresses), so county coding relies on place names and manual overrides. |

Known issues handled in code (`src/nlrb_cases.py`):
- The database is a third-party mirror refreshed nightly; its maintainers note that coverage starts around 2010 and
  that repeated downloads from nlrb.gov can differ slightly. The SHA-256 in the manifest pins the snapshot used.
- Many participant records store literal placeholders ("Charged Party Address City / State / Zip") in the
  structured address columns while the real address is in the free-text `address` block. Placeholders are treated
  as missing and the block is parsed.
- In RM cases the employer is the petitioner and the union an involved party; both roles are mapped.
- NLRB case handling stopped during the federal shutdown of 1 October–12 November 2025; cases in that window are
  flagged (`shutdown_window`) and 2025Q4 is flagged in the panel.
- Every run writes a 30-case spot-check sheet (`outputs/review/nlrb_spotcheck.csv`) to verify against nlrb.gov.

## 2. BLS QCEW (employment, wages, establishments)

| | |
|---|---|
| Files | quarterly CSV archive by industry, one per year 2013–2025 |
| URL pattern | `https://data.bls.gov/cew/data/files/{year}/csv/{year}_qtrly_by_industry.zip` |
| Saved as | `data/raw/qcew/{year}_qtrly_by_industry.zip` |
| Command | `python -m src.download --source qcew` |
| Alternative | Open-data CSV slices (`qcew.source: api`), one file per year × quarter × industry; BLS offers these slices only for recent years, so the archive route is the default |
| Layout | https://www.bls.gov/cew/additional-resources/open-data/csv-data-slices.htm |

Codes used: own_code 5 (private); county aggregation levels 75 (NAICS 3-digit) and 76 (4-digit); state 55 and 56;
industries 333, 335, 336, 3351–3353, 3359, 3361–3364. A disclosure code `N` means employment and wages are withheld
for confidentiality; establishment counts are still published. The archives are large because each contains every
industry and area; check free disk space first.

## 3. BLS CPI-U

| | |
|---|---|
| Series | CUUR0000SA0 (U.S.), CUUR0300SA0 (South), CUUR0350SA0 (South Atlantic), CUUR0360SA0 (East South Central); all items, not seasonally adjusted |
| API | v2 `https://api.bls.gov/publicAPI/v2/timeseries/data/` with `BLS_API_KEY` (20 years per request), else v1 (10 years per request) |
| Saved as | `data/raw/cpi/bls_cpi_{start}_{end}.json` |
| Command | `python -m src.download --source cpi` |
| Fallback | Download the series from https://data.bls.gov/ (Series Report) and save the API JSON response under the same name pattern |

Census-division indexes have a base of December 2017 = 100, so year-over-year division inflation starts in 2019Q1.
BLS did not publish October 2025 indexes for most series because of the 2025 lapse in appropriations; the API
returns a dash for that month. `src/cpi.py` averages the available months and lists every quarter with fewer than
three months.

## 4. Census geography (county coding)

| File | URL |
|---|---|
| County list 2020 | https://www2.census.gov/geo/docs/reference/codes2020/national_county2020.txt |
| Place-by-county 2020 | https://www2.census.gov/geo/docs/reference/codes2020/national_place_by_county2020.txt |
| ZCTA-to-county relationship 2020 | https://www2.census.gov/geo/docs/maps-data/data/rel2020/zcta520/tab20_zcta520_county20_natl.txt |

Saved under `data/raw/geo/` with the same names (`python -m src.download --source geo`). Street addresses that pass a
consistency check are sent to the Census batch geocoder (`geocoding.geo.census.gov`, benchmark `Public_AR_Current`,
vintage `Current_Current`) and cached in `data/interim/geocoder_cache.csv`. If the geocoder is unreachable the
pipeline continues with the ZIP and place methods (`--no-geocoder` forces this).

## 5. OSHA Injury Tracking Application (NAICS evidence, optional)

Establishment-level Form 300A summaries with name, address, ZIP and 6-digit NAICS; years 2016–2025 as listed under
`osha.urls` in `config/prereg.yaml` (source page: https://www.osha.gov/Establishment-Specific-Injury-and-Illness-Data).
Saved as `data/raw/osha/{year}_{file}`; `python -m src.download --source osha`. For RC/RM cases, missing years only
reduce Tier 3 evidence shown to the coder. CA cases are not hand-coded: their industry group comes from OSHA matches
(keyword hits alone stay Low and are not counted), so without these files the prior-charge measures for H3 are
empty. `check_downloads.py` warns and the feasibility input check blocks the freeze in that case. osha.gov may
refuse scripted requests (HTTP 403); then save the files from https://www.osha.gov/Establishment-Specific-Injury-and-Illness-Data
in a browser under the names that `check_downloads.py` lists.

## 6. What is not used

No proprietary, employer-internal or individual-level data are used. NLRB records are public case records; the
pipeline keeps case-level files out of version control by default (`.gitignore`) and publishes only cell-level and
aggregate outputs.

## Sources
- labordata/nlrb-data README: https://github.com/labordata/nlrb-data
- BLS QCEW CSV data slices (field layout, disclosure code): https://www.bls.gov/cew/additional-resources/open-data/csv-data-slices.htm
- BLS 2018 CPI geographic revision (division base December 2017 = 100): https://www.bls.gov/regions/west/factsheet/2018cpigeorevision.htm
- BLS, 2025 shutdown impact on the CPI: https://www.bls.gov/cpi/additional-resources/2025-federal-government-shutdown-impact-cpi-faq.htm
- NLRB FY 2026 case processing (shutdown dates): https://www.nlrb.gov/news-outreach/news-story/despite-hurdles-board-and-general-counsel-report-favorable-case-processing
- OSHA ITA data: https://www.osha.gov/Establishment-Specific-Injury-and-Illness-Data
