# Data dictionary

## Case master `data/interim/cases_coded.parquet` (one row per case)

| Field | Description |
|---|---|
| `case_number`, `case_type`, `case_family` | NLRB case number; RC, RM, RD or CA; R or C |
| `date_filed`, `qi`, `shutdown_window` | filing date; quarter index $4\cdot$year$+$quarter$-1$; 1 if filed during the 2025 shutdown |
| `unit_city`, `unit_state` | city and state on the case record |
| `employer_name_raw`, `employer_variants`, `employer_key` | employer as filed; normalised name variants (pipe-separated); first variant |
| `facility_street`, `facility_city`, `facility_state`, `facility_zip` | chosen employer address (closest to the unit city) |
| `n_employer_addresses`, `n_site_counties`, `multi_site` | distinct employer addresses; counties they map to; 1 if more than one |
| `petitioner`, `petitioner_role` | R cases: the union or individual listed as Petitioner; if none, the Involved Party union; if none and the case is RC or RM, the party listed as Union (in RD that party is the incumbent, so it is not used). `petitioner_role` names the role used; `petitioner` is blank when the source omits the name |
| `charging_party_type`, `charging_union` | charging party type and union name (C cases) |
| `unit_text`, `unit_employees`, `eligible_voters` | unit sought / voting unit; employees on the petition or charge; eligible voters |
| `a1`–`a5`, `refusal_to_recognize`, `n_allegations`, `allegations` | 8(a)(k) section flags and allegation text |
| `ca_a13`, `ca_a5`, `ca_union` | charge classes used for ULP history |
| `uaw_flag`, `addon_flag`, `episode_id` | see CODING_MANUAL section 5 |
| `county_fips`, `county_match_method`, `county_confidence`, `county_source`, `place_counties` | county coding result and audit trail |
| `osha_method`, `osha_score`, `osha_name`, `osha_naics`, `osha_group`, `osha_conflict` | OSHA ITA match evidence |
| `seed_group`, `seed_naics`, `seed_source` | seed-file evidence |
| `keyword_group`, `keyword_hits`, `generic_mfg`, `non_target_hint` | keyword screen |
| `industry_group`, `naics_assigned`, `naics_confidence`, `naics_source`, `naics_reviewed`, `naics_status` | final NAICS coding; status target / non_target / unclassified. `naics_reviewed = 1` needs a tier and reviewer initials |
| `naics_draft` | 1 if a code was entered without reviewer initials; the row is treated as unreviewed |
| `boundary_flag` | 1 if the case has a `decision:` flag in a released assisted suggestion or in the coder's notes (boundary sensitivity) |

## Industry evidence `data/interim/industry_evidence.csv` (one row per case document)

Written by `scripts/fetch_industry_evidence.py` (CODING_MANUAL section 6). No names, addresses, phone numbers or
e-mail addresses.

| Column | Meaning |
|---|---|
| `case_number`, `source_kind`, `document` | case; `monthly_compilation`, `docket_petition`, `docket_decision` or `manual`; document title |
| `establishment_type_4a`, `principal_product_4b` | petition items 4a and 4b as written by the petitioner |
| `employer_business` | the decision's sentence on what the employer is engaged in |
| `parse_method` | `layout`, `label`, `form_field` or `sentence`; blank if nothing was found |
| `pages`, `source_url`, `source_file`, `file_sha256`, `extracted_at` | pages used, where the PDF came from, its local copy and digest, extraction time |

Assisted suggestions (`data/manual/assist_suggestions.csv`, workbook columns AD–AJ): `assist_group`, `assist_naics`,
`assist_alt`, `assist_tier` (High candidate, Medium, Low, Unclassified), `assist_reason`, `assist_sources`,
`assist_flags`; see CODING_MANUAL section 7. They are evidence for the coder and never enter the analysis.

## QCEW master `data/interim/qcew_master.parquet` (area × group × quarter)

| Field | Description |
|---|---|
| `area_fips`, `level`, `state`, `group`, `year`, `qtr`, `qi` | county or state, industry group, period |
| `estab` | establishments (always published) |
| `emp` | mean of the three monthly employment levels (missing if suppressed) |
| `wages`, `aww` | total quarterly wages; average weekly wage $W/(13\bar E)$ |
| `disclosed`, `unknown_county` | 0 if suppressed; 1 for the "county unknown" (`xx999`) rows, which are excluded |

## Panel `data/processed/panel_county_group_quarter.parquet` (Plan A)

Suffixes: none = High+Medium tiers (primary); `_h` = High only; `_hml` = High+Medium+Low. `_l1` = value at $t-1$.

