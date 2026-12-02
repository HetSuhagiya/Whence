"""Does the dashboard Explain path (stream_explain) give the same answer as the engine path
the benchmark uses (build_explain_inputs -> run_from_data) on the planted scenarios?

A fake warehouse adapter serves each scenario's generated segment data through the SQL the
dashboard actually issues. Scenarios the dashboard path cannot reproduce are listed in
KNOWN_GAPS with the reason; they are strict xfails so a fix flips them to a failure to update.
"""

import json
import re
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from eval.bench import load_sets
from eval.generator import generate_scenario_data

from app.dashboards.models import ExplainRequest
from app.dashboards.service import DashboardService
from app.explain.engine import ExplainEngine
from app.explain.inputs import build_explain_inputs

SCENARIOS, SEEDS = load_sets()
BY_ID = {s["id"]: s for s in SCENARIOS}
PARITY_SEEDS = [42, 104729, 224737, 349759, 482711, 591558]

# scenario id -> why the dashboard path differs from the engine path today
KNOWN_GAPS = {
    "scenario_4_tracking_break": "tracking-break scenario sets metric over source orders; fake warehouse maps revenue only",
    "scenario_8_weekday_dip_control": "dashboard path never passes weekday_effect_share, so seasonality never runs",
    "scenario_9_partial_day": "dashboard path never passes is_partial, so partial periods are never detected",
    "scenario_11_low_support_spike": "dashboard uses min_rows=10, benchmark 20: a 12-row segment is not low support in the product",
    "scenario_N4_duplicate_load": "a +14.3% duplicate load cannot be detected from aggregates (only an exact 2x daily duplicate can)",
}
RATIO_SCENARIOS = {s["id"] for s in SCENARIOS if s["metric_type"] == "ratio"}


class FakeAdapter:
    """Serves generated segment data for the dashboard's breakdown and two-way queries."""

    def __init__(self, data: dict[str, Any]) -> None:
        self.data = data

    async def run(self, sql: str) -> Any:
        if "as seg_b" in sql:
            grids = self.data.get("two_way_data") or {}
            pair = (
                re.search(r"col_(\w+) as seg_a", sql).group(1),  # type: ignore[union-attr]
                re.search(r"col_(\w+) as seg_b", sql).group(1),  # type: ignore[union-attr]
            )
            rows: list[dict[str, Any]] = []
            for grid in [grids[pair]] if pair in grids else []:
                for key, cur in grid["current"].items():
                    rows.append(
                        {
                            "seg_a": key[0],
                            "seg_b": key[1],
                            "cur_val": cur,
                            "base_val": grid["baseline"].get(key, 0.0),
                            "cur_rows": grid["counts"].get(key, 0),
                        }
                    )
            return SimpleNamespace(rows=rows)
        dim = re.search(r"col_(\w+) as segment", sql).group(1)  # type: ignore[union-attr]
        d = self.data["dimension_data"][dim]
        keys = sorted(set(d["baseline_values"]) | set(d["current_values"]))
        rows = [
            {
                "segment": k,
                "cur_val": d["current_values"].get(k, 0.0),
                "base_val": d["baseline_values"].get(k, 0.0),
                "cur_rows": d["current_counts"].get(k, 0),
                "base_rows": d["baseline_counts"].get(k, 0),
            }
            for k in keys
        ]
        return SimpleNamespace(rows=rows)


def _chart_rows(data: dict[str, Any]) -> list[dict[str, Any]]:
    """History series whose last step is baseline -> current and earlier steps are the history."""
    values = [data["baseline_val"]]
    for delta in reversed(data["history_deltas"]):
        values.insert(0, values[0] - delta)
    values.append(data["current_val"])
    return [{"period": f"2026-01-{i + 1:02d}", "metric_value": v} for i, v in enumerate(values)]


async def _dashboard_evidence(data: dict[str, Any], sc: dict[str, Any]) -> dict[str, Any]:
    svc = DashboardService()
    dims = [
        SimpleNamespace(
            name=name,
            expression=f"col_{name}",
            column_expression=f"col_{name}",
            exclude_from_explanation=False,
            dimension_type="categorical",
        )
        for name in data["dimension_data"]
    ]
    model = SimpleNamespace(
        dimensions=dims,
        metrics=[
            SimpleNamespace(
                name=sc["metric"], metric_type="additive", numerator_expr="SUM(x)", description=""
            )
        ],
        primary_time_column="dt",
        table_name="t",
    )
    chart = SimpleNamespace(
        id="c1", title="t", chart_spec=SimpleNamespace(metric=sc["metric"], time_grain="day")
    )
    dash = SimpleNamespace(charts=[chart], model_id="m", connection_id="conn")
    rows = _chart_rows(data)
    narrative = MagicMock()
    narrative.model_dump.return_value = {}
    with (
        patch.object(svc, "get_dashboard", return_value=dash),
        patch.object(svc, "run_chart", new=AsyncMock(return_value={"rows": rows})),
        patch("app.dashboards.service.semantic_service.get_model", return_value=model),
        patch(
            "app.dashboards.service.semantic_service.get_adapter_for_connection",
            return_value=FakeAdapter(data),
        ),
        patch(
            "app.dashboards.service.narrative_service.generate_narrative",
            new=AsyncMock(return_value=narrative),
        ),
    ):
        async for chunk in svc.stream_explain(
            "d", "c1", ExplainRequest(target_point=rows[-1]["period"])
        ):
            if chunk.startswith("data: "):
                event = json.loads(chunk[6:])
                if event.get("event") == "completed":
                    return event["evidence"]
                if event.get("event") == "error":
                    raise AssertionError(event["message"])
    raise AssertionError("no completed event")


