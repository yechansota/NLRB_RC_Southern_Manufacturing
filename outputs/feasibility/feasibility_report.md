# Feasibility report

Plan: A  
Simulation draws: 200

| check | value | threshold | pass | action | remedy | note |
|---|---|---|---|---|---|---|
| total_rc_events_in_panel | 40 | 50 | False | block | coding |  |
| rc_naics_classified_share | 1 | 0.5 | True | block | coding | 764/764 RC cases in period |
| target_rc_county_coded_share | 1 | None | None | report |  |  |
| event_weighted_x_missing_share | 0.6 | 0.35 | False | block | aggregation | emp_growth_l1,wage_growth_l1 |
| state_event_share_max | 0.4 | 0.6 | True | warn |  | TN |
| group_event_share_max | 0.25 | 0.6 | True | warn |  | 333 |
| x_distinct_values:emp_growth_l1 | 9670 | 2 | True | block | inputs |  |
| x_distinct_values:wage_growth_l1 | 10502 | 2 | True | block | inputs |  |
| x_distinct_values:prior_ca_a13_4q | 11 | 2 | True | block | inputs |  |
| x_distinct_values:prior_ca_a5_4q | 4 | 2 | True | block | inputs |  |
| x_distinct_values:prior_rc_4q | 3 | 2 | True | block | inputs |  |
| groups_eligible_for_interaction | 0 | 2 | False | condition |  |  |
| boundary_events_in_panel | 15 | None | None | report |  | 52 boundary RC cases in period |
| total_rc_events_without_boundary | 25 | 50 | None | report |  | lower bound: every boundary case in the panel removed |
| boundary_cases_coded_non_target | 32 | None | None | report |  | upper bound 72 if all were target and in the panel (county and exposure not checked) |
| rc_assignment:not_target_industry | 717 | None | None | report |  |  |
| rc_assignment:outside_outcome_period | 151 | None | None | report |  |  |
| rc_assignment:in_panel | 40 | None | None | report |  |  |
| rc_assignment:no_qcew_exposure_at_t_minus_1 | 7 | None | None | report |  |  |
| sim_median_ci_ratio_per_sd:emp_growth_l1 | 3.35 | 2.0 | False | block | aggregation | power=0.39, coverage=0.68, draws=190, true IRR/SD=1.25 |
| sim_median_ci_ratio_per_sd:wage_growth_l1 | 3.265 | 2.0 | False | block | aggregation | power=0.33, coverage=0.68, draws=190, true IRR/SD=1.25 |
| sim_median_ci_ratio_per_sd:prior_ca_a13_4q | 1.308 | 2.0 | True | block | aggregation | power=0.93, coverage=0.39, draws=190, true IRR/SD=1.25 |
| rc_review_complete_share | 1 | None | None | report |  | 764/764 RC cases in period reviewed |

## Decision

Coding-limited rules fail with every RC case in the period reviewed: total_rc_events_in_panel. Aggregation cannot change event counts or the classified share; the pre-specified fallback is 'regression -> descriptive'. Aggregation-fixable rules fail for Plan A: event_weighted_x_missing_share, sim_median_ci_ratio_per_sd:emp_growth_l1, sim_median_ci_ratio_per_sd:wage_growth_l1. Pre-specified next simplification: 'quarter -> year'. Change panel.plan (or the grouping) in config/prereg.yaml, record it in the changelog and in docs/DATA_ACCESS_LOG.md, rebuild the panel and rerun feasibility before freezing. H4 condition not met (0 groups with at least 20 events; 2 needed): H4 is reported as not estimable. This does not block the freeze.
