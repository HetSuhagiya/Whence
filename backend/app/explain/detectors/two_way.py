"""Detector: two_way.

Spec: greedy search over supplied two-dimension grids for the single combination
that explains at least TWO_WAY_TARGET_SHARE of the total change with enough rows.
If found it is reported as top_drill and, at TWO_WAY_PROMOTE_SHARE or more, is
promoted to lead driver. A two-way share of at least HIGH_DRILL_SHARE can give
High confidence (rule H1).
"""

import uuid
from typing import Any

from app.explain.config import TWO_WAY_TARGET_SHARE
from app.explain.models import DrillFinding, PipelineCheckRecord


def _scan_grid(
    dim_a: str,
    dim_b: str,
    grid: dict[str, Any],
    total_delta: float,
    min_rows: int,
    target_share: float,
    best: DrillFinding | None,
) -> DrillFinding | None:
    base_vals = grid.get("baseline", {})
    curr_vals = grid.get("current", {})
    counts = grid.get("counts", {})
    for combo_key, curr_val in curr_vals.items():
        base_val = base_vals.get(combo_key, 0.0)
        delta = curr_val - base_val
        share = delta / total_delta
        curr_cnt = counts.get(combo_key, 0)
        base_cnt = int(base_val)
        if max(curr_cnt, base_cnt) >= min_rows and share >= target_share:
            val_a, val_b = combo_key if isinstance(combo_key, tuple) else (str(combo_key), "")
            finding = DrillFinding(
                id=str(uuid.uuid4()),
                dimensions=[dim_a, dim_b],
                segment_values={dim_a: str(val_a), dim_b: str(val_b)},
                current_value=round(curr_val, 4),
                baseline_value=round(base_val, 4),
                contribution_amount=round(delta, 4),
                share_of_change=round(share, 4),
                depth=2,
                row_count=max(curr_cnt, base_cnt),
            )
            if best is None or abs(finding.share_of_change) > abs(best.share_of_change):
                best = finding
    return best


def detect_two_way(
    two_way_data: dict[tuple[str, str], dict[str, Any]] | None,
    total_delta: float,
    min_rows: int = 20,
    target_share: float = TWO_WAY_TARGET_SHARE,
) -> tuple[DrillFinding | None, PipelineCheckRecord]:
    if not two_way_data or abs(total_delta) < 1e-9:
        check = PipelineCheckRecord(
            name="two_way_drill",
            status="pass",
            message="No two-way drill required or data unavailable.",
        )
        return None, check

    best_finding: DrillFinding | None = None
    for (dim_a, dim_b), grid in two_way_data.items():
        best_finding = _scan_grid(
            dim_a, dim_b, grid, total_delta, min_rows, target_share, best_finding
        )

    if best_finding:
        check = PipelineCheckRecord(
            name="two_way_drill",
            status="pass",
            message=f"Two-way drill found segment {best_finding.segment_values} explaining {best_finding.share_of_change * 100:.1f}% of change.",
            details=best_finding.model_dump(),
        )
    else:
        check = PipelineCheckRecord(
            name="two_way_drill",
            status="pass",
            message="No two-way segment reached the 60% concentration threshold.",
        )
    return best_finding, check
