from src.config import load_config
from src.feasibility import classify, recommend


def rows(**fail):
    names = [("total_rc_events_in_panel", ">="), ("rc_naics_classified_share", ">="),
             ("event_weighted_x_missing_share", "<="), ("state_event_share_max", "<="), ("group_event_share_max", "<="),
             ("groups_eligible_for_interaction", ">="), ("sim_median_ci_ratio_per_sd:emp_growth_l1", "<=")]
    out = [{"check": c, "value": 1, "threshold": 1, "rule": r, "pass": c.split(":")[0] not in fail} for c, r in names]
    out.append({"check": "rc_review_complete_share", "value": fail.get("review", 0.5), "threshold": None, "rule": "report",
                "pass": None, "note": "1/2 RC cases in period reviewed"})
    return out


def test_h4_and_concentration_rules_do_not_block():
    cfg = load_config()
    r = classify(cfg, rows(groups_eligible_for_interaction=1, state_event_share_max=1, group_event_share_max=1))
    act = {x["check"]: x["action"] for x in r}
    assert act["groups_eligible_for_interaction"] == "condition" and act["state_event_share_max"] == "warn"
    msg = recommend(cfg, r)
    assert msg.startswith("All blocking stop rules pass") and "H4 is reported as not estimable" in msg and "Warnings" in msg


def test_coding_limited_failure_is_not_sent_to_aggregation():
    cfg = load_config()
    msg = recommend(cfg, classify(cfg, rows(total_rc_events_in_panel=1)))
    assert "review the remaining RC cases" in msg and "next simplification" not in msg
    done = recommend(cfg, classify(cfg, rows(total_rc_events_in_panel=1, review=1.0)))
    assert "regression -> descriptive" in done


def test_aggregation_failure_gets_next_simplification():
    cfg = load_config()
    r = classify(cfg, rows(**{"sim_median_ci_ratio_per_sd": 1}))
    assert [x["remedy"] for x in r if x["check"].startswith("sim_")] == ["aggregation"]
    assert "Pre-specified next simplification: 'quarter -> year'" in recommend(cfg, r)
