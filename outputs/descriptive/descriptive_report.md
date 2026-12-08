# Descriptive results

Prereg status: frozen · analysis mode: descriptive  
Stop-rule fallback (protocol section 7): counts, exposure and rates only. No model, test, p-value or interval is computed, and differences between bins are not evidence of an effect.

## overview

| measure | value |
|---|---|
| rc_count: events | 40 |
| rc_count: events in cells with missing growth covariates | 24 |
| rc_count_nobd: events | 25 |
| rc_count_nobd: events in cells with missing growth covariates | 18 |
| cells (county or state x group x period) | 53,755 |
| establishment-quarters (sum of establishments at t-1) | 235,364 |
| rc_count: petitions per 1,000 establishment-quarters | 0.1699 |
| rc_count_nobd: petitions per 1,000 establishment-quarters | 0.1062 |
| rc_rm_count: events from 2023Q3 | 9 |
| rc_count: events from 2023Q3 | 8 |

## events_by_year

| year | 333 | 3359 | 335R | 3361 | 3362 | 3363 | 3364 |
|---|---|---|---|---|---|---|---|
| 2015 | 1 | 0 | 1 | 1 | 0 | 3 | 2 |
| 2016 | 1 | 0 | 2 | 0 | 0 | 1 | 0 |
| 2017 | 0 | 0 | 0 | 0 | 0 | 1 | 1 |
| 2018 | 0 | 0 | 0 | 1 | 0 | 1 | 1 |
| 2019 | 0 | 0 | 0 | 2 | 0 | 1 | 0 |
| 2020 | 0 | 0 | 0 | 0 | 0 | 1 | 1 |
| 2021 | 0 | 0 | 0 | 1 | 0 | 1 | 0 |
| 2022 | 2 | 0 | 0 | 0 | 0 | 1 | 3 |
| 2023 | 1 | 0 | 0 | 0 | 0 | 0 | 1 |
| 2024 | 3 | 1 | 0 | 2 | 0 | 0 | 0 |
| 2025 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |

## events_by_state

| state | 333 | 3359 | 335R | 3361 | 3362 | 3363 | 3364 |
|---|---|---|---|---|---|---|---|
| AL | 1 | 0 | 0 | 1 | 0 | 3 | 6 |
| GA | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| NC | 4 | 0 | 0 | 1 | 0 | 2 | 0 |
| SC | 0 | 0 | 0 | 0 | 0 | 2 | 3 |
| TN | 4 | 1 | 3 | 5 | 0 | 3 | 0 |

## covariates

| covariate | cells | cells_observed | events | events_in_observed_cells | establishment_weighted_mean | event_weighted_mean |
|---|---|---|---|---|---|---|
| emp_growth_l1 | 53,755 | 10,502 | 40 | 16 | 0.01741 | -0.01433 |
| wage_growth_l1 | 53,755 | 10,502 | 40 | 16 | 0.03348 | 0.004777 |
| prior_ca_a13_4q | 53,755 | 53,755 | 40 | 40 | 0.04008 | 0.25 |
| prior_ca_a5_4q | 53,755 | 53,755 | 40 | 40 | 0.0249 | 0.075 |
| prior_rc_4q | 53,755 | 53,755 | 40 | 40 | 0.01044 | 0.05 |

## rate_by_bin

