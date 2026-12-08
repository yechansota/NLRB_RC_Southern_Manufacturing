# Pre-freeze data access log

This log records every look at study data before the protocol freeze, so that readers can judge what was known when
the analysis plan was fixed. Analyses of existing data can be shaped by prior knowledge of that data (van den Akker et
al., 2021, *Meta-Psychology* 5, https://doi.org/10.15626/MP.2020.2625). Entries are appended, never edited. The file
is hashed into `outputs/freeze_record.md` by `scripts/freeze.py`; after the freeze, changes go to
`outputs/deviation_log.md`.

Times are US Eastern. "Outcome" means RC petition counts; "predictors" means QCEW employment and wage growth, CPI, and
the prior-charge measures built from CA cases.

## Status at the last entry

- Protocol v2.3, status `draft`, not frozen.
- Build on the author's computer (entry 15): NLRB snapshot of 2026-12-06, QCEW 2013–2025, CPI-U, Census geography
  files, the Census geocoder and OSHA ITA 2016–2025. The panel exists. No outcome–covariate association has been
  computed; the feasibility simulation fits simulated outcomes only.
- NAICS coding: all 943 RC/RM rows carry a code, initials and the date 2026-12-06, entered by script from decision
  files (entry 15; coding manual, section 7). For the 86 rows that decide the outcome the author accepted the suggested
  groups in bulk (entry 17); four rows were changed or re-flagged after the S2-12 review (entry 19). The blind sample
  was released on 2026-12-06. No second-coder sample has been drawn.
- Feasibility (Plan A): 40 RC events against the threshold of 50 with every RC case in the period reviewed, at most 47
  if every target case outside the panel were recovered; the protocol's fallback is descriptive analysis (entries 16,
  19 and 20). No second human coder (entry 20). Project folder: `~/Projects/NLRB_RC_Southern_Manufacturing`.
  Next step: `scripts/freeze.py --descriptive`.

## Entries

### 1. 2026-11-17, evening
- **Data:** labordata NLRB nightly snapshot `data/raw/nlrb/nlrb.db.zip`, SHA-256
  `44a59f213a70b20da1e265bcd041a17dbf5911745ad25b3f558f1bfad7247419` (latest filing 2026-11-16).
- **Computed or viewed:** case master for the states then in scope (including Texas); counts by case type and
  employer-address completeness, pooled over states and years.
- **Level:** totals by case type. **Outcome:** counts only. **Predictors:** none.

### 2. 2026-11-18, about 06:00
- **Change:** protocol v2.1. Texas removed from the scope; H5 and the Texas sensitivities dropped. Made after entry 1,
  before any predictor data existed.

### 3. 2026-11-18, about 06:30
- **Computed or viewed:** case master rebuilt for the five states. Counts by case type, 2013–2025: CA 14,882; RC 916;
  RD 155; RM 28 (README section 5). Employer records of R cases with a ZIP code 98.9%, with a street address 84.2%.
- Code-path test of county assignment and NAICS screening on real cases: county-assignment tier counts by case type
  (`outputs/review/county_coding_summary.csv`); keyword-only NAICS screen by case type
  (`outputs/review/naics_coding_summary.csv`: RC 62, RM 1, RD 3, CA 109 cases flagged "target, Low"). The keyword
  count is a rough indication of the number of target-industry RC petitions; it is not the coded outcome.
- **Level:** totals by case type; no county-level or cell-level tables. **Outcome:** counts only. **Predictors:** none.

### 4. 2026-11-18, afternoon
- **Computed or viewed:** RC/RM extract (944 cases, raw NLRB tables) and the NAICS coding workbook. Integrity checks:
  6 cases without an employer participant; 158 employer addresses outside the case state; 4 ZIP prefixes inconsistent
  with the state; election tally arithmetic consistent in 556 of 628 elections; 5 cases without a unit description;
  median unit size 26; 900 campaign episodes, 42 with more than one case; 63 cases with a keyword group, 17 of them
  with a non-target hint.
