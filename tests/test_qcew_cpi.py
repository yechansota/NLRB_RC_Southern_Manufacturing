import numpy as np

from src.cpi import monthly, quarterly
from src.qcew import build_groups, read_raw


def test_qcew_parse_suppression_and_335r(fixture_root, cfg_at):
    cfg = cfg_at(fixture_root)
    raw = read_raw(cfg)
    assert set(raw["own_code"]) == {"5"}
    sup = raw[~raw["disclosed"]]
    assert sup["month1_emplvl"].isna().all() and sup["total_qtrly_wages"].isna().all()
    m = build_groups(cfg, raw)
    cty = m[m["level"] == "county"].set_index(["area_fips", "group", "year", "qtr"])
    r335 = raw[(raw["industry_code"] == "335") & (raw["agglvl_code"] == "75")].set_index(["area_fips", "year", "qtr"])
    r3359 = raw[(raw["industry_code"] == "3359") & (raw["agglvl_code"] == "76")].set_index(["area_fips", "year", "qtr"])
    k = r335.index.intersection(r3359.index)[0]
    want = r335.loc[k, "qtrly_estabs"] - r3359.loc[k, "qtrly_estabs"]
    assert cty.loc[(k[0], "335R", k[1], k[2]), "estab"] == want
    d = m.dropna(subset=["emp", "wages"]).iloc[0]
    assert np.isclose(d["aww"], d["wages"] / (13 * d["emp"]))
    assert (m.loc[~m["disclosed"], "emp"].isna()).all()


def test_cpi_quarterly_and_yoy(fixture_root, cfg_at):
    cfg = cfg_at(fixture_root)
    q = quarterly(cfg, monthly(cfg)).set_index(["series", "year", "qtr"])
    nat = q.loc["national"]
    assert nat.loc[(2025, 4), "n_months"] == 2
    assert np.isclose(nat.loc[(2024, 1), "infl_yoy_log"], np.log(nat.loc[(2024, 1), "cpi"] / nat.loc[(2023, 1), "cpi"]))
    assert np.isnan(q.loc[("south_atlantic", 2018, 1), "infl_yoy"])
    assert not np.isnan(q.loc[("south_atlantic", 2019, 1), "infl_yoy"])
