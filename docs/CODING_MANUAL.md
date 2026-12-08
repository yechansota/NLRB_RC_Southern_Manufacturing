# Coding manual: industry (NAICS) and county

NLRB case records carry no industry code and only a city for the unit. Two codings turn a case into a panel event:
the employer's NAICS group and the facility county. Each carries a confidence tier. The primary analysis uses cases
that are **High or Medium on both**; Low enters only the `S_tier_hml` sensitivity.

## 1. Confidence tiers

| Tier | NAICS group | County |
|---|---|---|
| High | Reviewer confirmed the facility's activity from a document naming the facility (petition, plant page, permit, OSHA ITA record at the same address); or a seed-file entry marked High | Census geocoder exact match on a consistent street address, or a manual override with a source |
| Medium | Exact employer-name match to an OSHA ITA establishment in the same ZIP; or reviewer coding from employer-level evidence when the employer has one line of business in the state | Geocoder non-exact match; ZIP whose land area is at least 95% in one county and agrees with the unit city; city that lies in a single county; city spanning counties where the ZIP county is one of them |
| Low | OSHA match by city or fuzzy name; keyword screen only | ZIP 50–95% in one county |
| Unclassified | No usable evidence | None of the above, or county in a different state from the case |

Automatic suggestions never produce High. Keyword suggestions are triage only: they are noisy (aircraft service
contractors, cable companies and similar names trigger aerospace or wire keywords) and stay Low unless reviewed.
Assisted suggestions (section 7) mark a document that names the facility as "High candidate"; only the coder gives
High, after opening that document.

## 2. Review sheet `data/manual/naics_review.csv`

Created by `python -m src.naics_coding`. Rows: every RC and RM case (priority 1), cases with OSHA, seed, keyword or
generic manufacturing signals (priorities 2–4), and a fixed random audit sample of 200 unflagged cases (priority 5,
seed 20261117) used to estimate how many target-industry cases the screen misses.

Fill these columns; leave the rest untouched:

| Column | Content |
|---|---|
| `naics_assigned` | 3–6 digit NAICS of the facility (not the parent company) |
| `industry_group` | one of 3361, 3362, 3363, 3364, 333, 3359, 335R, or `non-target` (blank: derived from `naics_assigned`) |
| `naics_level` | digits of evidence (3, 4, 6) |
| `naics_confidence` | High, Medium, Low or Unclassified |
| `naics_source` | the evidence, with URL or document reference |
| `naics_reviewer` | initials of the person who checked the evidence for this row. A row counts as reviewed only with a tier **and** initials; without initials it is a draft (QA S2-11) |
| `naics_review_date`, `naics_notes` | when, remarks |

Excel route for RC/RM cases: `python scripts/build_coding_workbook.py` turns `data/extracts/rc_rm/` into
`data/manual/naics_review_RC_RM.xlsx` with read-only evidence (columns A–P), the eight columns above as dropdowns or
validated inputs (Q–X), the pipeline's automatic suggestions (Y–AC: suggested group, confidence and source, OSHA
match, seed entry; evidence only, never enough for High on their own), the assisted suggestions (AD–AJ: group, NAICS,
alternative, tier, reason, sources, flags; section 7), a decision column (AK: a formula that reads `match` or
`changed` once Q, AD and the initials in V are filled), petition evidence (AL: items 4a/4b and decision text, section
6), a progress sheet that counts initialled rows only, and a QA sheet with the integrity checks run during the build
(it stops on any FAIL). Rebuild the workbook after the build stage has run with OSHA ITA data so the OSHA matches are
filled. Keep the file in `data/manual/` with a name starting `naics_review`. `src.naics_coding` merges the CSV first
and then each such workbook, oldest first; a workbook replaces earlier entries for every case it contains, so keep
one workbook there (QA S2-05 flags more than one). Entries already present, drafts included, are copied into a new
workbook when it is built.

Rules:
1. Code the establishment named in the petition or charge, not the corporate parent. Multi-plant employers are coded
   by the plant at the case address; `multi_site = 1` marks employers with addresses in more than one county.
2. Staffing agencies, logistics contractors and maintenance contractors working inside a plant are coded by their
   own activity (usually `non-target`).
3. A UAW petitioner never implies a target industry; the union affiliation is not industry evidence.
4. Re-running the script keeps every filled row and saves a timestamped backup in `data/manual/backups/`.
5. Second coder: see section 8. The blind check in section 7 compares the coder with the assisted suggestions; it
   is not agreement between two people and does not replace section 8.
6. Drafts. Codes entered without initials (copied from a suggestion, or drafted with another tool) are drafts. The
   pipeline treats them as unreviewed (the automated suggestion is used, `naics_draft = 1`) and the freeze refuses to
   run while any RC/RM row is a draft. Open the sources of each draft, confirm or change it, and only then enter
   initials and date. Do not enter initials for many rows at once. Record which tool produced the drafts, for the
   disclosure in section 7, and report how many drafts were changed on review.
