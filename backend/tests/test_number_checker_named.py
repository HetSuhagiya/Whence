"""Named NumberChecker cases. The checker lives in app/narrative/checker.py:

    match if  |val - ev| / |ev| <= tolerance_pct (default 2%)   OR   |val - ev| <= 1.5

i.e. a relative percentage plus an absolute slack, NOT rounding at the displayed precision.
Tests marked xfail(strict) document gaps: when the checker is fixed they flip to failures to update.
"""

import pytest

from app.explain.models import Evidence
from app.narrative.checker import NumberChecker
from tests.test_narrative import sample_evidence  # noqa: F401  (fixture)


def _ok(text: str, ev: Evidence) -> tuple[bool, list[str]]:
    return NumberChecker().check(text, ev)


def test_correct_rounding_passes(sample_evidence: Evidence) -> None:  # noqa: F811
    ok, errors = _ok(
        "Revenue increased by +131.6% ($231.3k) from 2017-11-13 to 2017-11-26. SP added $74,330.94 (33.8%).",
        sample_evidence,
    )
    assert ok, errors


def test_invented_figure_rejected(sample_evidence: Evidence) -> None:  # noqa: F811
    ok, errors = _ok(
        "Revenue increased by 131.6%, helped by an extra $999,999.00.", sample_evidence
    )
    assert not ok and any("999,999" in e for e in errors)


def test_sign_flipped_figure_rejected(sample_evidence: Evidence) -> None:  # noqa: F811
    ok, errors = _ok("Revenue changed by -131.6% over the window.", sample_evidence)
    assert not ok, errors


def test_sign_flipped_direction_word_rejected(sample_evidence: Evidence) -> None:  # noqa: F811
    ok, errors = _ok("Revenue decreased by 131.6% over the window.", sample_evidence)
    assert not ok and any("Directional mismatch" in e for e in errors)


@pytest.mark.parametrize(
    "text",
    [
        "Revenue increased by 131.6% (the dimension share was 0.338 of the change).",
        "Revenue increased by 131.6% and the baseline was $175,819.69.",
    ],
)
def test_direction_consistent_text_passes(text: str, sample_evidence: Evidence) -> None:  # noqa: F811
    ok, errors = _ok(text, sample_evidence)
    assert ok, errors


@pytest.mark.xfail(
    strict=True,
    reason="invented segment names are not checked: collect_evidence_segments exists but check() never calls it",
)
def test_invented_segment_rejected(sample_evidence: Evidence) -> None:  # noqa: F811
    ok, _ = _ok("Revenue increased by 131.6%, led by Texas with $74,330.94.", sample_evidence)
    assert not ok


@pytest.mark.xfail(
    strict=True,
    reason="tolerance is 2% relative / 1.5 absolute, not rounding at displayed precision: $177,000 is accepted for 175,819.69",
)
def test_tolerance_is_displayed_precision_not_percentage(sample_evidence: Evidence) -> None:  # noqa: F811
    ok, _ = _ok("Revenue was $177,000 in the baseline week.", sample_evidence)
    assert not ok
