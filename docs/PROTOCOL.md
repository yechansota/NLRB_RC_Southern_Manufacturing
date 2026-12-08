# Analysis protocol, version 2.3

`config/prereg.yaml` is the machine-readable version of this document and wins if the two disagree.
Version 2.0 was written before any outcome data were analysed; version 2.1 removes Texas from the scope, also before any outcome analysis; version 2.2 adds two
measurement sensitivities for H3 (section 3.4), ties each stop rule to the step that can fix it (section 7) and sets a
minimum event count for calibration bins and a secondary rolling-origin check (section 8), and documents assisted
NAICS suggestions with a sealed blind check (section 3.1), after the data looks logged in the access log and with no outcome–predictor association computed. Version 2.3 counts a code as reviewed only with the reviewer's
initials, records blind-sample exposure, adds a second human coder (section 3.1), five sensitivities (sections 3.4 and
6), boundary-case bounds in the feasibility report (section 7), a conditional QWI check and an exclusion list; it was
written after the looks in access log entry 12, which include the author's counts of RM petitions before and after
Cemex and of draft-coded target RC petitions, again with no outcome–predictor association computed. It is frozen with `scripts/freeze.py` after the
build and feasibility stages; later changes go to `outputs/deviation_log.md` first. Every look at study data before
the freeze is logged in [`DATA_ACCESS_LOG.md`](DATA_ACCESS_LOG.md), which the freeze hashes.

## 1. Question

Within five Southeastern states (GA, AL, SC, NC, TN), are lagged county-level labor-market conditions in
motor-vehicle, aerospace and adjacent manufacturing, and prior unfair-labor-practice (ULP) charges in the same
county and industry group, associated with the number of NLRB RC (representation) petitions filed in the following
quarter?

The estimand is a **conditional association** at the county × industry-group × quarter level. No coefficient is
interpreted causally, and no output is produced for individual employers or workplaces (section 9).

## 2. Unit, scope and period

| Item | Specification |
|---|---|
| Unit | county $c$ × industry group $g$ × calendar quarter $t$ (Plan A) |
| States | GA, AL, SC, NC, TN |
| Core groups | NAICS 3361, 3362, 3363, 3364 |
| Adjacent groups | 333; 3359 (other electrical equipment and components, incl. batteries); 335R = 335 − 3359 |
| Excluded | 3365, 3369 |
| Outcome period | 2015Q1–2025Q4 |
| History window | 2013Q1 onward for all sources, so every 8-quarter window is complete in 2015Q1 |
| Fallback plans | B: county × group × year; C: state × group × quarter (section 7) |

A cell enters the panel when QCEW shows at least one private establishment in $(c, g)$ at $t-1$.

## 3. Variables

### 3.1 Outcome
$Y_{cgt}$ = RC petitions filed in quarter $t$ whose facility county is $c$ and whose employer's NAICS group is $g$,
counting only cases coded at High or Medium confidence on both NAICS and county (primary tier set).
Secondary outcomes: RC + RM; RC for new units only (add-on and self-determination petitions removed); first
petition of each 180-day campaign episode; unique employers; petitioned unit size; any RC (binary).

