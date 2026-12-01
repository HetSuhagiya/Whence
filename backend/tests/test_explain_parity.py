import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.dashboards.models import ExplainRequest
from app.dashboards.service import DashboardService
from app.explain.engine import ExplainEngine


def test_short_history_no_padding_and_capped_confidence() -> None:
    """(a) With 3 periods of history, engine skips noise check, says so, and caps confidence."""
    engine = ExplainEngine()
    ev = engine.run_from_data(
        metric_name="revenue",
        metric_type="additive",
        time_grain="day",
        baseline_start="2024-01-01",
        baseline_end="2024-01-01",
        current_start="2024-01-02",
        current_end="2024-01-02",
        baseline_value=100.0,
        current_value=150.0,
        history_deltas=[5.0, 10.0],
        dimension_data={"region": {"current": {"US": 150.0}, "baseline": {"US": 100.0}}},
    )
    assert ev.confidence in ("Low", "Medium")
    assert "Insufficient history" in str(ev.checks_run)


@pytest.mark.asyncio
async def test_no_prior_period_returns_plain_error() -> None:
    """(b) With no prior period, stream_explain emits plain error and no synthetic values."""
    svc = DashboardService()
    with (
        patch.object(svc, "get_dashboard", return_value=MagicMock(
            connection_id="conn1",
            charts=[MagicMock(id="c1", model_id="m1", metric="rev", time_grain="day")]
        )),
        patch.object(svc, "run_chart", new=AsyncMock(return_value={"rows": [{"period": "2024-01-01", "metric_value": 100.0}]})),
        patch("app.dashboards.service.semantic_service.get_model", return_value=MagicMock(
            connection_id="conn1", primary_time_column="dt", table_name="orders", dimensions=[], metrics=[]
        )),
        patch("app.dashboards.service.semantic_service.get_adapter_for_connection", return_value=MagicMock()),
    ):
        events = []
        async for chunk in svc.stream_explain("d1", "c1", ExplainRequest(target_point="2024-01-01")):
            if chunk.startswith("data: "):
                events.append(json.loads(chunk[6:]))
        assert any(e.get("event") == "error" and "Not enough history" in e.get("message", "") for e in events)
