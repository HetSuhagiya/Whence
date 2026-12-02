"""One focused test group per registered detector, plus registry/config contract tests."""

from app.explain.config import (
    CONFIDENCE_RULES,
    ENGINE_VERSION,
    EVIDENCE_SCHEMA_VERSION,
    z_critical,
)
from app.explain.detectors import (
    REGISTRY,
    detect_broad_based,
    detect_duplicate_jump,
    detect_new_segment,
    detect_null_spikes,
    detect_partial_period,
    detect_two_way,
    detect_zero_drop,
    is_dimension_corrupted,
)
from app.explain.engine import ExplainEngine
from app.explain.models import DrillFinding, DriverContribution, NoiseCheckResult
from app.explain.pipeline import step_compute_confidence


def drv(
    seg: str = "A",
    b: float = 100.0,
    c: float = 50.0,
    share: float = 0.2,
    direction: str = "negative",
    rows_b: int = 100,
    rows_c: int = 100,
    low: bool = False,
) -> DriverContribution:
    return DriverContribution(
        id=seg,
        dimension="d",
        segment_value=seg,
        current_value=c,
        baseline_value=b,
        contribution_amount=c - b,
        share_of_change=share,
        direction=direction,  # type: ignore[arg-type]
        row_count_baseline=rows_b,
        row_count_current=rows_c,
        low_support=low,
    )


def test_registry_lists_every_detector_once() -> None:
    names = [d.name for d in REGISTRY]
    assert names == [
        "partial_period",
        "zero_drop",
        "new_segment",
        "null_spike",
        "duplicate_jump",
        "broad_based",
        "offsetting_outside_normal",
        "rate_effect_dominant",
        "two_way",
    ]


def test_version_fields_present_on_evidence() -> None:
    ev = ExplainEngine().run_from_data(
        metric_name="m",
        metric_type="additive",
        time_grain="week",
        baseline_start="2026-01-01",
        baseline_end="2026-01-07",
        current_start="2026-01-08",
        current_end="2026-01-14",
        baseline_value=100.0,
        current_value=90.0,
        dimension_data={"d": {"baseline_values": {"A": 100.0}, "current_values": {"A": 90.0}}},
        history_deltas=[1.0] * 12,
    )
    assert ev.engine_version == ENGINE_VERSION
    assert ev.evidence_schema_version == EVIDENCE_SCHEMA_VERSION


# partial_period
def test_partial_period_flags_incomplete() -> None:
    ok, check = detect_partial_period(True, "late data")
    assert ok is False and check.status == "warning" and check.message == "late data"


def test_partial_period_complete() -> None:
    ok, check = detect_partial_period(False)
    assert ok is True and check.status == "pass"


# zero_drop
def test_zero_drop_fires_with_enough_baseline_rows() -> None:
    issue = detect_zero_drop(drv(b=500.0, c=0.0, rows_b=30))
    assert issue and issue.issue_type == "zero_drop" and issue.severity == "high"


def test_zero_drop_ignores_thin_baseline() -> None:
    assert detect_zero_drop(drv(b=500.0, c=0.0, rows_b=29)) is None


# new_segment
def test_new_segment_fires_at_30_current_rows() -> None:
    issue = detect_new_segment(drv(b=0.0, c=900.0, rows_c=30))
    assert issue and issue.issue_type == "appearance_from_nothing" and issue.severity == "medium"


def test_new_segment_ignores_thin_current() -> None:
    assert detect_new_segment(drv(b=0.0, c=900.0, rows_c=10)) is None


# null_spike
def test_null_spike_over_threshold() -> None:
    s = {"state": {"baseline_null_pct": 0.0, "current_null_pct": 0.30}}
    issues = detect_null_spikes(s)
    assert [i.issue_type for i in issues] == ["null_spike"]
    assert is_dimension_corrupted(s["state"])


def test_null_spike_at_threshold_is_not_a_spike() -> None:
    s = {"state": {"baseline_null_pct": 0.0, "current_null_pct": 0.15}}
    assert detect_null_spikes(s) == []
    assert not is_dimension_corrupted(s["state"])


# duplicate_jump
def test_duplicate_jump_from_meta_marker() -> None:
    issue = detect_duplicate_jump({"_meta": {"is_duplicate_load": True}})
    assert issue and issue.issue_type == "duplicate_jump"


def test_duplicate_jump_absent() -> None:
    assert detect_duplicate_jump({"state": {}}) is None


# broad_based (lift rule, v1.1.0)
def _lift(drivers: list[DriverContribution], value: float) -> dict[str, dict[str, float]]:
    return {"d": {d.segment_value: value for d in drivers}}


def test_broad_based_when_no_negative_segment_stands_out_by_lift() -> None:
    ds = [drv(s, share=0.25) for s in "ABCD"]
    assert detect_broad_based(ds, -100.0, None, _lift(ds, 1.0)) is True


def test_broad_based_even_when_one_large_segment_has_a_big_share() -> None:
    """N6 seed 401512: a segment with 39% of the change but 37.5% of the baseline is not a driver."""
    ds = [drv("A", share=0.39)] + [drv(s, share=0.2) for s in "BCD"]
    lifts = {"d": {"A": 1.04, "B": 1.0, "C": 1.0, "D": 1.0}}
    assert detect_broad_based(ds, -100.0, None, lifts) is True


def test_not_broad_when_a_segment_has_high_lift() -> None:
    ds = [drv("A", share=0.5)] + [drv(s, share=0.2) for s in "BCD"]
    lifts = {"d": {"A": 2.8, "B": 1.0, "C": 1.0, "D": 1.0}}
    assert detect_broad_based(ds, -100.0, None, lifts) is False


