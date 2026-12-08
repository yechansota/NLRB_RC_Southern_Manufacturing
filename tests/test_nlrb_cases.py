import pandas as pd

from src.config import load_config
from src.nlrb_cases import allegation_flags, episodes, participant_addresses, petitioners


def test_placeholder_city_falls_back_to_address_block():
    part = pd.DataFrame({"case_number": ["10-CA-1"], "participant": ["Acme"], "type": ["Charged Party / Respondent"],
                         "subtype": ["Employer"], "address": ["Pooler, GA\n31322-1111"], "address_1": ["1 Main St"],
                         "address_2": [None], "city": ["Charged Party Address City"], "state": ["Charged Party Address State"],
                         "zip": ["Charged Party Address Zip"]})
    out = participant_addresses(part).iloc[0]
    assert (out["p_city"], out["p_state"], out["p_zip"], out["street"]) == ("Pooler", "GA", "31322", "1 Main St")


def test_charge_section_flags():
    cfg = load_config()
    a = pd.DataFrame({"case_number": ["A", "A", "B", "C"],
                      "allegation": ["8(a)(1) Coercive Statements", "8(a)(5) Refusal to Bargain", "8(a)(3) Discharge",
                                     "8(a)(5) Refusal to Recognize"]})
    f = allegation_flags(a, cfg).set_index("case_number")
    assert f.loc["A", ["a1", "a5"]].tolist() == [1, 1] and f.loc["B", "a3"] == 1 and f.loc["C", "refusal_to_recognize"] == 1


def test_campaign_episodes_within_window():
    df = pd.DataFrame({"case_number": ["1", "2", "3"], "employer_key": ["x"] * 3, "unit_state": ["GA"] * 3,
                       "unit_city_norm": ["savannah"] * 3, "petitioner_key": ["uaw"] * 3,
                       "date_filed": ["2024-01-01", "2024-05-01", "2025-03-01"]})
    assert episodes(df, 180).tolist() == ["1", "1", "3"]


def test_petitioner_role_order():
    part = pd.DataFrame({"case_number": ["C1", "C1", "C2", "C3", "C3", "D1", "M1"],
                         "type": ["Petitioner", "Involved Party", "Union", "Petitioner", "Involved Party", "Union", "Union"],
                         "subtype": ["Union"] * 7,
                         "participant": ["Local 1", "Local 2", "Local 3", "", "Local 4", "Local 5", "Local 6"]})
    f = pd.DataFrame({"case_number": ["C1", "C2", "C3", "D1", "M1"], "case_type": ["RC", "RC", "RC", "RD", "RM"]})
    out = petitioners(part, f)
    assert out.loc["C1"].tolist() == ["Local 1", "Petitioner"] and out.loc["C2"].tolist() == ["Local 3", "Union"]
    assert pd.isna(out.loc["C3", "petitioner"]) and out.loc["C3", "petitioner_role"] == "Petitioner"
    assert "D1" not in out.index and out.loc["M1"].tolist() == ["Local 6", "Union"]