- Case-level records are read during NAICS coding by design; coders see no predictor data.
- **Change:** petitioner rule extended to the "Union/Union" role for RC/RM cases (21 cases filled; RD excluded). This
  was a data-processing correction, not an analysis choice.
- **Level:** case records and totals. **Outcome:** counts only. **Predictors:** none.

### 5. 2026-11-18, about 21:15–21:45
- **Computed or viewed:** yearly counts by case type, five states, 2013–2025. Rates before and after the *Cemex*
  decision (split at 2023-08-25), with exact conditional rate ratios: RM 5.22 [2.32, 11.91]; RC 1.23 [1.05, 1.44];
  RD 1.13 [0.74, 1.69]; CA 1.13 [1.08, 1.17]. Share of cases with a named petitioner: RC 98.4%, RM 89.3%, RD 1.9%.
- **Level:** state-pooled years. **Outcome:** yearly counts. **Predictors:** none.

### 6. 2026-11-18, about 21:50–22:00
- **Computed or viewed:**
  - Duplication of CA charges, without any link to RC cases. Same employer and same filing day: 14,882 CA cases form
    11,745 filings (32.5% of cases in multi-charge filings). Chained 30- and 90-day windows merge frequent respondents
    into clusters of several thousand cases, so chaining is unsuitable. 8(a)(1)/(3) charges: 7,369 cases, 6,784
    same-day employer filings, 4,886 employer-quarters.
  - RM share of RC + RM: 13 of 733 (1.8%) before *Cemex*, 15 of 211 (7.1%) after; Fisher exact p = 0.00025.
  - National RC and RM counts by year, all states, 2013–2025 (RM 469 before *Cemex*, 808 after).
  - Election tally diagnostics: of 72 inconsistent elections, 57 count challenged ballots in the total, 12 show
    another positive gap and 3 have option votes above the total; 5 have determinative challenges.
- **Level:** totals and employer-level CA clusters. **Outcome:** national and state-pooled counts. **Predictors:**
  CA, the source of the H3 measure, examined for duplication only.
- **Possible change:** adding CA measurement variants (any charge, distinct charged employers) as sensitivity analyses
  would be decided after this entry.

### 7. 2026-11-18, about 22:20
- **Change:** protocol v2.2 adds two H3 measurement sensitivities, `S_ca_any` and `S_ca_employers`. Decided after
  entry 6; no outcome–predictor association had been computed.

### 8. 2026-11-18, about 22:30
- **Computed or viewed:** feasibility outlook from the keyword-only NAICS screen, outcome window only: 765 RC
  petitions in 2015–2025, of which 53 are keyword-flagged as target (Low). By group: 3364 21, 333 17, 3362 8, 3363 4,
  3359 3. By state: GA 17, NC 15, AL 12, TN 5, SC 4. The screen leaves the RC petitions of the automaker elections
  cited in README section 1 unclassified, so it understates the motor-vehicle groups.
- **Level:** totals by group and by state; no county-level or cell-level tables. **Outcome:** counts only.
  **Predictors:** none.

### 9. 2026-11-18, about 23:45
- **Change:** v2.2 also ties each stop rule to the step that can fix it (event count and classified share are
  coding-limited; missing covariates and precision follow the simplification order; state and group concentration are
  warnings; the H4 group rule gates H4 only) and reports calibration bins only when a test period has at least 50
  observed events. Decided after entry 8, which showed one industry group with 20 or more keyword-flagged events. No
  outcome–predictor association had been computed.

### 10. 2026-11-24, about 05:15
- **Change:** v2.2 adds a secondary rolling-origin check: each test year 2018–2023 is forecast from all earlier years
  from 2015 (the 2024–2025 holdout is not used) and the baseline and covariate forecasts are compared with Poisson
  deviance, log score and ranked probability score, with county-cluster bootstrap intervals, overall and by state,
  industry group and event cells. Report only; it never selects a model. Decided without any new look at study data;
  the code was run on synthetic test data only. No outcome–predictor association had been computed.

