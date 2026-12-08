# Portfolio brief

**Project.** Labor-Market Conditions and NLRB Representation Petitions in Southern Manufacturing
**Author.** Yechan (Sean) Kim · GitHub [@yechansota](https://github.com/yechansota)
**Status.** Protocol v2.3 frozen on 2026-12-08 in descriptive mode: 40 petition events reached the panel against a
pre-specified threshold of 50, so the study reports counts and rates by covariate bin (README section 4) and no
model estimates.

## One-line summary
A pre-specified, fully scripted panel that links quarterly county labor-market statistics for auto, aerospace and
adjacent manufacturing in five Southeastern states to NLRB representation petitions, using only public data.

## The question
Are lagged county employment growth, wage growth and prior unfair-labor-practice charges in a manufacturing industry
group associated with the number of RC petitions filed in the next quarter (GA, AL, SC, NC, TN; 2015–2025)?

## What I built
| Layer | Work |
|---|---|
| Data engineering | Automated downloads from five public sources with SHA-256 manifest; NLRB case master from a 1 GB SQLite mirror; parser that recovers real addresses where the structured fields hold placeholder text |
| Record linkage | Facility county from Census geocoding, ZIP–county land shares and place–county relations, each with a method and confidence tier; employer industry from OSHA establishment matching, a documented seed file and a manual review sheet that survives re-runs |
| Measurement | QCEW suppression handled as missing data; 335R derived as 335 − 3359; lags merged by quarter index; ULP history split by NLRA section and charging party; campaign episodes |
| Statistics | Poisson PML with high-dimensional fixed effects and clustered SE; NB2, cloglog and hurdle sensitivities; Holm-adjusted confirmatory family; Wald test of heterogeneity; rootogram fit diagnostics; out-of-time validation; rolling-origin forecast check with proper scoring rules and county-cluster bootstrap |
| Research integrity | Protocol in YAML; numeric stop rules and a simulation-based precision rule before any covariate–outcome estimation; freeze with hashes; deviation log; cross-path audit; AI-assisted first-pass industry suggestions disclosed in the methods and checked against a sealed blind sample |
| Communication | Light/dark figures with CSV twins; English README with Korean review copy; prohibited-use statement (protocol §9) |

## Design decision worth explaining
The original plan treated national-CPI real wage growth as a separate predictor. With year-quarter fixed effects it
is algebraically the same model as nominal growth, $\beta(g^W-\pi_t)+\delta_t=\beta g^W+(\delta_t-\beta\pi_t)$, so the
real-wage question was moved to identified measures (real-decline indicators, division CPI) and the identity is
checked in code.

## Skills shown
Python (pandas, pyfixest, statsmodels, rapidfuzz, matplotlib), SQL on SQLite, public labor-data sources (NLRB, BLS
QCEW/CPI, Census, OSHA), count-data econometrics, pre-registration practice, reproducible pipelines with tests.

## Next steps
1. Publish the repository (`python scripts/prepare_github.py --include-coding`, then push the exported copy).
2. Post a short summary with figure 10 and the three reading constraints of README section 4.
3. A second human coder on the stratified sample and the boundary cases would address the main limitation; any
   recoding after the freeze goes to `outputs/deviation_log.md` first.
4. Possible venues: a LERA or INFORMS poster built on the frozen descriptive results.
