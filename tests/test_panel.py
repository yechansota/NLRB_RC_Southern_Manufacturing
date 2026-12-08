import numpy as np
import pandas as pd

from src.panel import decline_count, prior_windows, shift


def test_shift_uses_quarter_index_not_row_order():
    df = pd.DataFrame({"area_fips": ["a"] * 4, "group": ["g"] * 4, "qi": [10, 11, 13, 14], "emp": [1.0, 2.0, 4.0, 8.0]})
    out = shift(df, ["area_fips", "group"], ["emp"], 1, "_l1").set_index("qi")
    assert np.isnan(out.loc[13, "emp_l1"]) and out.loc[14, "emp_l1"] == 4.0 and out.loc[11, "emp_l1"] == 1.0


def test_prior_window_excludes_current_quarter():
    counts = pd.DataFrame({"area": ["a", "a", "a"], "group": ["g"] * 3, "qi": [100, 103, 104], "ca_all": [1, 2, 5]})
    cells = pd.DataFrame({"area": ["a"], "group": ["g"]})
    w = prior_windows(counts, cells, 96, 106, ["ca_all"], [4]).set_index("qi")["prior_ca_all_4q"]
    assert w[104] == 3 and w[105] == 7 and w[101] == 1 and np.isnan(w[99])


def test_real_wage_decline_count_needs_all_four_quarters():
    feat = pd.DataFrame({"area_fips": ["a"] * 6, "group": ["g"] * 6, "qi": range(20, 26),
                         "real_wage_decline": [1.0, 0.0, 1.0, 1.0, np.nan, 0.0]})
    out = decline_count(feat, ["area_fips", "group"]).set_index("qi")["real_wage_decline_count_4q"]
    assert out[24] == 3 and np.isnan(out[25]) and np.isnan(out[23])


def test_ca_employer_window_counts_each_employer_once():
    from src.panel import ca_employer_windows
    cases = pd.DataFrame({"case_number": ["1", "2", "3", "4"], "case_type": ["CA"] * 4, "ca_a13": [1, 1, 1, 0],
                          "naics_status": ["target"] * 4, "naics_confidence": ["High"] * 4,
                          "county_confidence": ["High"] * 4, "county_fips": ["13001"] * 4, "industry_group": ["3364"] * 4,
                          "qi": [100, 101, 101, 102], "employer_key": ["acme", "acme", "", "beta"]})
    cells = pd.DataFrame({"area": ["13001"] * 3, "group": ["3364"] * 3, "qi": [101, 102, 105]})
    out = ca_employer_windows(cases, "county", cells, 96, 106, [4]).set_index("qi")["prior_ca_a13emp_4q"]
    assert out[101] == 1 and out[102] == 2 and out[105] == 2