### 11. 2026-11-24, about 15:20–20:35
- **Data:** the RC/RM extract of entry 4; RC petitions filed 2015–2025 (765 cases).
- **Blind sample:** drawn at 15:20 (2026-11-24 20:20:36 UTC), before any suggestion was written: 10% of the 765 cases,
  seed 20261117, 38 from the 169 cases with a manufacturing keyword signal and 38 from the 596 without. Sealed at
  20:32 (2026-11-25 01:32:51 UTC) in `data/manual/assist_sealed.b64`; SHA-256 of the decoded suggestions
  `1393a1fef3c88326b7d8a97f4e986c79681c37db132d0b7c1a5e141d8ee832f2`.
- **Computed or viewed:** case records (employer name, case name, unit description, city) of the 765 cases, read to
  draft first-pass NAICS suggestions with the help of Claude (Anthropic, Claude Opus 5.5); public documents (company
  and government pages, permits, contract notices, news, NAICS definitions; 109 distinct URLs) for 101 cases with a
  manufacturing or aerospace link. Open suggestions (689 cases) by group: non-target 643, 3364 18, 333 9, 3363 7,
  3361 6, 335R 3, 3359 1, none 2; by tier: Medium 598, Low 55, High candidate 34, Unclassified 2. These are
  suggestions, not codes; the coder has coded no case. Totals that include the 76 sealed suggestions were printed
  while the working file was built; they are not reported here or shown to the coder, so the blind check stays blind.
- Data checks found while reading: case 10-RC-305694 (Atlanta, filed 2022-10-22; the employer name reads as a software
  test entry) looks like an NLRB system test record and is flagged for exclusion from the outcome; some establishment
  addresses are a headquarters in another state (already counted in entry 4).
- **Change:** coding manual sections 6 (petition items 4a/4b from public NLRB documents) and 7 (assisted suggestions
  and the blind check); protocol section 3.1 paragraph on coding. Measurement procedure only; no model, hypothesis or
  outcome definition changed.
- **Level:** case records; totals by suggested group and tier. **Outcome:** case records and counts by suggested
  group. **Predictors:** none (no QCEW, CPI or CA data opened).

### 12. 2026-11-25, 00:32 (files received) to about 05:50
- **Received from the author:** (a) a copy of the coding workbook with draft codes in the coder columns
  (`naics_review_RC_RM_coded_v2.xlsx`): 868 of 944 rows filled, 687 of them copying the open suggestion and 179 new
  drafts for RM and 2013–2014 RC cases marked "[미제안 초안]"; no reviewer initials; review date 2026-11-24; blind
  cases left blank. The tool that produced the 179 drafts is not recorded (open item, needed for the disclosure).
  (b) A checklist listing the 38 signal-stratum blind cases (case numbers and triage signals only), boundary cases
  with draft codes and High-tier candidates; it states a count of target-group RC petitions with High/Medium draft
  codes, 39, plus 10 candidates in the blind sample, against the stop-rule threshold of 50. (c) A summary of patterns
  seen while drafting: RM petitions before and after Cemex, RC petitions by year, the share of Starbucks petitions,
  petitioned unit sizes, petitioning unions, a cluster of contractors at military bases (102 cases, 10.8%) and
  self-determination petitions (33). (d) A draft protocol revision (v2.3).
