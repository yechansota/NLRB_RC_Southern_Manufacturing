# Labor-Market Conditions and NLRB Representation Petitions in Southern Manufacturing
## A pre-specified county × industry × quarter panel for Georgia, Alabama, South Carolina, North Carolina and Tennessee, 2015–2025

<p align="center">
  <strong>When local employment and pay in auto, aerospace and adjacent manufacturing change, do NLRB representation petitions follow in the next quarter?</strong><br>
  <em>NLRB case records · BLS QCEW · BLS CPI-U · Census geography · OSHA ITA · Poisson PML with fixed effects · pre-specified · fully scripted from public sources</em>
</p>

> **Status (December 2026).** The protocol (v2.3) was frozen on 2026-12-08 in descriptive mode
> (`outputs/freeze_record.md`): too few petition events reached the panel for the confirmatory models, so the
> pre-specified fallback applies and section 4 reports counts and rates only, with no estimate or test. Changes after
> the freeze are listed in `outputs/deviation_log.md`.

---

## 1. Motivation

**In practice.** Representation elections in the Southern auto industry drew national attention in 2024. In April,
workers at Volkswagen's Chattanooga, Tennessee plant voted 2,628 to 985 for UAW representation in an NLRB election,
the union's third attempt at the plant after narrow losses in 2014 and 2019 ([CBS News/AP](https://www.cbsnews.com/news/vw-volkswagen-uaw)).
Four weeks later, workers at Mercedes-Benz's plants in and near Vance, Alabama voted 2,642 to 2,045 against
representation ([PBS NewsHour/AP](https://www.pbs.org/newshour/amp/politics/employees-at-alabama-mercedes-plants-vote-56-percent-against-union-slowing-uaw-effort-in-south)).
In August 2023 the Board had changed the law on recognition and remedial bargaining orders in
*Cemex Construction Materials Pacific*, 372 NLRB No. 130 ([ABA summary](https://www.americanbar.org/groups/labor_law/publications/labor_employment_law_news/fall-issue-2023/the-nlrb-cemex-decision-and-its-implications/)).
Single elections are case studies. Labor-relations practitioners on every side, agencies and researchers need the
aggregate picture: across hundreds of counties and several industries, how do petition filings move with the local
labor market?

**In theory.** Classic models of union growth relate organizing to employment growth, price inflation, unemployment
and existing union density ([Ashenfelter & Pencavel, 1969](https://doi.org/10.2307/1880530)). Hirschman's
exit–voice framework ([1970](https://www.hup.harvard.edu/books/9780674276604)) predicts that when outside options
narrow, dissatisfied employees turn from leaving to voicing. The two lines point in different directions for local
employment growth (a stronger bargaining position vs. better outside options), so every test here is two-sided.
Prior charges under NLRA Section 8(a)(1) and 8(a)(3) concern employer conduct toward employees' organizing rights
([29 U.S.C. § 158](https://www.law.cornell.edu/uscode/text/29/158)); their timing relative to petitions describes
sequencing at the cell level.

**Why this design.** National series average away local conditions. QCEW publishes employment, wages and
establishments by county and 4-digit NAICS every quarter, and NLRB records give each petition's location and date.
Linking the two at county × industry × quarter, with lags and pre-specified rules, is the contribution. This project
continues the exit–voice analysis in [NLRB-EXIT-VOICE-GEO](https://github.com/yechansota/NLRB-EXIT-VOICE-GEO) at a
finer geographic and industry grain.

**Independence.** The author works in human resources for a manufacturer in the study region. This project uses only
public data, was conducted independently of any employer, and was designed so that its outputs cannot be used to
assess individual workplaces: published outputs are aggregated to county × industry group × quarter cells or coarser,
and case-level coding files are excluded from version control by default. Prohibited uses are listed in section 9 of
[`docs/PROTOCOL.md`](docs/PROTOCOL.md).

## 2. Question and hypotheses

> Are lagged county-level employment growth, wage growth and prior ULP charges in a manufacturing industry group
> associated with the number of RC petitions filed in that county and industry group in the next quarter?

| ID | Predictor (at $t-1$ or over $t-4\dots t-1$) | Role |
|---|---|---|
| H1 | Employment growth, log year over year | confirmatory |
| H2 | Average weekly wage growth, log year over year | confirmatory |
| H3 | Prior 8(a)(1)/(3) charges (no 8(a)(5)), 4 quarters | confirmatory |
| H2a / H2b | Real wage decline indicator / count of declines over 4 quarters | secondary |
| H4 | H3 slope differs across industry groups (Wald) | secondary |

Confirmatory family: Holm-adjusted at α = 0.05. Full protocol: [`docs/PROTOCOL.md`](docs/PROTOCOL.md).

## 3. Design at a glance

| | |
|---|---|
| Unit | county × industry group × quarter; outcome 2015Q1–2025Q4, history from 2013Q1 |
| Industries | core 3361, 3362, 3363, 3364; adjacent 333, 3359 (incl. batteries), 335R = 335 − 3359 |
| Outcome | RC petitions whose employer NAICS and facility county are both coded at High or Medium confidence |
| Exposure | offset $\ln N_{cg,t-1}$ (QCEW establishments, always published) |
| Primary model | PPML, state + group + year-quarter fixed effects, county-clustered SE |
| Robustness | NB2 with dummies, county FE, cloglog, hurdle, 6 alternative outcomes, tiers, states, periods, missing-data strategies (≈50 specifications) |
| Validation | out-of-time (train 2015–2021, validate 2022–2023, holdout 2024–2025), forecastable FE; secondary rolling-origin check (test years 2018–2023, holdout unused) |

$$\mathbb E[Y_{cgt}]=\exp\big(\ln N_{cg,t-1}+\beta_1 g^{E}_{cg,t-1}+\beta_2 g^{W}_{cg,t-1}+\beta_3\mathrm{CA}^{a13}_{cg,[t-4,t-1]}+\beta_4\mathrm{CA}^{a5}_{cg,[t-4,t-1]}+\beta_5\mathrm{RC}_{cg,[t-4,t-1]}+\alpha_s+\gamma_g+\delta_t\big)$$

**One correction to the original plan.** With year-quarter fixed effects and a single national deflator, log real
wage growth and log nominal wage growth give the same coefficient, because $\beta(g^W_{cgt}-\pi_t)+\delta_t=\beta g^W_{cgt}+(\delta_t-\beta\pi_t)$.
Real-wage content is therefore tested through real-decline indicators and division-level CPI, and the pipeline checks
the identity numerically.

**Pre-specification workflow.**
`data` → `build` → manual NAICS review → `feasibility` (stop rules and a precision simulation; no covariate–outcome
estimation) → **freeze** (SHA-256 of the protocol, lexicon, manual coding and every raw file) → `models` →
validation → figures → audit. Any later change is logged in `outputs/deviation_log.md` before re-running; every look
at the data before the freeze is listed in [`docs/DATA_ACCESS_LOG.md`](docs/DATA_ACCESS_LOG.md).

## 4. Results

The pre-registration was frozen on 2026-12-08 (03:51 UTC) in descriptive mode. With every RC case in the period
reviewed, 40 RC events entered the Plan A panel against the stop-rule threshold of 50, and recovering every target case
outside the panel would give at most 47. The coding-limited stop rule therefore fails and the protocol's fallback
applies: `outputs/descriptive/` holds counts, exposure and rates by covariate bin. No model, test, p-value or interval
was computed, H1–H3 were not estimated, H4 is reported as not estimable, and differences between bins are not
evidence of an effect.

**Events.** 40 RC petitions filed 2015–2025 in the target groups entered the panel (25 without boundary cases), over
53,755 county-or-state × group × quarter cells and about 235,000 establishment-quarters: 0.17 petitions per 1,000
establishment-quarters (0.11 without boundary cases). By group: machinery (333) 10, motor vehicle parts (3363) 10,
aerospace (3364) 9, motor vehicles (3361) 7, electrical equipment excluding 3359 (335R) 3, other electrical equipment
and batteries (3359) 1, bodies and trailers (3362) 0. By state: Tennessee 16, Alabama 11, North Carolina 7, South
Carolina 5, Georgia 1. From 2023Q3 the panel holds 8 RC petitions and 1 RM petition (RC + RM: 9).

![Petition rate by covariate bin: employment growth, wage growth and prior charges](figures/fig10_descriptive_rates.png)

**Reading the bins.** Three constraints govern every comparison in the descriptive tables and in figure 10:

1. *Suppressed covariates.* 24 of the 40 events fell in cells where QCEW withholds employment or wages at t−1, so the
   employment- and wage-growth quintiles rest on 16 events. The suppressed cells had a higher rate (0.25 per 1,000)
   than any observed quintile. They are not a random subset (few establishments, often one dominant employer), so the
   observed quintiles describe neither the suppressed cells nor the whole panel.
2. *Small counts.* Every observed quintile, and every bin with one or more prior charges or petitions, holds 0 to 6
   events. Cells with one or more prior 8(a)(1)/(3) charges in the four preceding quarters had higher rates (1.18 and
   1.32 per 1,000) than cells with none (0.15), from 5 events, and charges and petitions can reflect the same campaign
   (section 6). The employment-growth quintiles held 1, 5, 6, 3 and 1 events.
3. *Boundary cases and one coder.* 15 of the 40 events are boundary cases; without them 25 remain. All codes rest on
   one coder (section 6), so the counts depend on these classification decisions.

Before the freeze the pipeline wrote three figures to `figures/` (petitions by year, case assignment funnel, QCEW
suppression by group); in descriptive mode it adds one, binned descriptive rates (figure 10). Each has light and dark
versions and a CSV twin in `outputs/figures_data/`. The figures of the model path (hypothesis estimates, sensitivity
forest, rootogram, holdout calibration, forecast comparison) were not produced.

## 5. Build status: verified facts so far

From the NLRB case snapshot used in the first build (labordata nightly mirror downloaded 2026-11-17, latest filing
2026-11-16), before industry and county coding:

| Case type | Cases filed 2013–2025 in the five states |
|---|---|
| CA (charges against employers) | 14,882 |
| RC (representation petitions by employees or unions) | 916 |
| RD (decertification petitions) | 155 |
| RM (employer petitions) | 28 |

98.9% of R-case employer records carry a ZIP code and 84.2% a street address after placeholder cleaning, which is
what county coding works from. These counts change with each snapshot; the manifest hash pins the one used.
One RC record (10-RC-305694, whose employer name reads as a software test entry) looks like an NLRB system test
record and is removed by the exclusion list in `config/prereg.yaml`, which leaves 943 RC/RM cases.

## 6. Considerations

- **Measurement.** NLRB records have no industry code. Industry comes from OSHA establishment matches, a seed file of
  documented employers and manual review. A code counts only with a confidence tier and the reviewer's initials, only
  High/Medium codings enter the primary analysis, and the share left unclassified is reported. County comes from
  addresses, ZIP and place relationships, with tiers. First-pass industry suggestions were drafted with an AI tool
  (Claude, Anthropic) from case records and public documents; the author codes every case. A 10% blind sample of the
  2015–2025 RC petitions was sealed before coding. The blind cases were coded with a separate review file of
  recommendations in view, so the agreement is reported as agreement between that review and the sealed suggestions,
  for all 76 cases and for those whose employer shows no suggestion or draft code in another case, and not as coding
  done without any proposal ([coding manual](docs/CODING_MANUAL.md), section 7). The 86 cases that decide the outcome
  (target groups and boundary cases) were coded by accepting the suggested groups after a review of the verification
  sheet, without a recorded row-by-row source check.
- **Limitation: one coder.** No second human coder was used. Every industry and boundary code rests on one coder, so
  agreement between two people and its kappa are not available (protocol v2.3, item c; the procedure in section 8 of
  the manual was not run). The blind check compares that coder with the assisted suggestions and does not replace a
  second coder. This is the main limitation of the study; the boundary sensitivity and the bounds on the event count
  show how much the counts depend on the cases where a second reading matters most.
- **Boundary cases.** Some establishments sit on a classification boundary: aircraft maintenance against overhaul,
  parts classified by material against motor vehicle parts, contractors working inside plants or at military bases.
  The rules for them are fixed in the manual before coding is finished, and results are also reported without these
  cases, with bounds on the event count next to the stop rule.
- **Selection into filing.** An RC petition needs signatures from at least 30% of the unit
  ([NLRB](https://www.nlrb.gov/reports/nlrb-case-activity-reports/representation-cases/intake/representation-petitions-rc)). The outcome counts campaigns that reached a petition, not
  organising interest: campaigns that stop earlier or end in voluntary recognition are not observed. After Cemex part
  of this activity appears as RM petitions, so RC + RM for 2023Q3–2025Q4 is reported in the main text.
- **Suppression.** QCEW withholds employment and wages in small cells, which are not a random subset: they have few
  establishments, often one dominant employer. Suppressed covariates are treated as missing, the event-weighted missing
  share is a stop rule, and missing-indicator and imputation strategies are reported. A fill from Census QWI is
  specified but runs only if it is implemented and tested before the freeze.
- **Small counts.** Petitions are rare at this grain. The feasibility stage simulates precision before any estimation
  and reports it. Precision and covariate gaps are met by annual or state panels in a pre-specified order; too few
  events can only be met by more coding, and otherwise the study reports descriptives. H4 is estimated only if two
  industry groups have at least 20 events.
- **Establishment size.** The offset counts establishments, so a cell holding one large assembly plant weighs the same
  as a cell holding one small supplier. An employment offset and the petitioned unit size as the outcome are reported
  as sensitivities.
- **Interpretation.** Associations, not effects. Plant openings, expansions and layoffs move employment, wages and
  organising together, and charges and petitions can both reflect an underlying campaign; year-quarter and state
  effects absorb common shocks but not shocks to one cell. Non-rejection is not evidence of no association.
- **Explanation and prediction.** A coefficient can be significant without improving forecasts, and the reverse. A
  secondary rolling-origin check forecasts each year 2018–2023 from earlier years only and reports whether the
  covariates improve out-of-sample scores over the fixed-effects-and-trend baseline. It does not use the holdout and
  never selects a model.
- **Period effects.** The Cemex decision (August 2023), the 2024 Southern auto elections and the 2025 federal shutdown
  (NLRB case handling stopped from 1 October to 12 November 2025; [NLRB](https://www.nlrb.gov/news-outreach/news-story/despite-hurdles-board-and-general-counsel-report-favorable-case-processing))
  are handled with pre-specified splits and flags.

## 7. Reproduction

Requires Python ≥ 3.10 (tested with 3.13).

```bash
git clone https://github.com/yechansota/NLRB_RC_Southern_Manufacturing.git
cd NLRB_RC_Southern_Manufacturing
conda create -n nlrb-rc python=3.12 -y && conda activate nlrb-rc
pip install -r requirements.txt
export CONTACT_EMAIL="you@example.org"     # identifies your scripted requests to federal sites
export BLS_API_KEY="your-key"              # optional (free BLS API v2 key)

python run_pipeline.py --stage data        # download all inputs, write data/raw/MANIFEST.csv
python run_pipeline.py --stage build       # cases → county → NAICS → QCEW → CPI → panel
#   NAICS coding (docs/CODING_MANUAL.md): fill data/manual/naics_review.csv, or for RC/RM cases run
#   python scripts/extract_rc_rm.py && python scripts/build_coding_workbook.py and fill
#   data/manual/naics_review_RC_RM.xlsx (sealed blind cases first, then python scripts/assist_suggestions.py unseal;
#   petition items: python scripts/fetch_industry_evidence.py all; row-by-row verification sheet:
#   python scripts/apply_verification.py --file FILE; second coder: python scripts/second_coder.py draw,
#   build, and agree once both coders are done); then rebuild:
python run_pipeline.py --stage build
python run_pipeline.py --stage feasibility # read outputs/feasibility/feasibility_report.md
python scripts/freeze.py                   # freezes the protocol; refuses if a stop rule fails
#   (stop-rule fallback: python scripts/freeze.py --descriptive, when a coding-limited rule fails with every RC case
#   reviewed; the models stage then writes outputs/descriptive/ instead of models)
python run_pipeline.py --stage models      # models, validation, figures, audit (or the descriptive tables)
```

To publish, `python scripts/prepare_github.py --include-coding` writes a clean copy of the project next to it (code,
configuration, documents, figures, aggregate outputs and, with the flag, the RC/RM coding workbook) and refuses to
export raw downloads, interim data, workbook backups or case-level review files.

Every stage appends its console output to `results_log.txt`. To pull only the RC/RM cases and their raw NLRB
records, run `python scripts/extract_rc_rm.py` (output in `data/extracts/rc_rm/`, git-ignored). If a download is
blocked, follow the manual steps in
[`docs/DATA_SOURCES.md`](docs/DATA_SOURCES.md). Tests (`python -m pytest -q`) run the whole pipeline end to end on
synthetic inputs in the documented source layouts, including the freeze and its verification.

## 8. Repository layout

```
config/prereg.yaml        every analysis choice (single source of truth)
config/lexicon.yaml       keyword screen for NAICS triage
src/download.py           public-source downloads
src/nlrb_cases.py         case master, employer and address parsing, charge sections, campaign episodes
src/geocode.py            county assignment with method and confidence
src/naics_coding.py       OSHA ITA matching, seed file, keyword screen, review sheet merge
src/assist.py             assisted suggestions: blind sample, sealing, exposure, coder agreement
src/second_coder.py       second human coder: sample, evidence-only workbook, agreement before adjudication
src/petition_evidence.py  petition items 4a/4b and decision text from public NLRB documents
src/qcew.py, src/cpi.py   economic masters (suppression, 335R, quarterly CPI)
src/panel.py              panel construction (Plans A/B/C), lags by quarter index, prior windows
src/feasibility.py        stop rules, precision simulation, outcome-free descriptives
src/models.py             ladder, primary, hypotheses (Holm), 41 sensitivity specifications
src/validation.py         out-of-time validation, rolling-origin check
src/figures.py            figures (light/dark) with CSV twins
src/audit.py              independent recomputation checks
scripts/                  download check + manifest, freeze/verify, RC/RM raw extract, coding workbook,
                          assisted suggestions (draw/seal/exposure/unseal), second coder, petition evidence fetch,
                          verification sheet, publication export
docs/                     protocol, data sources, coding manual, data dictionary, portfolio brief
data/manual/              human coding inputs (review sheet, seed file, county overrides)
tests/                    unit tests and end-to-end fixture run
```

## 9. Sources

- CBS News/AP (2024). Volkswagen workers vote for union in Tennessee. https://www.cbsnews.com/news/vw-volkswagen-uaw
- PBS NewsHour/AP (2024). Employees at Alabama Mercedes plants vote 56 percent against union. https://www.pbs.org/newshour/amp/politics/employees-at-alabama-mercedes-plants-vote-56-percent-against-union-slowing-uaw-effort-in-south
- Ball, N. K. (2023). The NLRB's *Cemex* decision and its implications. ABA Labor & Employment Law News. https://www.americanbar.org/groups/labor_law/publications/labor_employment_law_news/fall-issue-2023/the-nlrb-cemex-decision-and-its-implications/
- Ashenfelter, O., & Pencavel, J. H. (1969). American trade union growth: 1900–1960. *Quarterly Journal of Economics*, 83(3), 434–448. https://doi.org/10.2307/1880530
- Hirschman, A. O. (1970). *Exit, Voice, and Loyalty*. Harvard University Press. https://www.hup.harvard.edu/books/9780674276604
- 29 U.S.C. § 158, Unfair labor practices. https://www.law.cornell.edu/uscode/text/29/158
- Santos Silva, J. M. C., & Tenreyro, S. (2006). The log of gravity. *Review of Economics and Statistics*, 88(4), 641–658. https://doi.org/10.1162/rest.88.4.641
- Wooldridge, J. M. (1999). Distribution-free estimation of some nonlinear panel data models. *Journal of Econometrics*, 90(1), 77–97. https://doi.org/10.1016/S0304-4076(98)00033-5
- Allison, P. D., & Waterman, R. P. (2002). Fixed-effects negative binomial regression models. *Sociological Methodology*, 32, 247–265. https://doi.org/10.1111/1467-9531.00117
- Kleiber, C., & Zeileis, A. (2016). Visualizing count data regressions using rootograms. *The American Statistician*, 70(3), 296–303. https://doi.org/10.1080/00031305.2016.1173590
- Czado, C., Gneiting, T., & Held, L. (2009). Predictive model assessment for count data. *Biometrics*, 65(4), 1254–1261. https://doi.org/10.1111/j.1541-0420.2009.01191.x
- Shmueli, G. (2010). To explain or to predict? *Statistical Science*, 25(3), 289–310. https://doi.org/10.1214/10-STS330
- Tashman, L. J. (2000). Out-of-sample tests of forecasting accuracy: an analysis and review. *International Journal of Forecasting*, 16(4), 437–450. https://ideas.repec.org/a/eee/intfor/v16y2000i4p437-450.html
- BLS QCEW open data layout and disclosure code: https://www.bls.gov/cew/additional-resources/open-data/csv-data-slices.htm
- BLS, 2018 CPI geographic revision (division indexes, December 2017 = 100): https://www.bls.gov/regions/west/factsheet/2018cpigeorevision.htm
- BLS, 2025 shutdown impact on the CPI: https://www.bls.gov/cpi/additional-resources/2025-federal-government-shutdown-impact-cpi-faq.htm
- NLRB (2026). FY 2026 case processing report. https://www.nlrb.gov/news-outreach/news-story/despite-hurdles-board-and-general-counsel-report-favorable-case-processing
- labordata/nlrb-data: https://github.com/labordata/nlrb-data
- OSHA Injury Tracking Application data: https://www.osha.gov/Establishment-Specific-Injury-and-Illness-Data

## Author
**Yechan (Sean) Kim** · [GitHub @yechansota](https://github.com/yechansota) · Related: [NLRB-EXIT-VOICE-GEO](https://github.com/yechansota/NLRB-EXIT-VOICE-GEO)
