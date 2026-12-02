"""Detector registry: the single place that lists every Explain detector."""

from dataclasses import dataclass
from typing import Literal

from app.explain.detectors.broad_based import detect_broad_based
from app.explain.detectors.duplicate_jump import detect_duplicate_jump
from app.explain.detectors.new_segment import detect_new_segment
from app.explain.detectors.null_spike import detect_null_spikes, is_dimension_corrupted
from app.explain.detectors.offsetting import detect_offsetting_outside_normal
from app.explain.detectors.partial_period import detect_partial_period
from app.explain.detectors.rate_effect import is_rate_effect_dominant
from app.explain.detectors.two_way import detect_two_way
from app.explain.detectors.zero_drop import detect_zero_drop


@dataclass(frozen=True)
class DetectorInfo:
    name: str
    scope: Literal["driver", "summary", "pipeline"]
    module: str
    effect: str


REGISTRY: tuple[DetectorInfo, ...] = (
    DetectorInfo("partial_period", "pipeline", "partial_period", "forces Low (L1)"),
    DetectorInfo("zero_drop", "driver", "zero_drop", "high severity, forces Low (L2)"),
    DetectorInfo("new_segment", "driver", "new_segment", "medium severity, informational"),
    DetectorInfo("null_spike", "summary", "null_spike", "high severity, forces Low (L2)"),
    DetectorInfo("duplicate_jump", "summary", "duplicate_jump", "high severity, forces Low (L2)"),
    DetectorInfo("broad_based", "pipeline", "broad_based", "forces Low (L3)"),
    DetectorInfo(
        "offsetting_outside_normal",
        "pipeline",
        "offsetting",
        "Medium instead of Low when offsetting segments are unusually large (M2a)",
    ),
    DetectorInfo(
        "rate_effect_dominant",
        "pipeline",
        "rate_effect",
        "ratio metrics: suppresses broad-based, can give High (H2)",
    ),
    DetectorInfo("two_way", "pipeline", "two_way", "promotes lead driver, can give High (H1)"),
)

# Driver-level data-quality detectors, in the order they were historically applied
# (zero_drop is tested first; new_segment applies only when zero_drop does not).
DRIVER_DETECTORS = (detect_zero_drop, detect_new_segment)

__all__ = [
    "DRIVER_DETECTORS",
    "REGISTRY",
    "DetectorInfo",
    "detect_broad_based",
    "detect_duplicate_jump",
    "detect_new_segment",
    "detect_null_spikes",
    "detect_offsetting_outside_normal",
    "is_rate_effect_dominant",
    "detect_partial_period",
    "detect_two_way",
    "detect_zero_drop",
    "is_dimension_corrupted",
]