| Field | Description |
|---|---|
| `area`, `county_fips`, `state`, `group`, `core_adjacent`, `qi`, `yq`, `year`, `qtr`, `group_year` | identifiers and fixed-effect keys |
| `rc_count`, `rc_rm_count`, `rc_new`, `rc_episode`, `rc_unique_employer`, `rc_unit_emp`, `rc_single_site`, `uaw_rc_count`, `rc_any` | outcomes at $t$ |
| `rc_count_nobd` | RC count without boundary cases (`S_boundary_excl`) |
| `estab_l1`, `log_estab_l1`, `emp_l1`, `log_emp_l1`, `aww_l1`, `real_aww_l1` | levels at $t-1$ (real AWW in 2024 dollars, national CPI) |
| `emp_growth_l1`, `wage_growth_l1`, `estab_growth_l1` | log year-over-year growth at $t-1$ |
| `emp_growth_pos_l1`, `emp_growth_neg_l1` | $\max(g^E,0)$ and $\min(g^E,0)$ at $t-1$ (`S_emp_asymmetry`) |
| `emp_growth_pct_l1`, `wage_growth_pct_l1` | percent year-over-year growth at $t-1$ |
| `infl_l1`, `real_wage_growth_l1`, `real_wage_growth_ratio_l1`, `real_wage_growth_div_l1` | inflation; log real growth (national); ratio form; log real growth with division CPI (2019Q1+) |
| `real_wage_decline_l1`, `real_wage_decline_count_4q` | real decline indicator at $t-1$; count over $t-1\dots t-4$ |
| `*_state` | the same growth measures for the state × group cell (state-imputation sensitivity) |
| `prior_ca_{all,a13,a5,union}_{1,4,8}q`, `prior_rc_4q` | counts in the $w$ quarters before $t$ |
| `prior_ca_a13any_{1,4,8}q`, `prior_ca_a13emp_{1,4,8}q` | 1 if any 8(a)(1)/(3) charge in the window; number of distinct charged employers in the window (H3 sensitivities) |
| `prior_ca_a13_d24`, `prior_ca_a5_d24` | charges in $[t-4,t-2]$, the four-quarter window without quarter $t-1$ (`S_ca_donut`) |
| `prior_ca_a13_other_4q` | a13 charges in $[t-4,t-1]$ in the other counties of the same state and group (county panels; `S_ca_spillover`) |
| `disclosed_l1`, `jump_flag_l1` | QCEW disclosure at $t-1$; first-quarter establishment jump above 0.5 log points |
| `post_cemex`, `core_post`, `shutdown_q`, `trend` | indicators and linear trend |

## Model outputs `outputs/models/`

| File | Content |
|---|---|
| `model_summary.csv` | one row per specification: estimator, outcome, fixed effects, offset, sample, n, events, clusters, vcov, fit statistic, Wald test, errors, prereg status |
| `coefficients.csv` | term-level estimates, SE, $z$, $p$, CI, IRR, IRR per SD |
| `hypotheses.csv` | H1–H4 with Holm-adjusted $p$ for the confirmatory family |
| `checks.csv` | A = B identity, free-offset test, sign stability after dropping the top cells |
| `primary_fitted.parquet` | cell-level observed and fitted counts for the rootogram (no employer fields) |

## Descriptive outputs `outputs/descriptive/` (analysis_mode descriptive only)

| File | Content |
|---|---|
| `overview.csv` | events, cells, establishment-quarters and rate per 1,000 establishment-quarters per outcome; events in cells with undisclosed growth covariates; RC + RM from 2023Q3 |
| `events_by_year.csv`, `events_by_state.csv` | primary event count by year or state and industry group |
| `covariates.csv` | per covariate: cells, cells observed, events in observed cells, establishment-weighted and event-weighted means |
| `rate_by_bin.csv` | per covariate and outcome: bin (Q1–Q5, or 0 / 1 / 2+, or missing), range, cells, establishment-quarters, events, rate |
| `descriptive_report.md` | the tables above; no model, test, p-value or interval |

## Coding records `data/manual/` and `outputs/coding/`

| File | Content |
|---|---|
| `assist_blind.json` | blind sample (seed, strata, cases), sealing digest and time, release time, and `exposure`: rule text, exposed cases, history of additions |
| `assist_suggestions.csv`, `assist_sealed.b64` | open assisted suggestions; sealed blind suggestions (base64 of a CSV; SHA-256 of the decoded CSV in `assist_blind.json`) |
| `second_coder_sample.json` | second-coder sample (seed, strata with $N_s$ and $n_s$, cases with stratum and boundary flag), draw time, agreement time |
| `second_coder_RC_RM.xlsx` | second coder's workbook: evidence columns and the eight coder columns; never read as coder input |
| `outputs/coding/blind_agreement.csv`, `blind_agreement_cases.csv` | coder vs sealed suggestions, by stratum, overall (weighted) and unexposed (unweighted); case rows with the exposure flag |
| `outputs/coding/second_coder_agreement.csv`, `second_coder_agreement_cases.csv` | first vs second coder before adjudication: industry group, target vs not, High/Medium vs other; random part weighted, boundary census unweighted |