7. Tiers and boundary decisions rest on the evidence for the case only. Counts in the progress sheet, such as the
   target RC tally next to the stop-rule threshold, are not a reason to raise or lower a tier or to move a boundary
   case. Boundary cases (a `decision:` flag, or `decision:` in `naics_notes`) are reported with the boundary
   sensitivity (`S_boundary_excl`) and the bounds in the feasibility report.
8. Cases in the exclusion list (`nlrb.exclude_cases` in `config/prereg.yaml`) are removed from the workbook and from
   every analysis table: 10-RC-305694, an NLRB system test record.
9. Products that sit between groups follow the NAICS index and cross-references, not the product's end market:
   aircraft seating is 336360 (group 3363), not 336413 (3364); buses assembled on a chassis of the plant's own
   manufacture are 336120 (3361), on a purchased chassis 336211 (3362); armature rewinding and motor rebuilding on a
   factory basis are 335312 (335R), otherwise 811310 (`non-target`). The NAICS on an OSHA ITA record is reported by the
   employer: it is evidence about the establishment, not a code, and it can carry the company's main line instead of
   the plant's. A match whose records mix a target and a non-target NAICS shows "conflicting NAICS" and gives no
   suggestion.

## 3. Seed file `data/manual/employer_naics_seed.csv`

For employers whose line of business is documented once and recurs across many cases:

```
employer_regex,state,naics,confidence,source,note
<regular expression on normalised employer names>,<two-letter state or blank>,<NAICS>,<High|Medium|Low>,<URL>,<note>
```

Names are normalised before matching (lower case, punctuation removed, legal suffixes such as Inc/LLC/Corp removed,
d/b/a names split into variants). The first matching row wins. Seed evidence is applied before OSHA and keyword
evidence and is shown in the review sheet.

## 4. County coding (`src/geocode.py`)

Order of methods (first that applies wins):
1. Manual override (`data/manual/county_overrides.csv`).
2. Census batch geocoder on street addresses that are consistent with the case city (same city and state, or the
   ZIP's county lies in the city's counties). Company names in front of the house number are stripped first.
3. ZIP (ZCTA) with ≥ 95% of its land area in one county and consistent with the unit city → Medium.
4. Unit city that is a Census place in exactly one county → Medium.
5. City spanning several counties where the ZIP county is one of them → Medium.
6. ZIP with 50–95% of its land in one county, consistent address → Low.
7. Otherwise Unclassified. A county outside the case state is always reset to Unclassified (`state_conflict`).

Every case keeps `county_match_method`, `county_confidence` and the candidate place counties for audit.

## 5. Other flags

| Flag | Rule |
|---|---|
| `uaw_flag` | petitioner or union charging party matches `\bUAW\b`, "United Auto(mobile) Workers" or "Automobile, Aerospace" |
| `addon_flag` | unit description mentions self-determination, Armour-Globe, an existing unit or accretion |
| `episode_id` | RC/RM/RD cases of the same employer, unit city, state and petitioner (see `petitioner` in the data dictionary) within 180 days share the first case number |
| `ca_a13` / `ca_a5` | CA charge alleging 8(a)(1) or 8(a)(3) without 8(a)(5) / alleging 8(a)(5) |
| `ca_union` | charging party is a union |
| `shutdown_window` | filed 1 October–12 November 2025 |

## 6. Petition evidence (`scripts/fetch_industry_evidence.py`)

Item 4a of the NLRB petition form gives the type of establishment ("Factory, mine, wholesaler, etc.") and item 4b
its principal product or service. A Decision and Direction of Election usually states what the employer is engaged
in. Two public sources carry these documents: Region 10's monthly "Representation Petitions" compilations on
nlrb.gov, and the docket documents linked in the extract (signed RC and RM petitions, decisions and directions of
election). The script runs where nlrb.gov is reachable (the machine that built this repository could not reach it):

```
python scripts/fetch_industry_evidence.py all          # crawl, download, extract
python scripts/build_coding_workbook.py                # column AL shows what was found
```

- PDFs are kept in `data/raw/nlrb_petitions/` (git-ignored) with a manifest of URLs and SHA-256 digests. PDFs saved
  by hand into `data/raw/nlrb_petitions/manual/` are read too.
- Petition forms list names, addresses, phone numbers and e-mail addresses of employer and union contacts. Only items
  4a/4b and the decision's sentence on the employer's business are written to `data/interim/industry_evidence.csv`;
  e-mail addresses and phone numbers are removed from parsed values, and a value that looks like a contact field is
  dropped.
