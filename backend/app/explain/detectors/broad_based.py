"""Detector: broad_based.

Spec: a decline is broad-based when at least BROAD_MIN_NEGATIVE_SEGMENTS drivers
are negative and every negative driver explains less than BROAD_MAX_SEGMENT_SHARE
of the change, with no two-way segment promoted. Then no single driver accounts
for the movement and confidence is Low (rule L3).
"""

from app.explain.config import (
    BROAD_MAX_SEGMENT_SHARE,
    BROAD_MIN_NEGATIVE_SEGMENTS,
    TWO_WAY_PROMOTE_SHARE,
)
from app.explain.models import DrillFinding, DriverContribution


def detect_broad_based(
    drivers: list[DriverContribution],
    total_delta: float,
    top_drill: DrillFinding | None,
) -> bool:
    if len(drivers) < BROAD_MIN_NEGATIVE_SEGMENTS or total_delta >= 0:
        return False
    if top_drill and top_drill.share_of_change >= TWO_WAY_PROMOTE_SHARE:
        return False
    neg_shares = [d.share_of_change for d in drivers if d.direction == "negative"]
    return len(neg_shares) >= BROAD_MIN_NEGATIVE_SEGMENTS and all(
        s < BROAD_MAX_SEGMENT_SHARE for s in neg_shares
    )
