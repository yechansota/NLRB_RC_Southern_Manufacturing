import numpy as np

from src.utils import date_to_qi, name_variants, norm_city, norm_name, parse_address_block, qindex, qlabel, qparse, zip5


def test_quarter_index_roundtrip():
    assert qparse("2015Q1") == 2015 * 4
    assert qlabel(qparse("2023Q3")) == "2023Q3"
    assert int(qindex(2024, 4)) - int(qindex(2024, 1)) == 3
    assert qparse("2025Q1") - qparse("2024Q4") == 1
    assert list(date_to_qi(["2024-01-01", "2024-12-31", None]).astype("float").fillna(-1)) == [qparse("2024Q1"), qparse("2024Q4"), -1]


def test_names_and_dba():
    assert norm_name("Hyundai Motor Mfg. Alabama, LLC") == "hyundai motor mfg alabama"
    v = name_variants("ABC Holdings, Inc. d/b/a Blue Ridge Axle Co.")
    assert "blue ridge axle" in v and "abc holdings" in v


def test_city_zip_and_address_block():
    assert norm_city("Saint Marys") == norm_city("St. Marys") == "st marys"
    assert norm_city("Fort Worth") == "ft worth"
    assert zip5("30303-1234") == "30303" and zip5("Charged Party Address Zip") is None and zip5(np.nan) is None
    parsed = parse_address_block("100 Industrial Pkwy\nSuite 2\nSavannah, GA\n31408-1234")
    assert parsed == {"street": "100 Industrial Pkwy, Suite 2", "city": "Savannah", "state": "GA", "zip": "31408"}
    assert parse_address_block("Atlanta, GA 30303")["zip"] == "30303"
