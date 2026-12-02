"""Detector: duplicate_jump.

Spec: when the dimension summaries carry a duplicate-load marker (all rows for
one period loaded twice), the change is a data fault. Emits a high-severity
issue; the engine then names no business driver and confidence is Low.
"""

import uuid
from typing import Any

from app.explain.models import DataQualityIssue


def detect_duplicate_jump(
    dimension_summaries: dict[str, dict[str, Any]],
) -> DataQualityIssue | None:
    if dimension_summaries.get("_meta", {}).get("is_duplicate_load") or dimension_summaries.get(
        "all", {}
    ).get("duplicate_jump"):
        return DataQualityIssue(
            id=str(uuid.uuid4()),
            issue_type="duplicate_jump",
            dimension="all",
            description="Duplicate load detected: all rows for one period were loaded twice.",
            severity="high",
        )
    return None
