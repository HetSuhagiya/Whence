"""Detector: zero_drop.

Spec: a segment with a positive baseline and a current value of exactly zero,
backed by at least DQ_ZERO_DROP_MIN_BASELINE_ROWS baseline rows, is more likely
a tracking or pipeline break than a business change. Emits a high-severity
data-quality issue, which forces confidence to Low (rule L2).
"""

import uuid

from app.explain.config import DQ_ZERO_DROP_MIN_BASELINE_ROWS
from app.explain.models import DataQualityIssue, DriverContribution


def detect_zero_drop(driver: DriverContribution) -> DataQualityIssue | None:
    if (
        driver.baseline_value > 0
        and driver.current_value == 0
        and driver.row_count_baseline >= DQ_ZERO_DROP_MIN_BASELINE_ROWS
    ):
        return DataQualityIssue(
            id=str(uuid.uuid4()),
            issue_type="zero_drop",
            dimension=driver.dimension,
            segment_value=driver.segment_value,
            description=f"Segment '{driver.segment_value}' dropped to 0 from baseline of {driver.baseline_value} (possible tracking or pipeline break).",
            severity="high",
        )
    return None