- Requests are spaced (2 s by default), follow robots.txt and identify the script in the User-Agent header.
- Text comes from `pdftotext -layout` when installed, otherwise from `pypdf`; e-filed petitions may also keep form
  fields. Scanned compilations need OCR (`--ocr`, with `ocrmypdf` installed). Pages of a compilation are assigned
  to cases by the "Case No." label; listing pages with several case numbers are skipped.
- The petitioner fills in items 4a/4b, and the entries can be loose ("manufacturing", "parts"). They support High
  when they name the activity and agree with the unit description; otherwise use them as supporting evidence.

## 7. Assisted suggestions and blind check

Every RC case is coded by hand because the records carry no industry code. To speed this up, a first-pass
suggestion is placed next to the coder's columns. A suggestion is evidence, not a code: the coder checks its sources
and enters the code in Q–X.

- **Tool.** The suggestions were drafted with the help of Claude (Anthropic), model Claude Opus 5.5, from the case
  records and public sources. The coder decides every code. COPE asks authors who use AI tools in collecting or
  analysing data to disclose in the methods how the tool was used and which tool it was (COPE, 2023).
- **Scope.** Batch 1 (2026-11-24): RC petitions filed 2015–2025 in the extract, 765 cases. Batch 2 (2026-11-25): RM
  petitions of all years and RC petitions filed 2013–2014, 179 cases.
- **Evidence.** Case records (employer name, case name, unit description, city) and public documents: company and
  government pages, permits, contract notices, news reports, NAICS definitions. No predictor data (QCEW, CPI, CA
  charges) were opened while drafting. Facilities with a manufacturing or aerospace link were looked up one by one
  (101 cases in batch 1, 34 in batch 2); for the others the case record is the evidence and the suggestion is
  `non-target` at Medium or Low.
- **Batch 2 caveats.** The author wrote the 179 batch-2 drafts (marked "[미제안 초안]") by hand, with no suggestion and no
  other tool (access log entry 14). The batch-2 suggestions were written after the author's draft codes for some of
  the same cases had been seen (a pre-filled workbook and a checklist of boundary cases), so they are not independent
  of those drafts. Batch 2 has no blind sample: its coder columns already held drafts, so a sealed sample could not
  measure coding without a proposed code in view. The batch-1 blind estimate is not extended to RM or 2013–2014 cases.
- **Tiers.** As in section 1, with "High candidate" in place of High. Suggestions never carry High.
- **Fields.** `assist_group`, `assist_naics`, `assist_alt` (another code and when it would apply), `assist_tier`,
  `assist_reason`, `assist_sources`, `assist_flags`. Flags starting `decision:` mark classification boundaries left to
  the coder, for example aircraft maintenance (488190) against overhaul or rebuilding (336411), automotive parts
  classified by material (326) against motor vehicle parts (3363), motor repair (811310) against motor
  manufacturing (335312), and contractors coded by their own activity (rule 2).
- **Conflict of interest.** Establishments of the author's employer or its affiliates are suggested from public
  sources only and flagged `conflict of interest`. None occur among the 765 cases.

**Blind sample.** Before any suggestion was written, 10% of the 765 cases (76) were drawn at random with seed 20261117
(2026-11-24 20:20 UTC), 38 from cases with a manufacturing signal in the triage column (N = 169) and 38 from cases
without one (N = 596). Their suggestions are stored base64-encoded in `data/manual/assist_sealed.b64`, and the SHA-256
digest of the decoded suggestions, recorded at sealing, is kept in `data/manual/assist_blind.json`. Base64 keeps the
suggestions out of view; it is not encryption. The digest is also written into the access log (entry 11), so a later
change to the sealed file would show. `seal` refuses changed blind suggestions, and `unseal` stops if the sealed file
does not match the digest. In the workbook these cases read "sealed" in `assist_reason`.

**Exposure.** A blind case is exposed when another case of the same employer showed a suggestion or a draft code
before the blind case was coded. Same employer means the same `employer_key`, or the same first distinctive word of
the employer name (generic words and place names dropped). The rule and the list were written into
`assist_blind.json` before any blind case was coded: 49 of the 76 cases on 2026-11-25 (10:47 UTC), none added after
batch 2 (15:43 UTC). `python scripts/assist_suggestions.py exposure` adds cases if more siblings become visible, and
`unseal` records exposure once more; the list only grows. A message from the assistant on 2026-11-24 named the
suggested industry of two employers that have blind cases; both employers' blind cases are in the list.

Order of work:
1. Filter `assist_reason` to rows starting `sealed:` (siblings sit next to each other in the sort order) and code the
   76 sealed cases first: `industry_group` or `naics_confidence`, plus initials. Do not consult notes or checklists
   written with the suggestions in view.
