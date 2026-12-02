"""Detector: null_spike.

Spec: when the NULL share of a dimension rises by more than
DQ_NULL_SPIKE_INCREASE (absolute) between baseline and current, the dimension is
corrupted. It is excluded from driver search (so real segments are not blamed)
and a high-severity issue forces Low confidence (rule L2).
"""

import uuid
from typing import Any

from app.explain.config import DQ_NULL_SPIKE_INCREASE, NULL_SPIKE_EXCLUDE_INCREASE
from app.explain.models import DataQualityIssue


def null_increase(summary: dict[str, Any]) -> float:
    return float(summary.get("current_null_pct", 0.0)) - float(
        summary.get("baseline_null_pct", 0.0)
    )


def is_dimension_corrupted(summary: dict[str, Any]) -> bool:
    """True when the dimension must be excluded from driver search."""
    return null_increase(summary) > NULL_SPIKE_EXCLUDE_INCREASE


def detect_null_spikes(dimension_summaries: dict[str, dict[str, Any]]) -> list[DataQualityIssue]:
    issues: list[DataQualityIssue] = []
    for dim, s in dimension_summaries.items():
        if dim in ("_meta", "all"):
            continue
        base_null_pct = s.get("baseline_null_pct", 0.0)
        curr_null_pct = s.get("current_null_pct", 0.0)
        if curr_null_pct - base_null_pct > DQ_NULL_SPIKE_INCREASE:
            issues.append(
                DataQualityIssue(
                    id=str(uuid.uuid4()),
                    issue_type="null_spike",
                    dimension=dim,
                    description=f"Null values in dimension '{dim}' spiked from {base_null_pct * 100:.1f}% to {curr_null_pct * 100:.1f}%.",
                    severity="high",
                )
            )
    return issues