- **Computed or viewed by Claude to check (c) and the files:** from the extract: RM petitions filed before 25 August
  2023, 13, and from then through 2025, 15 (10 in 2024); RC petitions by year; Starbucks RC petitions, 52 (2022: 22,
  2023: 8, 2024: 10, 2025: 11; the summary had 54); median petitioned unit size, 25.5; petitioner names matching IAM
  107, USW 76, IBEW 65 and UAW 21 (pattern definitions differ slightly from the author's); unit descriptions naming
  self-determination or Armour-Globe, 32. The base-contractor figure was not recomputed because its location list was
  not given. Also viewed: the draft values in the workbook copy, compared with the open suggestions; employer keys and
  names of blind and other cases (for exposure); the case record and participants of 10-RC-133711 (case name Akal
  Security, Inc.; King Aerospace, Addison TX, listed as employer; unit of court security officers).
- **Findings and decisions:** (1) The drafts would have counted as reviewed codes, because the pipeline read any
  confidence tier as reviewed. Fixed before any draft entered the pipeline: a code now counts only with reviewer
  initials (`naics_coding.finalize`, `assist_suggestions.py unseal`, the freeze check, workbook QA S2-11, the decision
  formula and the progress counts). (2) Exposure: 49 of the 76 blind cases have a case of the same employer with a
  visible suggestion or draft (39 by employer key, 10 more by the first distinctive word of the name). A message from
  Claude on 2026-11-24 had also named the suggested industry of two employers with blind cases; their blind cases
  are among the 49. The rule and list were written into `assist_blind.json` at 05:47 (10:47:07 UTC), before any blind
  case was coded; agreement will be reported for all 76 and, descriptively, for the 27 unexposed cases. The author
  was asked to filter to sealed rows and not to consult the checklist while coding blind cases. (3) The tally of 39 +
  10 against 50 is an outcome count from drafts, close to a stop-rule threshold. Decision: tiers and boundary
  decisions rest on case evidence only (manual section 2, rule 7); the stop rule is unchanged and applies to the
  panel event count, not to a draft tally; a boundary sensitivity and boundary bounds are added. (4) Protocol v2.3
  adopted with changes (changelog in `config/prereg.yaml`): second human coder; `S_ca_donut`; `S_ca_spillover` rebuilt
  on other counties of the same state and group, because the draft version needed the outcome to define the
  covariate; `S_emp_asymmetry`; `S_rc_rm_post_cemex` in the main text, decided after seeing the RM counts by period;
  `S_boundary_excl` and bounds; conditional `S_qwi_fill`; exclusion list with 10-RC-305694. Limitation text added to
  both READMEs without the draft's figures that could not be checked.
- **Level:** case records; counts by year, case type, employer and union; the author's draft codes and tally.
  **Outcome:** counts by period, employer and union, and the author's draft-group tally. **Predictors:** none.

### 13. 2026-11-25, about 05:50–10:45
- **Data:** the extract of entry 4: RM petitions of all years (28) and RC petitions filed 2013–2014 (151), 179 cases.
- **Computed or viewed:** case records of the 179 cases, read to draft batch-2 suggestions with the help of Claude
  (Anthropic, Claude Opus 5.5); public documents for 34 cases with a manufacturing, aerospace or contractor link (47
  distinct URLs). Batch-2 suggestions by group: non-target 173, 3363 3, 333 2, 3361 1; by tier: Medium 161, High
  candidate 14, Low 4; 7 carry a `decision:` flag. They were written after some of the author's drafts for the same
  cases had been seen (entry 12), so they are not independent of those drafts, and batch 2 has no blind sample. The
  seal step verified that the 76 sealed rows were unchanged; open suggestions now number 868. No batch-2 case shares an
  employer with an unexposed blind case; exposure was recorded again at 10:43 (15:43:36 UTC) with none added. The
  workbook was rebuilt with 943 cases after the exclusion; the author's 867 drafts were carried over as drafts. The
  drafts were not compared with the batch-2 suggestions; the decision column shows that once rows are reviewed.
- **Change:** coding manual sections 2, 7 and 8; protocol v2.3; data dictionary. Measurement and reporting procedures
  only; no hypothesis or primary outcome definition changed.
- **Level:** case records; totals by suggested group and tier. **Outcome:** case records and counts by suggested
  group. **Predictors:** none (no QCEW, CPI or CA data opened).

### 14. 2026-11-30, 23:00
- **Author's statement:** the 179 drafts marked "[미제안 초안]" in the workbook received on 2026-11-25 (entry 12) were
  written by the author by hand, with no suggestion and no other tool. This closes the open item of entry 12 for the
  disclosure (coding manual, section 7).
- **Computed or viewed:** nothing. **Level:** none. **Outcome:** none. **Predictors:** none.

### 15. 2026-12-06, about 10:20–22:30 (author's computer; reviewed the same evening)
- **Data:** labordata NLRB nightly snapshot downloaded 2026-12-06, SHA-256
  `0d907980b3af371a6c6b81ffdfad70e248c3d9be47e9e00bf4c2e45f7eba93fb` (latest filing 2026-12-04), replacing the snapshot
  of entry 1 for the build; counts by case type in scope unchanged (CA 14,882; RC 915 after the exclusion; RD 155;
  RM 28). QCEW 2013–2025, CPI-U, the three Census files and OSHA ITA 2016–2025 (OSHA files fetched with a browser-style
  request after `src.download` received HTTP 403). The RC/RM extract has 943 cases.
- **Computed or viewed:**
  - Build and coding workbook. The workbook was built before the OSHA files were present, so it showed no OSHA
    matches (QA S2-08).
  - Blind cases coded from a decision file and released at 18:52:37 UTC. Agreement with the sealed suggestions:
    industry group 0.977 (κ 0.845) and target against not 0.983 (κ 0.876), weighted; 1.000 for the 27 unexposed cases;
    four disagreements (10-RC-313759, 15-RC-257099, 10-RC-301757, 10-RC-308565), all coded non-target.
  - The other 867 rows entered from a decision file; build; naics summary by case type and tier.
  - Feasibility, Plan A. A first run, before the OSHA files were present, stopped in the simulation because prior CA
    measures were all zero; with OSHA files: RC events in the panel 35 (threshold 50), classified share 1 (764/764),
    event-weighted missing covariate share 0.714, simulated CI ratios per SD 2.38, 2.48 and 2.25 (threshold 2.0),
    no group eligible for H4; boundary bounds reported 0 because of a reading error (entry 16).
  - Plans B and C examined by switching `panel.plan` temporarily, then restored: Plan B 35 events and missing share
    0.714; Plan C 43 events, missing share 0, CI ratios 2.43, 2.19 and 1.42.
  - Covariate distributions in the model sample (mean, SD, minimum, maximum of employment and wage growth; prior CA
    count) and the eight target RC cases outside the panel (case number, date, state, group, county and tier; seven
    without a QCEW cell at t−1 and one without a county).
  - Review of the coded workbook, its backups, the decision files and the helper workbooks (coding manual, section 7).
    Found: the provenance described there; the boundary bound error; the dependence of the prior-charge measures on the
    OSHA files; 10-RC-368383 without a county (headquarters address); notes that cite helper row numbers; High tiers that
    rest on directory pages; codes that differ for one establishment (Patrick Industries) or by department (EAS).
- **Level:** case records and codes; panel totals; covariate distributions. **Outcome:** case-level codes, event counts
  and the stop-rule tally. **Predictors:** distributions and missingness only; no association with the outcome.

### 16. 2026-12-06, about 22:30 to 2026-12-07, 01:00
- **Changes (protocol v2.3, items g and h):** input check in feasibility (each primary covariate needs two or more
  distinct values); boundary bounds read the flag from the assignment file correctly; a warning when OSHA files are
  missing; workbook QA S2-12 (reviewed code against a single-group OSHA match); descriptive path
  (`scripts/freeze.py --descriptive`, `src.descriptive`, figure 10) for the stop rule's fallback, decided after the
  feasibility results of entry 15 and before any outcome–covariate association; `scripts/apply_verification.py` for
  row-by-row verification.
- **Verification sheet:** for the 86 cases coded to a target group or carrying a `decision:` flag, suggested codes with
  reasons and sources were prepared with the help of Claude (Anthropic) from the case records, the recorded sources
  and NAICS definitions; 10 suggest a change and 9 need a check. If all suggestions were accepted, the Plan A count would
  be at most 40, still below 50.
- **Level:** case records and codes. **Outcome:** codes and counts only. **Predictors:** none.

### 17. 2026-12-07, 18:46
- **Author's decision:** after reviewing the verification sheet of entry 16, the author accepted all suggested industry
  groups. `scripts/apply_verification.py --accept-suggestions` writes the 7 rows whose group changes (10-RC-301757,
  10-RC-346721, 10-RM-347391 and 10-RC-352231 to 333; 15-RC-257099 and 10-RC-281060 to 3364; 15-RC-156607 to
  non-target) with the note that no row-by-row source check was recorded; the other 79 rows keep their codes. The
  9 rows marked "check needed" keep their codes and boundary flags; the checks they name stay open.
- **Computed or viewed:** the change on a copy of the coded workbook: target-group RC petitions filed 2015–2025 go from
  43 to 47 (all RC/RM target cases from 48 to 53). Panel events are not recomputed here.
- **Level:** case codes. **Outcome:** code counts only. **Predictors:** none.

### 18. 2026-12-07, about 19:50–20:20
- **Event:** the project folder on the author's computer could not be found after an update attempt (not in Downloads,
  not found by Spotlight or `find`); the raw data, outputs and `data/manual` files of entry 15 went with it. Backups of
  the coding workbook remained in a separate folder.