2. Run `python scripts/assist_suggestions.py status`, then `unseal`. It checks the digest, records exposure, computes
   agreement and releases the sealed suggestions.
3. Rebuild the workbook and code the remaining cases with the suggestions in view.

**Agreement.** Percent agreement and Cohen's κ between the coder and the sealed suggestions, on the industry group
(seven groups, `non-target`, unclassified) and on target against not target, by stratum and overall. The overall
figures weight each case by its stratum's inverse sampling fraction, $w_s = N_s / n_s$:

$$\hat p_o = \frac{\sum_i w_i \, \mathbf 1[c_i = a_i]}{\sum_i w_i}, \qquad
\hat p_e = \sum_k \hat\pi^{(c)}_k \, \hat\pi^{(a)}_k, \qquad
\hat\kappa = \frac{\hat p_o - \hat p_e}{1 - \hat p_e},$$

where $c_i$ is the coder's category, $a_i$ the suggestion's, and $\hat\pi_k$ the weighted share of category $k$.
The same measures are reported, unweighted, for the unexposed cases; exposure follows employers with many cases, so
that subset is descriptive, not a random sample. Results go to `outputs/coding/blind_agreement.csv` (case rows
without coder notes, with the exposure flag, in `blind_agreement_cases.csv`).
The decision column (AK) for the other cases records agreement after the coder has seen the suggestion, so it is not
an independent measure; report it separately.

**Coding entered on 2026-12-06.** The 76 blind cases and the 867 other cases were entered by script from decision
files prepared with review helper workbooks. The blind helper labels its recommendations as research
recommendations, and its column for a row-by-row source check is empty; the author's own decisions are recorded
for 14 blind boundary cases and 16 cases of the first-priority review. The author states that Gemini was used only to
help run code; the tool that produced the helper recommendations is not recorded. Two consequences follow. Blind
agreement compares the helper's recommendations (with the author's 14 decisions) with the sealed suggestions, not
coding without any proposal. On rows outside the verification set below, the initials record the author's acceptance
of the decision files, not a row-by-row check of the sources.

**Verification of the rows that decide the outcome.** The 86 cases coded to a target group or carrying a `decision:`
flag are checked again row by row from a verification sheet that shows the current code, a suggested code with
reasons and the sources to open. `python scripts/apply_verification.py --file FILE` writes a row to the workbook only
when it is marked as checked and has a final group, tier and initials; it backs the workbook up first. With
`--accept-suggestions INITIALS`, rows not marked as checked whose suggested group differs from the current one are
written with the suggested code and the note "[suggestion accepted in bulk DATE; no row-by-row source check
recorded]"; rows whose group stays the same are left as they are. On 2026-12-07 the author accepted every suggested
group this way (7 rows change; access log entry 17). Rebuild the workbook afterwards. Decisions rest on the case
evidence only (rule 7).

**Revisions.** Sealed suggestions are never revised. Open suggestions may be revised when new evidence arrives (for
example petition items from section 6); each revision is logged in the access log.

## 8. Second human coder (`scripts/second_coder.py`)

A second person codes a sample on their own, from the same evidence as the first coder and with no proposed code in
view. This measures agreement between two people, which the blind check in section 7 does not.

- **Who.** Someone with no employment or business tie to the author's employer or to the employers in the sample,
  briefed on sections 1–7.
- **Sample** (`draw`, once): a stratified random 10% of the RC/RM cases after exclusions, with equal allocation over
  the keyword-signal strata used for the blind sample (seed 20261125), plus every case with a `decision:` flag visible
  when the sample is drawn. Stored in `data/manual/second_coder_sample.json`; never redrawn.
- **Workbook** (`build`): `data/manual/second_coder_RC_RM.xlsx` with the evidence columns, OSHA and seed matches and
  petition items. It leaves out the first coder's codes, the pipeline's suggested group and the assisted suggestions.
  The name does not start with `naics_review`, so the pipeline never reads it as coder input. The second coder does not
  open the main workbook or the first coder's notes, and may look up public documents as the first coder does.
- **Coding.** Same columns and rules; a row counts only with a tier and initials.
- **Agreement** (`agree`, once): percent agreement and Cohen's κ on the industry group, on target against not
  target, and on High/Medium against other tiers. The random part is weighted by $N_s / n_s$ as in section 7; the
  boundary census is reported unweighted. Output: `outputs/coding/second_coder_agreement.csv` and
  `second_coder_agreement_cases.csv`. Agreement is computed once, before the coders discuss; the first coder then
  resolves disagreements, writes the reason in `naics_notes`, and the number of changed codes is reported.
- **If no second coder is available before the freeze,** the README limitations say so and the measurement limitation
  is stated as the main one.

COPE (Committee on Publication Ethics). 2023. COPE position statement on AI tools, first published 13 February
2023. https://publicationethics.org/node/56046
