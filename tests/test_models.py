import numpy as np
import pandas as pd
import pytest

from src.config import load_config
from src.models import add_interaction, fit_cloglog, fit_ppml, hypotheses, spec_list, wald


def synthetic(n_c=150, n_q=40, seed=3, beta=(0.25, -0.30)):
    rng = np.random.default_rng(seed)
    c = np.repeat(np.arange(n_c), n_q)
    q = np.tile(np.arange(n_q), n_c)
    df = pd.DataFrame({"county_fips": c.astype(str), "area": c.astype(str), "state": (c % 6).astype(str),
                       "group": (c % 5).astype(str), "yq": q.astype(str), "qi": q, "x1": rng.normal(size=len(c)),
                       "x2": rng.normal(size=len(c)), "_offset": np.log(rng.integers(1, 40, len(c)))})
    eta = -4 + beta[0] * df["x1"] + beta[1] * df["x2"] + 0.1 * (df["state"].astype(int)) + df["_offset"]
    df["y"] = rng.poisson(np.exp(eta))
    return df


def test_ppml_recovers_coefficients():
    cfg = load_config()
    df = synthetic()
    spec = {"fe": ["state", "group", "yq"], "offset": "_offset", "cluster": "county_fips"}
    res = fit_ppml(cfg, df, spec, ["x1", "x2"])
    se = np.sqrt(np.diag(res["V"]))
    assert np.all(np.abs(res["b"] - np.array([0.25, -0.30])) < 4 * se)
    assert res["vcov"].startswith("CRV1")


def test_cloglog_recovers_direction():
    cfg = load_config()
    df = synthetic(seed=5)
    res = fit_cloglog(cfg, df, {"fe": ["state", "group"], "offset": "_offset", "cluster": "county_fips"}, ["x1", "x2"])
    assert res["b"][0] > 0 and res["b"][1] < 0


def test_group_interaction_and_wald():
    df = synthetic()
    spec = {"x": ["x1", "x2"], "interaction": {"var": "x1", "by": "group"}, "min_events_per_level": 20}
    x, info = add_interaction(df, spec)
    assert "x1" not in x and len(info["wald_terms"]) >= 2
    res = {"names": ["a", "b", "c"], "b": np.array([0.1, 0.1, 0.1]), "V": np.eye(3) * 0.01}
    assert wald(res, ["a", "b", "c"])["wald_stat"] == pytest.approx(0.0)


def test_spec_resolution_rules():
    cfg = load_config()
    specs = {s["id"]: s for s in spec_list(cfg)}
    assert "prior_rc_4q" not in specs["S_county_fe"]["x"]
    assert specs["S_wage_decline"]["x"][1] == "real_wage_decline_l1"
    assert specs["S_free_offset"]["offset"] is None and "log_estab_l1" in specs["S_free_offset"]["x"]
    assert {f"S_loso_{s}" for s in cfg["scope"]["states"]} <= set(specs)
    for s in specs.values():
        if "county_fips" in s["fe"]:
            assert "prior_rc_4q" not in s["x"]


def test_holm_adjustment():
    cfg = load_config()
    coefs = pd.DataFrame({"spec_id": ["D", "D", "D"], "term": ["emp_growth_l1", "wage_growth_l1", "prior_ca_a13_4q"],
                          "estimate": [0.1, 0.2, 0.3], "se": [0.1] * 3, "z": [1, 2, 3], "p": [0.04, 0.01, 0.03],
                          "irr": 1, "irr_lo": 1, "irr_hi": 1, "irr_sd": 1, "irr_sd_lo": 1, "irr_sd_hi": 1})
    summ = pd.DataFrame({"spec_id": ["D"], "n_obs": [10], "n_events": [5], "error": [""], "wald_stat": [np.nan],
                         "wald_df": [0], "wald_p": [np.nan]})
    h = hypotheses(cfg, coefs, summ).set_index("hypothesis")
    assert h.loc["H2", "p_holm"] == pytest.approx(0.03)
    assert h.loc["H3", "p_holm"] == pytest.approx(0.06)
    assert h.loc["H1", "p_holm"] == pytest.approx(0.06)


def test_calibration_bins_need_enough_events():
    import numpy as np
    from src.validation import metrics
    y, mu = np.array([0, 1, 0, 2, 0]), np.array([0.2, 0.8, 0.3, 1.5, 0.2])
    row, cal = metrics("holdout", "covariates", "all", y, mu, 10, 50)
    assert cal.empty and row["calibration_bins"].startswith("not reported")
    row, cal = metrics("holdout", "covariates", "all", y, mu, 10, 0)
    assert len(cal) > 0 and row["calibration_bins"] == "reported"


def test_unit_scores_match_definitions():
    import numpy as np
    from scipy.stats import poisson
    from src.validation import poisson_deviance, unit_scores
    y, mu = np.array([0, 1, 3]), np.array([1.0, 0.5, 2.0])
    s = unit_scores(y, mu)
    assert np.isclose(s["deviance"].sum(), poisson_deviance(y, mu))
    assert np.allclose(s["log_score"], -poisson.logpmf(y, mu))
    k = np.arange(200)
    rps = [((poisson.cdf(k, m) - (yy <= k)) ** 2).sum() for yy, m in zip(y, mu)]
    assert np.allclose(s["rps"], rps)
    big = unit_scores(np.array([380, 0]), np.array([400.0, 5e4]))["rps"]
    k = np.arange(60000)
    assert np.allclose(big, [((poisson.cdf(k, m) - (yy <= k)) ** 2).sum() for yy, m in ((380, 400.0), (0, 5e4))])
    # for a fixed outcome the Poisson deviance gain is exactly twice the log-score gain
    alt = unit_scores(y, np.array([0.3, 1.2, 2.5]))
    assert np.allclose(s["deviance"] - alt["deviance"], 2 * (s["log_score"] - alt["log_score"]))


def test_cluster_ci_and_origins():
    import numpy as np
    import pytest
    from src.validation import cluster_ci, origin_years
    import pandas as pd
    ci = cluster_ci(pd.DataFrame({"s": [0.2] * 6}), ["a", "a", "b", "b", "c", "c"], 200, np.random.default_rng(1))
    assert np.allclose(ci.loc["s"], 0.2)
    x = np.random.default_rng(2).normal(size=40)
    d = pd.DataFrame({"ls": x, "dev": 2 * x})
    cl = np.repeat(np.arange(10), 4)
    a = cluster_ci(d, cl, 300, np.random.default_rng(3))
    assert np.allclose(a.loc["dev"], 2 * a.loc["ls"]) and a.loc["ls", "lo"] < a.loc["ls", "improvement"] < a.loc["ls", "hi"]
    assert a.equals(cluster_ci(d, cl, 300, np.random.default_rng(3)))
    v = {"train": [2015, 2021], "holdout": [2024, 2025], "rolling_origin": {"test_years": [2018, 2023]}}
    assert [o for o, _, h in origin_years(v)] == list(range(2018, 2024)) and all(h == o - 1 for o, _, h in origin_years(v))
    v["rolling_origin"]["test_years"] = [2018, 2024]
    with pytest.raises(ValueError):
        origin_years(v)