NLRB records carry no industry code, so the NAICS group is coded by hand from the case record and public evidence
(`docs/CODING_MANUAL.md`). A code counts as reviewed only when it carries a tier and the reviewer's initials; codes
entered without initials are drafts, which the pipeline treats as unreviewed and which block the freeze. First-pass
suggestions were drafted with the help of an AI tool (Claude, Anthropic; model Claude Opus 5.5) from case records and
public documents only, never from predictor data: batch 1 covers the 765 RC petitions of 2015–2025, batch 2 the 179
RM petitions and RC petitions of 2013–2014. They sit beside the coder's columns as evidence; the coder assigns every
code, and a suggestion never carries the High tier. Before any batch-1 suggestion was written, a 10% blind sample (76
cases, seed 20261117, equal allocation across cases with and without a manufacturing keyword signal) was drawn; its
suggestions are sealed with a SHA-256 digest until the coder has coded those cases. Agreement between the coder and
the sealed suggestions (percent agreement and Cohen's κ, weighted by $N_s/n_s$) is reported with the results, as COPE
asks for AI use in data collection (COPE, 2023). A blind case is "exposed" when another case of the same employer
showed a suggestion or a draft code before it was coded; the exposed list (49 of 76) was recorded before any blind
case was coded, and agreement is also reported, unweighted and descriptively, for the unexposed cases. Batch 2 has no
blind sample, because its coder columns already held drafts, and its suggestions were written after some of those
drafts had been seen; the blind estimate is not extended to it (manual, section 7). Petition items 4a/4b and decision
text, where available, are coding evidence (manual, section 6).

A second person codes a stratified random 10% of RC/RM cases plus every boundary case (a `decision:` flag) from the
evidence columns only, without the first coder's codes or any suggestion. Agreement between the two coders (percent
agreement and Cohen's κ on the industry group, target against not target, and High/Medium against other tiers) is
computed once, before the coders discuss disagreements, and reported with the number of codes changed afterwards
(manual, section 8). If no second coder is available before the freeze, this is reported as the main measurement
limitation.

Case 10-RC-305694, an NLRB system test record, is excluded from every table (`nlrb.exclude_cases`), which leaves 943
RC/RM cases in the extract.

### 3.2 QCEW covariates (all lagged one quarter)
Let $E^{(m)}_{cgt}$ be month-$m$ employment, $W_{cgt}$ total quarterly wages and $N_{cgt}$ establishments.

$$\bar E_{cgt}=\tfrac13\sum_{m=1}^{3}E^{(m)}_{cgt},\qquad \mathrm{AWW}_{cgt}=\frac{W_{cgt}}{13\,\bar E_{cgt}}$$

$$g^{E}_{cgt}=\ln\bar E_{cgt}-\ln\bar E_{cg,t-4},\qquad g^{W}_{cgt}=\ln\mathrm{AWW}_{cgt}-\ln\mathrm{AWW}_{cg,t-4}$$

The model uses $g^{E}_{cg,t-1}$, $g^{W}_{cg,t-1}$ and the offset $\ln N_{cg,t-1}$. Lags are built by merging on a
quarter index $q=4\cdot\text{year}+\text{quarter}-1$, never by row shifts, so a missing quarter yields a missing lag.
QCEW suppression (disclosure code `N`) makes employment and wages missing; establishment counts are always
published. For 335R, establishments are $N_{335}-N_{3359}$; employment and wages exist only when both parent and
3359 are disclosed.

### 3.3 Prices and real wages

$$\mathrm{CPI}_t=\tfrac13\sum_{m\in t}\mathrm{CPI}_m,\qquad \pi_t=\ln\mathrm{CPI}_t-\ln\mathrm{CPI}_{t-4},\qquad r_{cgt}=g^{W}_{cgt}-\pi_t$$

**Original (v1.0) vs verified (v2.0).** Version 1.0 treated national-CPI real wage growth as a predictor distinct
from nominal wage growth. With year-quarter fixed effects $\delta_t$ and one national deflator, the two are the
same model:

$$\beta\,r_{cgt}+\delta_t=\beta\,g^{W}_{cgt}+\underbrace{(\delta_t-\beta\,\pi_t)}_{\tilde\delta_t}$$

so $\hat\beta$ is numerically identical (models A and B; the pipeline checks $|\hat\beta_A-\hat\beta_B|<10^{-6}$).
Real-wage content is therefore tested only where it is identified:
- **H2a** $D_{cg,t-1}=\mathbb 1\big[(1+\Delta^{\%}\mathrm{AWW}_{cg,t-1})/(1+\Delta^{\%}\mathrm{CPI}_{t-1})-1<0\big]$, a real decline indicator;
- **H2b** the count of such declines over $t-1,\dots,t-4$ (missing unless all four are observed);
- a sensitivity with Census-division CPI, which varies across states. Division indexes start in December 2017
  (base December 2017 = 100), so year-over-year division inflation exists from 2019Q1.

The ratio form $(1+g)/(1+\pi)-1$ (model B_ratio) is not an exact identity and is reported for comparison.

### 3.4 ULP history
For window $w\in\{1,4,8\}$ quarters, $\mathrm{CA}^{k}_{cg,[t-w,t-1]}$ counts CA charges against employers in the same
cell filed in the $w$ quarters **before** $t$:
- $k=$ a13: the charge alleges 8(a)(1) or 8(a)(3) and no 8(a)(5) (primary, H3);
- $k=$ a5: the charge alleges 8(a)(5) (refusal to bargain, including refusal to recognise);
- $k=$ union: the charging party is a union (sensitivity);
- $k=$ all: every CA charge (sensitivity).

One dispute can produce several CA case numbers (several charging parties, same-day filings), so two variants of
$\mathrm{CA}^{a13}$ bound the effect of duplication on H3 (sensitivities): $\mathrm{CA}^{a13,\text{any}}$, an indicator of
at least one a13 charge in the window, and $\mathrm{CA}^{a13,\text{emp}}$, the number of distinct charged employers in
the window (a charge without an employer name counts as its own employer).

Two more variants (v2.3, sensitivities). A charge filed in the quarter just before a petition may belong to the
same organising campaign, so the donut window $\mathrm{CA}^{k}_{cg,[t-4,t-2]} = \mathrm{CA}^{k}_{cg,[t-4,t-1]} -
\mathrm{CA}^{k}_{cg,[t-1,t-1]}$ drops quarter $t-1$ for $k\in\{\text{a13},\text{a5}\}$. Charges outside the county
measure regional spillover:

$$\mathrm{CA}^{a13,\text{other}}_{cgt} = \sum_{c' \in s(c),\, c' \neq c} \mathrm{CA}^{a13}_{c'g,[t-4,t-1]},$$

the a13 charges in the other counties of the same state $s(c)$ and group, added to D next to the own-county count
(county panels only). A draft version that removed the petitioned employer's own charges from the cell count was not
adopted: the petitioned employer is known only in cells with a petition, so that covariate would depend on the
outcome.

Prior RC petitions in $[t-4,t-1]$ enter only models **without** county fixed effects (a lagged outcome inside a
county-FE Poisson model violates strict exogeneity; Wooldridge 1997, 1999).

## 4. Primary model (D)

$$\mathbb E[Y_{cgt}\mid\cdot]=\exp\!\Big(\ln N_{cg,t-1}+\beta_1 g^{E}_{cg,t-1}+\beta_2 g^{W}_{cg,t-1}+\beta_3\mathrm{CA}^{a13}_{cg,[t-4,t-1]}+\beta_4\mathrm{CA}^{a5}_{cg,[t-4,t-1]}+\beta_5\mathrm{RC}_{cg,[t-4,t-1]}+\alpha_{s(c)}+\gamma_g+\delta_t\Big)$$

- Estimator: Poisson pseudo-maximum likelihood (PPML; Santos Silva & Tenreyro 2006) via `pyfixest.fepois`.
  Fixed-effect groups with only zero outcomes are dropped (separation; Correia, Guimarães & Zylkin 2020).
- Inference: cluster-robust (CRV1) by county; if fewer than 30 clusters, heteroskedasticity-robust with a flag.
- Reporting: $\hat\beta$, SE, 95% CI, IRR $=e^{\hat\beta}$ and IRR per one standard deviation $e^{\hat\beta\,\sigma_x}$
  ($\sigma_x$ from the estimation sample).
- Missing covariates: complete cases (primary); missing-indicator and state-value imputation as sensitivities.

## 5. Hypotheses and decision rule

| ID | Model | Term | Test |
|---|---|---|---|
| H1 | D | $g^{E}_{t-1}$ | two-sided $z$ |
| H2 | D | $g^{W}_{t-1}$ | two-sided $z$ |
| H2a | D with $g^W$ replaced by $D_{t-1}$ | $D_{t-1}$ | two-sided $z$ |
| H2b | D with $g^W$ replaced by the 4-quarter count | count | two-sided $z$ |
| H3 | D | $\mathrm{CA}^{a13}_{[t-4,t-1]}$ | two-sided $z$ |
| H4 | E_ca_by_group | slopes of $\mathrm{CA}^{a13}$ by group | Wald $\chi^2$ of equal slopes |

Confirmatory family: H1, H2, H3, Holm-adjusted at $\alpha=0.05$
($p^{\text{adj}}_{(i)}=\max_{j\le i}\min\{1,(m-j+1)\,p_{(j)}\}$). H2a, H2b and H4 are secondary and reported
with unadjusted $p$. H4 gives a separate slope only to groups with at least 20 events; the rest share one slope.
Wald statistic: $W=(R\hat b)^\top(R\hat VR^\top)^{-1}(R\hat b)\sim\chi^2_{k-1}$ with $R$ the $(k-1)\times k$ contrast matrix.
A non-rejection is reported as "no evidence of association at this precision", never as evidence of no association.

## 6. Model ladder and sensitivity analyses

Ladder: A (nominal growth), B (log real growth; identity check), B_ratio, C (adds ULP history), D (primary), E
(group-specific slopes for ULP history and for wage growth).

Sensitivities (each changes one element of D): unconditional negative binomial NB2 with fixed-effect dummies (never
the Hausman–Hall–Griliches conditional estimator, which is not a true fixed-effects model; Allison & Waterman 2002);
county fixed effects without prior RC; industry × year fixed effects; core × post-2023Q4 indicator; free offset
(coefficient on $\ln N_{t-1}$ estimated and tested against 1); employment exposure offset; complementary log-log for
any RC,

$$\Pr(Y_{cgt}>0)=1-\exp\!\big[-\exp(\ln N_{cg,t-1}+x^\top\beta+\text{FE})\big]\;\Leftrightarrow\;\ln[-\ln(1-p)]=\ln N_{cg,t-1}+x^\top\beta+\text{FE},$$

which is the zero probability of the Poisson model above; a two-part hurdle (cloglog zero part, zero-truncated Poisson
count part with state + group effects and a linear trend); every secondary outcome; percent growth; H2a/H2b
measures; division CPI (2019Q1+); ULP windows of 1 and 8 quarters; all-CA and union-filed CA; any-charge indicator and distinct charged employers
for $\mathrm{CA}^{a13}$; tier sets High only and
High+Medium+Low; core only, adjacent only, and dropping 3362, 333 or 3359+335R;
leave one state out; excluding 2020; pre- and post-Cemex (split at 2023Q3; *Cemex Construction Materials Pacific*,
372 NLRB No. 130, decided 25 August 2023); missing-indicator and state-imputation strategies; dropping the five
cells with the most events (sign-stability check). Added in v2.3: the donut ULP window $[t-4,t-2]$
(`S_ca_donut`); other-county a13 charges added to D (`S_ca_spillover`); employment growth split into growth and
contraction, $g^{E+}=\max(g^E,0)$ and $g^{E-}=\min(g^E,0)$, with a Wald test of equal slopes (`S_emp_asymmetry`);
RC + RM in 2023Q3–2025Q4 (`S_rc_rm_post_cemex`); and the outcome without boundary cases (`S_boundary_excl`).

**RC + RM after Cemex in the main text.** Under Cemex, an employer that receives a demand for recognition from a
union claiming majority support must recognise the union or promptly file an RM petition (Morgan Lewis, 2026), so
after 2023Q3 part of the organising activity that would earlier have led to an RC petition can appear as an RM
petition. `S_rc_rm_post_cemex` is therefore reported in the main text beside the post-Cemex RC estimate. The decision
was made after the author saw RM counts by period (access log entry 12). Cemex was Board law throughout 2023Q3–2025Q4.
The Sixth Circuit, which covers Tennessee, rejected the Cemex standard on 6 March 2026 (*Brown-Forman Corp. v. NLRB*,
Nos. 24-2107, 25-1060), and on 25 March 2026 the Board declined to overturn Cemex in *St. John's College*
(28-RM-337949); both post-date the outcome period.

**Conditional: `S_qwi_fill`.** Census QWI publish county × NAICS 4-digit employment and payroll with noise infusion
and status flags. Where the QCEW leaves $g^E_{t-1}$ or $g^W_{t-1}$ missing, the QWI value would be used: employment as
the mean of beginning-of-quarter employment (`Emp`) and end-of-quarter employment (`EmpEnd`), and the average weekly
wage as total quarterly payroll (`Payroll`) divided by 13 times that mean, private ownership (A05), only when the
status flags of the inputs are 1, 6 or 10 (U.S. Census Bureau, LEHD schema V4.3.1). The agreement of QCEW and QWI
growth on cells published by both (Pearson correlation, median absolute difference) is reported with model D on the
filled covariates. This runs only if the QWI files are obtained and the fill code is added and tested before the
freeze; otherwise it is reported as not run.

Fit diagnostics: hanging rootogram (Kleiber & Zeileis 2016),
$\hat E_k=\sum_i\Pr(Y_i=k\mid\hat\mu_i)$ against observed frequencies on the square-root scale.

## 7. Feasibility and stop rules (before the freeze)

Computed by `src/feasibility.py` from event counts and covariate distributions only.

| Rule | Threshold | If it fails |
|---|---|---|
| RC events in the panel (primary tiers) | ≥ 50 | blocks; coding-limited |
| RC cases in the period with a classified NAICS status at High/Medium | ≥ 50% | blocks; coding-limited |
| Event-weighted share of events whose cell has a missing QCEW covariate | ≤ 35% | blocks; next simplification |
| Simulated median CI ratio for IRR per SD, at a true IRR of 1.25 per SD | ≤ 2.0 | blocks; next simplification |
| Largest single-state share of events; largest single-group share | ≤ 60% each | warning |
| Groups with ≥ 20 events | ≥ 2 | H4 only: reported as not estimable |

The precision simulation fits a fixed-effects-only Poisson model to obtain baseline means $\hat\mu^0$, draws
$Y^*\sim\text{Poisson}(\hat\mu^0 e^{\sum_k \ln(1.25)\,z_k}/\kappa)$ with standardised H1–H3 covariates $z_k$ and
$\kappa$ restoring the observed total, re-estimates D 200 times, and reports the median of
$e^{2\cdot1.96\,\mathrm{SE}\,\sigma_x}$, power and coverage. No model is fitted to observed outcomes with covariates
before the freeze.

Boundary cases (v2.3, report only): next to the RC event count the report gives the count without the boundary
cases in the panel (lower bound) and the number of boundary cases coded non-target (an upper bound of the count if all
of them were target cases in the panel; their county and exposure are not checked). The stop rule applies to the
primary count; if its verdict would differ between the bounds, the main text says so.

Input check (v2.3): each primary covariate must take at least two distinct values in the model sample; otherwise the
inputs are incomplete (for example, prior CA measures are empty when no CA case can be coded to a group, which uses
the OSHA ITA files), the freeze is blocked, and the remedy is to fix the inputs and rebuild.

Each rule is tied to the step that can fix it (v2.2):
- **Next simplification** (missing covariates, precision): quarter → year (Plan B); county → state (Plan C); industry
  groups → core/adjacent; regression → descriptive only.
- **Coding-limited** (event count, classified share): aggregation cannot change either, so the remaining RC cases are
  reviewed; if a rule still fails once every RC case in the period is reviewed, the analysis is descriptive only.
- **Warning** (one state or group dominates): does not block the freeze; leave-one-state-out and group-exclusion results
  are reported in the main text.
- **H4 condition:** with fewer than two eligible groups, H4 is reported as not estimable; H1–H3 are unaffected.

Any change is logged before the panel is rebuilt.

**Descriptive analysis (v2.3, the fallback).** When a coding-limited rule fails with every RC case in the period
reviewed, `scripts/freeze.py --descriptive` freezes the protocol with `analysis_mode: descriptive`; input checks must
pass. The models stage then runs `src.descriptive` instead of the model ladder and validation, with settings in the
`descriptive` section of `config/prereg.yaml`: for the outcome period, events, cells, establishment-quarters and the
rate per 1,000 establishment-quarters, for the primary count and the count without boundary cases; events in cells
with undisclosed growth covariates; RC + RM from 2023Q3; events by year, state and industry group; and, for each H1-H3
covariate and prior RC, rates by bin (quintiles of observed values for growth, 0 / 1 / 2+ for counts, and a separate
bin for undisclosed cells), with establishment-weighted and event-weighted means. No model, test, p-value or interval
is computed, and differences between bins are not read as effects. Outputs: `outputs/descriptive/` and
`figures/fig10_descriptive_rates`.

## 8. Validation (after the freeze)

Forecastable specification: state + group + quarter-of-year fixed effects and a linear trend (year-quarter effects
cannot be projected). Train 2015–2021 → validate 2022–2023; train 2015–2023 → holdout 2024–2025, each for a
baseline (fixed effects + trend) and the covariate model. Metrics: mean Poisson deviance
$2\sum_i[y_i\ln(y_i/\hat\mu_i)-(y_i-\hat\mu_i)]/n$, MAE, calibration slope (Poisson regression of $y$ on $\ln\hat\mu$),
decile calibration bins (only when the test period has at least 50 observed events; otherwise the state × year
aggregates and the calibration slope stand in for them) and state × year aggregates. Holdout metrics are repeated without 2025Q4, because NLRB
case handling stopped during the federal shutdown of 1 October–12 November 2025. No ranking of counties or employers
is produced.

**Secondary rolling-origin check (report only).** One validate/holdout split rests on a single test period. To see
whether the baseline–covariate comparison is stable over time, each year $t\in\{2018,\dots,2023\}$ is forecast from a
fit to 2015 through $t-1$ (an expanding window; Tashman, 2000), for both models on the same cells. The 2024–2025
holdout is not used. As in the split above, parameters are out of sample but the test year's lagged covariates are
realised values, so these are conditional one-quarter-ahead forecasts, not forecasts made at the end of year $t-1$.
Per-cell scores, lower is better (Czado, Gneiting & Held, 2009):

$$d_i=2\big[y_i\ln(y_i/\hat\mu_i)-(y_i-\hat\mu_i)\big],\qquad \mathrm{LS}_i=-\ln p(y_i\mid\hat\mu_i),\qquad
\mathrm{RPS}_i=\sum_{k\ge 0}\big(F_{\hat\mu_i}(k)-\mathbf 1\{y_i\le k\}\big)^2 .$$

RPS is computed exactly as $E|X-y_i|-\tfrac12E|X-X'|$ for $X,X'\sim\text{Poisson}(\hat\mu_i)$ independent
(Gneiting & Raftery, 2007), with $E|X-X'|=2\hat\mu_i e^{-2\hat\mu_i}[I_0(2\hat\mu_i)+I_1(2\hat\mu_i)]$; a unit test
checks it against direct summation. For a fixed outcome the difference in $d_i$ between two forecasts is exactly twice
the difference in $\mathrm{LS}_i$, so deviance and log score are one piece of evidence, not two.

The improvement is $\bar\Delta=\frac1n\sum_i\big(s_i^{\text{baseline}}-s_i^{\text{covariates}}\big)$; positive means the
covariates forecast better. 95% intervals come from a pairs cluster bootstrap over counties (999 draws, seed 20261117,
percentile interval); the pooled estimate resamples counties across all test years. Cluster-based inference can be
unreliable with few (5–30) clusters (Cameron, Gelbach & Miller, 2008), so strata with fewer than 30 counties are
flagged. Strata: all cells, each state, each industry group, and cells with and without an event. The last pair is
defined by the outcome, so it only shows where a gain comes from, and no calibration slope is computed within it.
Cells without a forecast (a fixed-effect level absent from training) are counted together with their events. 2020 is
flagged, not dropped: the Board suspended all representation elections from 19 March through 3 April 2020
(NLRB, 2020a, 2020b).

The check answers a predictive question; the hypotheses in §5 answer an explanatory one (Shmueli, 2010). A coefficient
can differ from zero without improving forecasts at this grain, and the reverse. The check is never used to choose a
model, covariate, sample or hypothesis, and it does not change the decision rule in §5. Outputs:
`outputs/validation/rolling_origin_summary.csv` (improvements and intervals), `rolling_origin_metrics.csv` (scores
by model) and `figures/fig9_rolling_origin.png`.

## 9. Prohibited uses

- Estimating union support of individuals, the organizing likelihood of a specific workplace, or organizing targets.
- Screening, ranking or monitoring employees or facilities.
- Causal interpretation of any coefficient.
- Describing a petition in a selected industry as a UAW petition without petitioner evidence.

## 10. References

- Allison, P. D., & Waterman, R. P. (2002). Fixed-effects negative binomial regression models. *Sociological Methodology*, 32, 247–265. https://doi.org/10.1111/1467-9531.00117
- Correia, S., Guimarães, P., & Zylkin, T. (2020). Fast Poisson estimation with high-dimensional fixed effects. *Stata Journal*, 20(1), 95–115. https://doi.org/10.1177/1536867X20909691
- Kleiber, C., & Zeileis, A. (2016). Visualizing count data regressions using rootograms. *The American Statistician*, 70(3), 296–303. https://doi.org/10.1080/00031305.2016.1173590
- Santos Silva, J. M. C., & Tenreyro, S. (2006). The log of gravity. *Review of Economics and Statistics*, 88(4), 641–658. https://doi.org/10.1162/rest.88.4.641
- Wooldridge, J. M. (1997). Multiplicative panel data models without the strict exogeneity assumption. *Econometric Theory*, 13(5), 667–678. https://doi.org/10.1017/S0266466600006125
- Wooldridge, J. M. (1999). Distribution-free estimation of some nonlinear panel data models. *Journal of Econometrics*, 90(1), 77–97. https://doi.org/10.1016/S0304-4076(98)00033-5
- Holm, S. (1979). A simple sequentially rejective multiple test procedure. *Scandinavian Journal of Statistics*, 6(2), 65–70.
- Cameron, A. C., Gelbach, J. B., & Miller, D. L. (2008). Bootstrap-based improvements for inference with clustered errors. *Review of Economics and Statistics*, 90(3), 414–427. https://doi.org/10.1162/rest.90.3.414
- Czado, C., Gneiting, T., & Held, L. (2009). Predictive model assessment for count data. *Biometrics*, 65(4), 1254–1261. https://doi.org/10.1111/j.1541-0420.2009.01191.x
- Gneiting, T., & Raftery, A. E. (2007). Strictly proper scoring rules, prediction, and estimation. *Journal of the American Statistical Association*, 102(477), 359–378. https://doi.org/10.1198/016214506000001437
- Shmueli, G. (2010). To explain or to predict? *Statistical Science*, 25(3), 289–310. https://doi.org/10.1214/10-STS330
- Tashman, L. J. (2000). Out-of-sample tests of forecasting accuracy: an analysis and review. *International Journal of Forecasting*, 16(4), 437–450. https://ideas.repec.org/a/eee/intfor/v16y2000i4p437-450.html
- *Cemex Construction Materials Pacific, LLC*, 372 NLRB No. 130 (2023).
- *Brown-Forman Corp. v. NLRB*, Nos. 24-2107, 25-1060 (6th Cir. 6 March 2026). Summary: DLA Piper (2026, 19 March), Sixth Circuit rejects the NLRB's Cemex bargaining order standard. https://www.dlapiper.com/en/insights/publications/2026/03/sixth-circuit-rejects-the-nlrb-cemex-bargaining-order-standard
- *St. John's College*, Case 28-RM-337949 (NLRB, 25 March 2026). Summary: Duane Morris (2026, 26 March), NLRB clarifies that Cemex framework does not impose a filing deadline for RM petitions. https://blogs.duanemorris.com/laborlaw/2026/03/26/nlrb-clarifies-cemex-rule/
- Morgan Lewis (2026, April). Rethinking the 14-day rule: NLRB clarifies RM petition timing. https://www.morganlewis.com/zh-cn/pubs/2026/04/rethinking-the-14-day-rule-nlrb-clarifies-rm-petition-timing
- U.S. Census Bureau, LEHD. LEHD public use data schema V4.3.1 (QWI indicators and status flags). https://lehd.ces.census.gov/data/schema/V4.3.1/lehd_public_use_schema.html
- U.S. Bureau of Labor Statistics. 2018 CPI geographic revision: Census divisions have a base period of December 2017 = 100. https://www.bls.gov/regions/west/factsheet/2018cpigeorevision.htm
- National Labor Relations Board (2020a, 19 March). National Labor Relations Board suspends representation elections through April 3, 2020. https://www.nlrb.gov/news-outreach/news-story/national-labor-relations-board-suspends-representation-elections-through
- National Labor Relations Board (2020b, 1 April). NLRB resumes representation elections. https://www.nlrb.gov/news-outreach/news-story/nlrb-resumes-representation-elections
- National Labor Relations Board. FY 2026 case processing (shutdown 1 October–12 November 2025). https://www.nlrb.gov/news-outreach/news-story/despite-hurdles-board-and-general-counsel-report-favorable-case-processing
- COPE (Committee on Publication Ethics). (2023, 13 February). COPE position statement on AI tools. https://publicationethics.org/node/56046
