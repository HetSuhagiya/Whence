"""Detector: rate_effect_dominant.

Spec: for a ratio metric (for example average order value) whose change is almost entirely
a rate effect spread across segments (rates moved inside every segment, not the mix between
them), the segment-level shares are small by construction, because the cause is the rate
change itself. When the summed rate effect explains at least RATE_EFFECT_DOMINANT_SHARE of the
ratio's total change, in the same direction, the rate effect is the finding: broad-based Low
is suppressed and rule H2 can give High. Added in v1.1.0.
"""

from typing import Any

from app.explain.config import RATE_EFFECT_DOMINANT_SHARE


def is_rate_effect_dominant(metric_type: str, ratio_decomposition: dict[str, Any] | None) -> bool:
    if metric_type != "ratio" or not ratio_decomposition:
        return False
    rate_share_pct = float(ratio_decomposition.get("rate_share", 0.0))
    return rate_share_pct >= RATE_EFFECT_DOMINANT_SHARE * 100.0
