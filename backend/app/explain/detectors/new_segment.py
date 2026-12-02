"""Detector: new_segment (issue type appearance_from_nothing).

Spec: a segment with zero baseline and a positive current value, backed by at
least DQ_APPEARANCE_MIN_CURRENT_ROWS current rows, appeared from nothing. It is
reported at medium severity, so it does not force Low confidence: a genuinely
new category can be the real driver.
"""

import uuid

from app.explain.config import DQ_APPEARANCE_MIN_CURRENT_ROWS
from app.explain.models import DataQualityIssue, DriverContribution


def detect_new_segment(driver: DriverContribution) -> DataQualityIssue | None:
    if (
        driver.baseline_value == 0
        and driver.current_value > 0
        and driver.row_count_current >= DQ_APPEARANCE_MIN_CURRENT_ROWS
    ):
        return DataQualityIssue(
            id=str(uuid.uuid4()),
            issue_type="appearance_from_nothing",
            dimension=driver.dimension,
            segment_value=driver.segment_value,
            description=f"Segment '{driver.segment_value}' appeared from 0 to {driver.current_value} in current period.",
            severity="medium",
        )
    return None
