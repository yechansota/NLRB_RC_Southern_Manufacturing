"""Post-freeze exploratory outputs (deviation log DL-3, DL-4): the seal and the campaign definitions."""
import pandas as pd

from scripts.campaign_features import period, size_bin, union_family
from scripts.exploratory_maps import seal

UAW = r"\bUAW\b|united auto(?:mobile)? workers|automobile,? aerospace"


def test_seal_drops_only_all_industry_2024_2025():
    ev = pd.DataFrame({"date_filed": ["2014-06-01", "2023-12-31", "2024-01-02", "2024-03-18", "2025-11-13"],
                       "naics_status": ["target", "non_target", "non_target", "target", "target"]})
    kept = seal(ev)
    assert kept["date_filed"].tolist() == ["2023-12-31", "2024-03-18", "2025-11-13"]


def test_union_family():
    assert union_family("International Union, United Automobile, Aerospace and Agricultural Implement Workers of "
                        "America (UAW)", UAW) == "UAW"
    assert union_family("International Association of Machinists and Aerospace Workers", UAW) == "IAM"
    assert union_family("United Steel, Paper and Forestry, Rubber, Manufacturing, Energy, Allied & Industrial "
                        "Service Workers International Union", UAW) == "USW"
    assert union_family("Plumbers and Pipefitters Local 421", UAW) == "Building trades"
    assert union_family("Retail, Wholesale Department Store Union/United Food & Commercial Workers", UAW) == "RWDSU/UFCW"
    assert union_family("Independent Workers Association", UAW) == "Other"


def test_size_bins_treat_zero_as_unknown():
    assert [size_bin(v) for v in (0, float("nan"), 49, 50, 999, 1000)] == \
        ["unknown", "unknown", "<50", "50-199", "200-999", "1000+"]


def test_periods_follow_the_protocol_split():
    assert [period(pd.Timestamp(d)) for d in ("2019-12-31", "2020-01-01", "2023-06-30", "2023-07-01")] == \
        ["2015-2019", "2020-2023Q2", "2020-2023Q2", "2023Q3-2025"]