- **Reconstruction:** the blind release was re-run on the coded workbook backup with the unchanged sealed file (digest
  `1393a1fe…`). The agreement table matched the release of 2026-12-06 18:52:37 UTC exactly (industry group 0.977,
  κ 0.845; target against not 0.983, κ 0.876; 27 unexposed cases 1.000); exposure stayed at 49. `assist_blind.json`
  keeps the original release time and records the reconstruction. Raw data are downloaded again, so the NLRB snapshot
  of entry 15 is replaced by a new one, whose digest goes in the next entry.
- **Level:** blind codes and agreement only. **Outcome:** none beyond entry 15. **Predictors:** none.

### 19. 2026-12-07, about 20:55–22:20
- **Event:** the project folder of entry 15 was back at its original location (restored by the author). Its NLRB
  snapshot is the one of entry 15 (SHA-256 `0d907980b3af371a6c6b81ffdfad70e248c3d9be47e9e00bf4c2e45f7eba93fb`, checked
  against `data/raw/MANIFEST.csv`); nothing was downloaded again, so the replacement announced in entry 18 did not
  happen. Code, configuration and documents were updated from the cumulative package of entry 18 (tests passed); the
  blind file in this folder is the one of the original release.
- **Computed or viewed:**
  - The 7 group changes of entry 17 written to the coding workbook (79 rows kept); workbook rebuilt; build;
    feasibility, Plan A: RC events in the panel 39 (threshold 50), classified share 1 (764/764), event-weighted
    missing covariate share 0.667, simulated CI ratios per SD 2.33, 2.18 and 2.01 (threshold 2.0), no group eligible
    for H4; boundary bounds 25 (every boundary case removed) to 70 (county and exposure not checked); target RC cases
    in the period outside the panel: 7 without a QCEW cell at t−1 and 1 without a county. With every one of them
    recovered the count would be at most 47, so the event rule cannot pass under any aggregation plan and the
    descriptive fallback applies.
  - QA S2-12 listed four reviewed codes that differ from a single-group OSHA match (10-RC-315367, 10-RC-352152,
    10-RC-151941, 10-RC-226135). The matched OSHA records (name, reported NAICS, all NAICS on the matched records) were
    opened for these and for 10-RC-246046, and the cases were reviewed against NAICS definitions and cross-references
    with the help of Claude (Anthropic).
