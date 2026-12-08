import pandas as pd

from src.geocode import assign


def _case(**kw):
    base = {"case_number": "10-RC-1", "facility_street": None, "facility_city": "Alderton", "facility_state": "GA",
            "facility_zip": "13100", "unit_city": "Alderton", "unit_state": "GA", "employer_addresses_json": None}
    return {**base, **kw}


def test_county_rules(fixture_root, cfg_at):
    cfg = cfg_at(fixture_root)
    cases = pd.DataFrame([
        _case(case_number="dominant"),
        _case(case_number="split_zip_single_place", facility_zip="13105"),
        _case(case_number="split_zip_unknown_place", facility_zip="13105", facility_city="Nowhere", unit_city="Nowhere"),
        _case(case_number="twin_city", facility_zip="99999", facility_city="Twin Rivers", unit_city="Twin Rivers"),
        _case(case_number="other_state", facility_zip="45100", unit_state="GA"),
        _case(case_number="out_of_scope_zip", facility_zip="48100", unit_state="GA"),
    ])
    out = assign(cfg, cases, use_geocoder=False).set_index("case_number")
    assert out.loc["dominant", ["county_fips", "county_confidence"]].tolist() == ["13001", "Medium"]
    assert out.loc["split_zip_single_place", "county_match_method"] == "place_single_county"
    assert out.loc["split_zip_unknown_place", ["county_match_method", "county_confidence"]].tolist() == ["zcta_majority", "Low"]
    assert out.loc["twin_city", "county_confidence"] == "Unclassified"
    assert out.loc["other_state", ["county_match_method", "county_confidence"]].tolist() == ["state_conflict", "Unclassified"]
    assert out.loc["out_of_scope_zip", ["county_fips", "county_match_method"]].tolist() == ["13001", "place_single_county"]


def test_manual_override(fixture_root, cfg_at, tmp_path):
    cfg = cfg_at(fixture_root)
    ov = fixture_root / "data" / "manual" / "county_overrides.csv"
    ov.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame({"case_number": ["x"], "county_fips": ["13005"], "county_confidence": ["High"]}).to_csv(ov, index=False)
    try:
        out = assign(cfg, pd.DataFrame([_case(case_number="x")]), use_geocoder=False).iloc[0]
        assert (out["county_fips"], out["county_confidence"], out["county_source"]) == ("13005", "High", "manual")
    finally:
        ov.unlink()