def test_broad_based_false_for_rise() -> None:
    ds = [drv(s, share=0.25) for s in "ABCD"]
    assert detect_broad_based(ds, 100.0, None, _lift(ds, 1.0)) is False


# two_way
def test_two_way_finds_concentrated_segment() -> None:
    grid = {
        ("d1", "d2"): {
            "baseline": {("x", "y"): 100.0},
            "current": {("x", "y"): 20.0},
            "counts": {("x", "y"): 50},
        }
    }
    finding, check = detect_two_way(grid, -80.0, min_rows=20)
    assert isinstance(finding, DrillFinding) and finding.share_of_change == 1.0
    assert check.status == "pass"


def test_two_way_none_without_data() -> None:
    finding, _ = detect_two_way(None, -80.0)
    assert finding is None


# config
def test_z_critical_table() -> None:
    assert [z_critical(n) for n in (1, 2, 3, 4, 5, 9)] == [1.96, 2.24, 2.39, 2.5, 2.58, 2.58]


def test_confidence_rules_are_ordered_and_complete() -> None:
    orders = [r.order for r in CONFIDENCE_RULES]
    assert orders == sorted(orders) and len(set(orders)) == len(orders)
    assert {r.outcome for r in CONFIDENCE_RULES} == {"Low", "Medium", "High"}


def _noise(outside: bool, n: int = 26) -> NoiseCheckResult:
    return NoiseCheckResult(
        is_outside_normal_range=outside,
        median_delta=0.0,
        mad_delta=1.0,
        z_score=5.0,
        rank_summary="r",
        history_periods_count=n,
    )


def test_every_confidence_rule_outcome_is_reachable() -> None:
    top = drv("A", share=0.8, c=0.0 + 20.0)
    ok = {
        "top_driver": top,
        "top_3_drivers": [top],
        "top_drill": None,
        "noise_result": _noise(True),
        "is_complete": True,
        "dq_issues": [],
        "has_offsetting": False,
    }
    assert step_compute_confidence(**ok)[0] == "High"  # H1
    assert step_compute_confidence(**{**ok, "is_complete": False})[0] == "Low"  # L1
    assert step_compute_confidence(**{**ok, "is_broad_based": True})[0] == "Low"  # L3
    assert step_compute_confidence(**{**ok, "noise_result": _noise(False)})[0] == "Low"  # L5
    assert step_compute_confidence(**{**ok, "top_driver": drv(low=True)})[0] == "Low"  # L6
    assert step_compute_confidence(**{**ok, "noise_result": _noise(True, 5)})[0] == "Medium"  # M1
    assert step_compute_confidence(**{**ok, "has_offsetting": True})[0] == "Medium"  # M2
    mid = drv("A", share=0.4)
    assert (
        step_compute_confidence(**{**ok, "top_driver": mid, "top_3_drivers": [mid]})[0] == "Medium"
    )  # M3
    weak = drv("A", share=0.1)
    assert (
        step_compute_confidence(**{**ok, "top_driver": weak, "top_3_drivers": [weak]})[0] == "Low"
    )  # L7


# offsetting_outside_normal (v1.1.0)
def _noise_stats(median: float = 0.0, mad: float = 100.0, n: int = 26) -> NoiseCheckResult:
    return NoiseCheckResult(
        is_outside_normal_range=False,
        median_delta=median,
        mad_delta=mad,
        z_score=0.1,
        rank_summary="r",
        history_periods_count=n,
    )


def test_offsetting_large_segment_outside_normal_range() -> None:
    from app.explain.detectors import detect_offsetting_outside_normal

    big = drv("A", b=100.0, c=2600.0)
    assert detect_offsetting_outside_normal([big], _noise_stats(), 3) is True


def test_offsetting_small_segments_are_normal() -> None:
    from app.explain.detectors import detect_offsetting_outside_normal

    small = drv("A", b=100.0, c=180.0)
    assert detect_offsetting_outside_normal([small], _noise_stats(), 3) is False


def test_offsetting_needs_history() -> None:
    from app.explain.detectors import detect_offsetting_outside_normal

    assert detect_offsetting_outside_normal([drv("A", c=9e9)], _noise_stats(n=2), 3) is False


# rate_effect_dominant (v1.1.0)
def test_rate_effect_dominant_for_ratio_metric() -> None:
    from app.explain.detectors import is_rate_effect_dominant

    assert is_rate_effect_dominant("ratio", {"rate_share": 99.8}) is True
    assert is_rate_effect_dominant("ratio", {"rate_share": 60.0}) is False
    assert is_rate_effect_dominant("ratio", {"rate_share": -95.0}) is False
    assert is_rate_effect_dominant("additive", {"rate_share": 99.8}) is False
    assert is_rate_effect_dominant("ratio", None) is False


def test_new_confidence_rules_reachable() -> None:
    top = drv("A", share=0.2)
    base = {
        "top_driver": top,
        "top_3_drivers": [top],
        "top_drill": None,
        "noise_result": _noise(True),
        "is_complete": True,
        "dq_issues": [],
        "has_offsetting": False,
    }
    assert step_compute_confidence(**{**base, "rate_effect_dominant": True})[0] == "High"  # H2
    within = {**base, "noise_result": _noise(False), "has_offsetting": True}
    assert (
        step_compute_confidence(**{**within, "offsetting_outside_normal": True})[0] == "Medium"
    )  # M2a
    assert step_compute_confidence(**within)[0] == "Low"  # L5 without the detector
    blocked = {**base, "has_offsetting": True, "rate_effect_dominant": True}
    assert step_compute_confidence(**blocked)[0] != "High"  # H2 never with offsetting