def _engine_evidence(data: dict[str, Any], sc: dict[str, Any]) -> dict[str, Any]:
    inputs = build_explain_inputs(
        metric_name=sc["metric"],
        metric_type=sc["metric_type"],
        time_grain="week",
        baseline_start="a",
        baseline_end="b",
        current_start="c",
        current_end="d",
        baseline_value=data["baseline_val"],
        current_value=data["current_val"],
        dimension_data=data["dimension_data"],
        history_deltas=data["history_deltas"],
        is_partial=data["is_partial"],
        partial_reason=data["partial_reason"],
        weekday_effect_share=data["weekday_effect_share"],
        two_way_data=data.get("two_way_data"),
        dimension_summaries=data.get("dimension_summaries"),
        min_rows=20,
    )
    return ExplainEngine().run_from_data(**inputs.model_dump()).model_dump(mode="json")


def _summary(ev: dict[str, Any]) -> dict[str, Any]:
    return {
        "confidence": ev["confidence"],
        "is_broad_based": ev["is_broad_based"],
        "drivers": [
            (d["dimension"], d["segment_value"], round(d["share_of_change"], 2))
            for d in ev["drivers"][:5]
        ],
        "top_drill": (ev["top_drill"] or {}).get("segment_values"),
        "dq": sorted(i["issue_type"] for i in ev["data_quality_issues"]),
    }


ADDITIVE_IDS = [s["id"] for s in SCENARIOS if s["id"] not in RATIO_SCENARIOS]


@pytest.mark.parametrize("seed", PARITY_SEEDS)
@pytest.mark.parametrize("sid", ADDITIVE_IDS)
async def test_dashboard_path_matches_engine_path(sid: str, seed: int) -> None:
    if sid in KNOWN_GAPS:
        pytest.xfail(KNOWN_GAPS[sid])
    sc = BY_ID[sid]
    data = generate_scenario_data(sc, seed=seed)
    dashboard = _summary(await _dashboard_evidence(data, sc))
    engine = _summary(_engine_evidence(data, sc))
    assert dashboard == engine


async def test_two_way_finding_appears_through_dashboard_path() -> None:
    sc = BY_ID["scenario_N2_two_way_segment"]
    data = generate_scenario_data(sc, seed=42)
    ev = await _dashboard_evidence(data, sc)
    assert ev["top_drill"] is not None
    assert ev["top_drill"]["segment_values"] == {
        "state": "California",
        "traffic_source": "Paid Search",
    }


async def test_null_spike_flag_appears_through_dashboard_path() -> None:
    sc = BY_ID["scenario_N5_null_spike"]
    data = generate_scenario_data(sc, seed=42)
    ev = await _dashboard_evidence(data, sc)
    assert "null_spike" in [i["issue_type"] for i in ev["data_quality_issues"]]
    assert ev["confidence"] == "Low"


async def test_exact_daily_duplicate_load_flag_appears_through_dashboard_path() -> None:
    """The one duplicate shape the dashboard can prove from aggregates: a day loaded twice (2.0x)."""
    sc = BY_ID["scenario_N4_duplicate_load"]
    data = generate_scenario_data(sc, seed=42)
    for dim in data["dimension_data"].values():
        for key in ("current_values", "current_counts"):
            dim[key] = {k: v * (2.0 / 1.143) for k, v in dim[key].items()}
    data["current_val"] = data["baseline_val"] * 2.0
    for dim in data["dimension_data"].values():
        dim["baseline_counts"] = {k: max(60, v) for k, v in dim["baseline_counts"].items()}
        dim["current_counts"] = {k: v * 1 for k, v in dim["baseline_counts"].items()}
        dim["current_counts"] = {k: 2 * v for k, v in dim["baseline_counts"].items()}
    ev = await _dashboard_evidence(data, sc)
    assert "duplicate_jump" in [i["issue_type"] for i in ev["data_quality_issues"]]
    assert ev["confidence"] == "Low"
