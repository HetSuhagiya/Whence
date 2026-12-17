"""End-to-end Explain latency: stream_explain wall time including the warehouse queries.

Real DuckDB (200k rows, 90 days, 3 dimensions) and a mocked BigQuery adapter with a stated
per-query latency. Not engine-only: this is what a user waits for (minus the LLM narrative,
which is stubbed here and measured separately in production).

    PYTHONPATH=backend .venv/bin/python3 -m eval.e2e_latency
"""

import asyncio
import json
import random
import statistics
import time
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

from app.adapters.duckdb_adapter import DuckDBAdapter
from app.dashboards.models import ExplainRequest
from app.dashboards.service import DashboardService


def _build_duckdb(rows: int = 200_000) -> DuckDBAdapter:
    rng = random.Random(7)
    ad = DuckDBAdapter(":memory:")
    conn = ad.get_connection()
    conn.execute("CREATE TABLE t (dt DATE, category VARCHAR, state VARCHAR, src VARCHAR, price DOUBLE)")
    cats, states, srcs = ["A", "B", "C", "D", "E"], ["CA", "NY", "TX", "FL", "IL"], ["g", "p", "d", "e", "s"]
    data = [
        (f"2026-0{1 + i % 3}-{1 + (i // 3) % 28:02d}", rng.choice(cats), rng.choice(states), rng.choice(srcs), rng.uniform(5, 200))
        for i in range(rows)
    ]
    conn.executemany("INSERT INTO t VALUES (?,?,?,?,?)", data)
    return ad


class LatencyAdapter:
    """Wraps an adapter and adds a fixed per-query latency (mocked BigQuery round trip)."""

    def __init__(self, inner: Any, latency_s: float) -> None:
        self.inner, self.latency_s, self.calls = inner, latency_s, 0

    async def run(self, sql: str) -> Any:
        self.calls += 1
        await asyncio.sleep(self.latency_s)
        return await self.inner.run(sql)


async def _once(adapter: Any) -> float:
    svc = DashboardService()
    dims = [
        SimpleNamespace(name=n, expression=n, column_expression=n, exclude_from_explanation=False, dimension_type="categorical")
        for n in ("category", "state", "src")
    ]
    model = SimpleNamespace(
        dimensions=dims,
        metrics=[SimpleNamespace(name="revenue", metric_type="additive", numerator_expr="SUM(price)", description="")],
        primary_time_column="dt",
        table_name="t",
    )
    chart = SimpleNamespace(id="c", title="t", chart_spec=SimpleNamespace(metric="revenue", time_grain="day"))
    dash = SimpleNamespace(charts=[chart], model_id="m", connection_id="x")
    rows = [{"period": f"2026-02-{i + 1:02d}", "metric_value": 1000.0 + 50 * (i % 5)} for i in range(28)]
    rows[-1]["metric_value"] = 700.0
    narr = MagicMock()
    narr.model_dump.return_value = {}
    with (
        patch.object(svc, "get_dashboard", return_value=dash),
        patch.object(svc, "run_chart", new=AsyncMock(return_value={"rows": rows})),
        patch("app.dashboards.service.semantic_service.get_model", return_value=model),
        patch("app.dashboards.service.semantic_service.get_adapter_for_connection", return_value=adapter),
        patch("app.dashboards.service.narrative_service.generate_narrative", new=AsyncMock(return_value=narr)),
    ):
        t0 = time.perf_counter()
        async for chunk in svc.stream_explain("d", "c", ExplainRequest(target_point=rows[-1]["period"])):
            if chunk.startswith("data: ") and json.loads(chunk[6:]).get("event") == "error":
                raise RuntimeError(chunk)
        return (time.perf_counter() - t0) * 1000.0


async def main() -> None:
    duck = _build_duckdb()
    configs = [("DuckDB demo, 200k rows (real SQL)", duck, 0.0), ("mocked BigQuery, 300 ms/query", duck, 0.3), ("mocked BigQuery, 1000 ms/query", duck, 1.0)]
    print(f"{'Configuration':<40} {'queries':>8} {'p50 ms':>9} {'max ms':>9}")
    for name, inner, lat in configs:
        wrapped = LatencyAdapter(inner, lat)
        times = [await _once(wrapped) for _ in range(5)]
        print(f"{name:<40} {wrapped.calls // 5:>8} {statistics.median(times):>9.0f} {max(times):>9.0f}")


if __name__ == "__main__":
    asyncio.run(main())
