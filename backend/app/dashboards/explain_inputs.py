"""Derive the optional engine inputs (dimension summaries, two-way grid, duplicate-load flag)
from the same warehouse results the dashboard Explain path already fetches.

Before engine 1.1 the dashboard passed none of these, so the null-spike, duplicate-load and
two-way checks never ran in the product (they ran only in the eval harness).
"""

from typing import Any

NULL_LABELS = {"NONE", "NULL", ""}
DUPLICATE_RATIO = 2.0
DUPLICATE_TOLERANCE = 0.02  # rows and value must both be 2.0x +/- 2%
DUPLICATE_MIN_ROWS = 50


def null_share(rows_by_segment: dict[str, int]) -> float:
    """Share of rows whose segment is NULL/empty."""
    total = sum(rows_by_segment.values())
    if total <= 0:
        return 0.0
    nulls = sum(n for seg, n in rows_by_segment.items() if str(seg).upper() in NULL_LABELS)
    return nulls / total


def _is_doubled(ratio: float) -> bool:
    return abs(ratio - DUPLICATE_RATIO) <= DUPLICATE_RATIO * DUPLICATE_TOLERANCE


def duplicate_load_suspected(
    baseline_value: float, current_value: float, dimension_data: dict[str, dict[str, Any]]
) -> bool:
    """Heuristic: the period's rows AND its value are both 2.0x the previous period (+/- 2%).

    The warehouse model has no row key to prove a duplicate load, so this is deliberately
    narrow. A false positive only makes the answer Low confidence (no cause is claimed).
    """
    if baseline_value <= 0 or not dimension_data:
        return False
    if not _is_doubled(current_value / baseline_value):
        return False
    for ddata in dimension_data.values():
        rows_b = sum(ddata.get("rows_baseline", {}).values())
        rows_c = sum(ddata.get("rows_current", {}).values())
        if rows_b >= DUPLICATE_MIN_ROWS and not _is_doubled(rows_c / rows_b):
            return False
    return True


def build_dimension_summaries(
    dimension_data: dict[str, dict[str, Any]], baseline_value: float, current_value: float
) -> dict[str, dict[str, Any]]:
    summaries: dict[str, dict[str, Any]] = {
        dim: {
            "baseline_null_pct": null_share(d.get("rows_baseline", {})),
            "current_null_pct": null_share(d.get("rows_current", {})),
        }
        for dim, d in dimension_data.items()
    }
    summaries["_meta"] = {
        "is_duplicate_load": duplicate_load_suspected(baseline_value, current_value, dimension_data)
    }
    return summaries


def build_two_way_grid(rows: list[dict[str, Any]]) -> dict[str, dict[tuple[str, str], Any]]:
    """Rows from the two-dimension query -> the grid layout step_two_way_drill expects."""
    grid: dict[str, dict[tuple[str, str], Any]] = {"baseline": {}, "current": {}, "counts": {}}
    for r in rows:
        key = (str(r["seg_a"]), str(r["seg_b"]))
        grid["baseline"][key] = float(r.get("base_val", 0.0))
        grid["current"][key] = float(r.get("cur_val", 0.0))
        grid["counts"][key] = int(r.get("cur_rows", 0))
    return grid
