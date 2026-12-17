from typing import Any, Literal

from pydantic import BaseModel


class ExplainInputs(BaseModel):
    """Normalized inputs for ExplainEngine.run_from_data."""

    metric_name: str
    metric_type: Literal["additive", "ratio"]
    time_grain: str
    baseline_start: str
    baseline_end: str
    current_start: str
    current_end: str
    baseline_value: float
    current_value: float
    dimension_data: dict[str, dict[str, Any]]
    history_deltas: list[float]
    is_partial: bool = False
    partial_reason: str | None = None
    weekday_effect_share: float = 0.0
    two_way_data: dict[tuple[str, str], dict[str, Any]] | None = None
    dimension_summaries: dict[str, dict[str, Any]] | None = None
    min_rows: int = 20


def build_explain_inputs(
    *,
    metric_name: str,
    metric_type: Literal["additive", "ratio"],
    time_grain: str,
    baseline_start: str,
    baseline_end: str,
    current_start: str,
    current_end: str,
    baseline_value: float,
    current_value: float,
    dimension_data: dict[str, dict[str, Any]],
    history_deltas: list[float],
    is_partial: bool = False,
    partial_reason: str | None = None,
    weekday_effect_share: float = 0.0,
    two_way_data: dict[tuple[str, str], dict[str, Any]] | None = None,
    dimension_summaries: dict[str, dict[str, Any]] | None = None,
    min_rows: int = 20,
) -> ExplainInputs:
    """Shared builder for ExplainEngine inputs used by both stream_explain and eval/runner.py."""
    return ExplainInputs(
        metric_name=metric_name,
        metric_type=metric_type,
        time_grain=time_grain,
        baseline_start=baseline_start,
        baseline_end=baseline_end,
        current_start=current_start,
        current_end=current_end,
        baseline_value=baseline_value,
        current_value=current_value,
        dimension_data=dimension_data,
        history_deltas=history_deltas,
        is_partial=is_partial,
        partial_reason=partial_reason,
        weekday_effect_share=weekday_effect_share,
        two_way_data=two_way_data,
        dimension_summaries=dimension_summaries,
        min_rows=min_rows,
    )
