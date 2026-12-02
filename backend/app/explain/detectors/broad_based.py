"""Detector: broad_based.

Spec: a decline is broad-based when the total change is negative, at least
BROAD_MIN_NEGATIVE_SEGMENTS drivers are negative, no two-way segment was promoted, and
NO negative driver stands out by lift. Lift is the segment's share of the change divided
by its share of the baseline; a segment counts as a driver only when its lift is at least
BROAD_DRIVER_MIN_LIFT (it carries clearly more of the decline than its size explains).
A big segment that falls in proportion to its size is not a cause. Broad-based forces Low
confidence (rule L3) and the evidence is flagged `is_broad_based`.

v1.1.0: replaced the absolute share cap (every negative share < 0.38), which a large
segment broke (30% wrong Medium on broad declines), with the lift rule.
"""

from app.explain.config import (
    BROAD_DRIVER_MIN_LIFT,
    BROAD_MIN_NEGATIVE_SEGMENTS,
    TWO_WAY_PROMOTE_SHARE,
)
from app.explain.models import DrillFinding, DriverContribution


def detect_broad_based(
    drivers: list[DriverContribution],
    total_delta: float,
    top_drill: DrillFinding | None,
    segment_lift: dict[str, dict[str, float]],
) -> bool:
    if len(drivers) < BROAD_MIN_NEGATIVE_SEGMENTS or total_delta >= 0:
        return False
    if top_drill and top_drill.share_of_change >= TWO_WAY_PROMOTE_SHARE:
        return False
    negatives = [d for d in drivers if d.direction == "negative"]
    if len(negatives) < BROAD_MIN_NEGATIVE_SEGMENTS:
        return False
    return all(
        segment_lift.get(d.dimension, {}).get(d.segment_value, 1.0) < BROAD_DRIVER_MIN_LIFT
        for d in negatives
    )