| covariate | outcome | bin | x_min | x_max | cells | establishment_quarters | events | rate_per_1000 |
|---|---|---|---|---|---|---|---|---|
| emp_growth_l1 | rc_count | Q1 | -2.504 | -0.08516 | 2,101 | 22,399 | 1 | 0.04464 |
| emp_growth_l1 | rc_count | Q2 | -0.08516 | -0.01339 | 2,100 | 27,934 | 5 | 0.179 |
| emp_growth_l1 | rc_count | Q3 | -0.01336 | 0.03646 | 2,100 | 32,539 | 6 | 0.1844 |
| emp_growth_l1 | rc_count | Q4 | 0.03646 | 0.1084 | 2,100 | 31,085 | 3 | 0.09651 |
| emp_growth_l1 | rc_count | Q5 | 0.1085 | 2.697 | 2,101 | 23,675 | 1 | 0.04224 |
| emp_growth_l1 | rc_count | missing |  |  | 43,253 | 97,732 | 24 | 0.2456 |
| emp_growth_l1 | rc_count_nobd | Q1 | -2.504 | -0.08516 | 2,101 | 22,399 | 0 | 0 |
| emp_growth_l1 | rc_count_nobd | Q2 | -0.08516 | -0.01339 | 2,100 | 27,934 | 3 | 0.1074 |
| emp_growth_l1 | rc_count_nobd | Q3 | -0.01336 | 0.03646 | 2,100 | 32,539 | 3 | 0.0922 |
| emp_growth_l1 | rc_count_nobd | Q4 | 0.03646 | 0.1084 | 2,100 | 31,085 | 1 | 0.03217 |
| emp_growth_l1 | rc_count_nobd | Q5 | 0.1085 | 2.697 | 2,101 | 23,675 | 0 | 0 |
| emp_growth_l1 | rc_count_nobd | missing |  |  | 43,253 | 97,732 | 18 | 0.1842 |
| wage_growth_l1 | rc_count | Q1 | -2.83 | -0.04269 | 2,101 | 23,402 | 3 | 0.1282 |
| wage_growth_l1 | rc_count | Q2 | -0.04264 | 0.01068 | 2,100 | 30,334 | 5 | 0.1648 |
| wage_growth_l1 | rc_count | Q3 | 0.01074 | 0.05238 | 2,100 | 30,960 | 3 | 0.0969 |
| wage_growth_l1 | rc_count | Q4 | 0.05239 | 0.1097 | 2,100 | 29,068 | 4 | 0.1376 |
| wage_growth_l1 | rc_count | Q5 | 0.1098 | 1.635 | 2,101 | 23,868 | 1 | 0.0419 |
| wage_growth_l1 | rc_count | missing |  |  | 43,253 | 97,732 | 24 | 0.2456 |
| wage_growth_l1 | rc_count_nobd | Q1 | -2.83 | -0.04269 | 2,101 | 23,402 | 2 | 0.08546 |
| wage_growth_l1 | rc_count_nobd | Q2 | -0.04264 | 0.01068 | 2,100 | 30,334 | 2 | 0.06593 |
| wage_growth_l1 | rc_count_nobd | Q3 | 0.01074 | 0.05238 | 2,100 | 30,960 | 0 | 0 |
| wage_growth_l1 | rc_count_nobd | Q4 | 0.05239 | 0.1097 | 2,100 | 29,068 | 3 | 0.1032 |
| wage_growth_l1 | rc_count_nobd | Q5 | 0.1098 | 1.635 | 2,101 | 23,868 | 0 | 0 |
| wage_growth_l1 | rc_count_nobd | missing |  |  | 43,253 | 97,732 | 18 | 0.1842 |
| prior_ca_a13_4q | rc_count | 0 | 0 | 0 | 53,410 | 231,309 | 35 | 0.1513 |
| prior_ca_a13_4q | rc_count | 1 | 1 | 1 | 237 | 2,543 | 3 | 1.18 |
| prior_ca_a13_4q | rc_count | 2+ | 2 | 12 | 108 | 1,512 | 2 | 1.323 |
| prior_ca_a13_4q | rc_count_nobd | 0 | 0 | 0 | 53,410 | 231,309 | 22 | 0.09511 |
| prior_ca_a13_4q | rc_count_nobd | 1 | 1 | 1 | 237 | 2,543 | 1 | 0.3932 |
| prior_ca_a13_4q | rc_count_nobd | 2+ | 2 | 12 | 108 | 1,512 | 2 | 1.323 |
| prior_ca_a5_4q | rc_count | 0 | 0 | 0 | 53,484 | 232,011 | 39 | 0.1681 |
| prior_ca_a5_4q | rc_count | 1 | 1 | 1 | 137 | 1,751 | 0 | 0 |
| prior_ca_a5_4q | rc_count | 2+ | 2 | 6 | 134 | 1,602 | 1 | 0.6242 |
| prior_ca_a5_4q | rc_count_nobd | 0 | 0 | 0 | 53,484 | 232,011 | 24 | 0.1034 |
| prior_ca_a5_4q | rc_count_nobd | 1 | 1 | 1 | 137 | 1,751 | 0 | 0 |
| prior_ca_a5_4q | rc_count_nobd | 2+ | 2 | 6 | 134 | 1,602 | 1 | 0.6242 |
| prior_rc_4q | rc_count | 0 | 0 | 0 | 53,613 | 233,092 | 38 | 0.163 |
| prior_rc_4q | rc_count | 1 | 1 | 1 | 127 | 2,087 | 2 | 0.9583 |
| prior_rc_4q | rc_count | 2+ | 2 | 2 | 15 | 185 | 0 | 0 |
| prior_rc_4q | rc_count_nobd | 0 | 0 | 0 | 53,613 | 233,092 | 24 | 0.103 |
| prior_rc_4q | rc_count_nobd | 1 | 1 | 1 | 127 | 2,087 | 1 | 0.4792 |
| prior_rc_4q | rc_count_nobd | 2+ | 2 | 2 | 15 | 185 | 0 | 0 |
