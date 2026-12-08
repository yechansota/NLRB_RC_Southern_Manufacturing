"""OSHA ITA matching: a match that mixes a target and a non-target establishment is a conflict."""
import pandas as pd

from src.naics_coding import match_osha, osha_labels

CFG = {"naics_coding": {"fuzzy_threshold": 90}}


def ref(rows):
    d = pd.DataFrame(rows, columns=["osha_name", "name_norm", "zip", "state", "city_key", "naics", "osha_group"])
    return d


def case(name="acme air", zip5="27263"):
    return pd.DataFrame([{"case_number": "10-RC-000001", "employer_variants": name, "facility_zip": zip5,
                          "unit_state": "NC", "unit_key": "high point"}])


def test_labels_count_non_target():
    hits = ref([["Plant A", "acme air", "27263", "NC", "high point", "238220", None],
                ["Plant B", "acme air", "27263", "NC", "high point", "333415", "333"]])
    assert osha_labels(hits) == ["333", "non-target"]


def test_mixed_match_is_conflict_without_group():
    r = ref([["Plant A", "acme air", "27263", "NC", "high point", "238220", None],
             ["Plant B", "acme air", "27263", "NC", "high point", "333415", "333"]])
    m = match_osha(CFG, case(), r).iloc[0]
    assert m["osha_conflict"] == 1
    assert pd.isna(m["osha_group"])
    assert m["osha_naics_all"] == "238220;333415"


def test_single_target_group_kept():
    r = ref([["Plant B", "acme air", "27263", "NC", "high point", "333415", "333"],
             ["Plant B", "acme air", "27263", "NC", "high point", "33341500", "333"]])
    m = match_osha(CFG, case(), r).iloc[0]
    assert m["osha_conflict"] == 0
    assert m["osha_group"] == "333"


def test_single_non_target_has_no_group_and_no_conflict():
    r = ref([["Plant A", "acme air", "27263", "NC", "high point", "238220", None]])
    m = match_osha(CFG, case(), r).iloc[0]
    assert m["osha_conflict"] == 0
    assert pd.isna(m["osha_group"])