- **Author's decisions:**
  - 10-RC-315367 (Blue Bird): kept 336120 (3361). The OSHA record reports 336211; the buses are built on the
    company's own chassis.
  - 10-RC-226135 and 10-RC-246046 (TIMCO Aerosystems d/b/a HAECO Cabin Solutions): 336413 (3364) changed to 336360
    (3363), Medium. The NAICS 336413 cross-reference places aircraft seating in 336360; the verification sheet of
    entry 16 and the blind decision had used 336413. The OSHA record for 10-RC-226135 reports 336360. The record for
    10-RC-246046 reports 336413 and the plant also makes galleys and lavatories, so that case keeps its boundary flag.
    10-RC-246046 is a blind case; the agreement figures of entry 15 belong to the release and are not recomputed.
  - 10-RC-352152 (Environmental Air Systems): kept non-target (238220); tier lowered from High to Medium. The OSHA
    match combines a 238220 record and a 333415 record at the same ZIP.
  - 10-RC-151941 (Southwest Electric): kept non-target (811310) and flagged as a boundary case. The OSHA record
    reports 335311 and 335312; the company describes the Nashville site as a motor repair shop.
- **Change:** protocol v2.3 item (i) and coding manual rule 9. The OSHA matching rule read a match that mixes a target
  and a non-target establishment as a single target group (found with 10-RC-352152); it now treats it as a conflict.
  This changes automated groups for unreviewed CA charges and so the prior-charge measures. The feasibility figures
  above are therefore recomputed after these changes; the new figures go in the next entry, with the county of
  10-RC-368383.
