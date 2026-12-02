"""Detector: partial_period.

Spec: flags a current window that is incomplete (today, missing hours or days,
late-arriving data). The caller supplies is_partial and an optional reason; the
detector turns that into the completeness check record. A partial period forces
confidence to Low (rule L1_incomplete) because it is not comparable to a full
baseline. Registered as a pipeline detector, not a data-quality issue.
"""

from app.explain.models import PipelineCheckRecord


def detect_partial_period(
    is_partial: bool, reason: str | None = None
) -> tuple[bool, PipelineCheckRecord]:
    """Return (is_complete, check record)."""
    if is_partial:
        check = PipelineCheckRecord(
            name="completeness",
            status="warning",
            message=reason
            or "Current period is incomplete. Comparing like with like or flagging partial data.",
            details={"is_complete": False},
        )
        return False, check

    check = PipelineCheckRecord(
        name="completeness",
        status="pass",
        message="Window data is complete and comparable.",
        details={"is_complete": True},
    )
    return True, check