- **Level:** case codes; panel totals; stop-rule tally. **Outcome:** case codes and event counts. **Predictors:**
  missingness and simulated precision only; no association with the outcome.

### 20. 2026-12-07, about 22:25–22:45
- **Event:** at about 22:25, during a build run, the project folder at `~/Downloads/NLRB_RC_Southern_Manufacturing`
  stopped being visible to the run: the second build step failed with "No module named 'src'", and the run recreated
  a folder at that path holding only `data/interim`, `outputs` and a new `results_log.txt`. That recreated folder was
  moved to `~/Projects`. A search at about 22:34 found the original folder again at the Downloads path, complete
  (code, raw data, `data/manual` with the workbook backups of 21:04, 22:14 and 22:24). The Downloads folder also held
  numbered copies ("NLRB_RC_Southern_Manufacturing 2" to "7") left by zip files opened automatically after download.
  The cause was not established. The original folder now lives at `~/Projects/NLRB_RC_Southern_Manufacturing`; the
  recreated one is kept aside as `~/Projects/_skeleton_2225`. The code of entry 19 was applied there (tests passed),
  the NLRB snapshot digest is unchanged (`0d907980…eba93fb`), and the four changed rows of entry 19 were confirmed in
  the workbook.
- **Computed or viewed:**
  - Build, coding workbook and feasibility after the changes of entry 19 (OSHA conflict rule included). QA S2-12:
    three reviewed codes differ from a single-group OSHA match (10-RC-315367, 10-RC-151941, 10-RC-246046; all kept
    after review, entry 19) and 12 matches mix target and non-target records (not compared). Feasibility, Plan A:
    39 RC events in the panel; event-weighted missing covariate share 0.615; largest group 3363 (share 0.256);
    52 boundary RC cases in the period, bounds 25 to 71; simulated CI ratios per SD 3.04, 2.91 and 1.27, with 186 of
    200 draws fitted and interval coverage 0.65, 0.59 and 0.31.
  - County of 10-RC-368383 (Navistar): the petition address is the company's headquarters in Lisle, Illinois, and
    Huntsville spans Madison, Limestone and Morgan counties. Public sources place the plant at Jetplex Industrial Park,
    Huntsville International Airport, which lies in Madison County. Override added to `data/manual/county_overrides.csv`:
    county 01089 (Madison, AL), High, with the sources.
  - Build and feasibility after the override: 40 RC events in the panel (target RC cases in the period without a
    county: 0; without a QCEW cell at t−1: 7, so at most 47 with every one recovered); event-weighted missing share
    0.600; simulated CI ratios per SD 3.35, 3.27 and 1.31, with 190 of 200 draws fitted and coverage 0.68, 0.68 and
    0.39. The coverage far below 0.95 shows that the precision simulation is not reliable at this event count; it is
    reported and was not used for any decision. The coding-limited stop rule fails with every RC case in the period
    reviewed, so the descriptive fallback applies.
- **Author's decision:** no second human coder before the freeze. Following protocol v2.3 item (c) and the coding
  manual (section 8), the README states the absence as the main limitation of the study.
- **Level:** case codes and county; panel totals; stop-rule tally. **Outcome:** event counts only. **Predictors:**
  missingness and simulated precision only; no association with the outcome.

## How to add an entry

Append a numbered entry before the freeze whenever study data are viewed or summarised. Record the date, the data and
version, what was computed or viewed, the level of aggregation, whether the outcome and/or predictors were involved,
and any change made afterwards.
