"""The dashboard's driver SQL must run on a real engine with the numerators the semantic layer stores."""

import pytest

from app.adapters.duckdb_adapter import DuckDBAdapter
from app.dashboards.explain_inputs import period_aggregate

PERIOD = "CAST(dt AS VARCHAR)"


@pytest.mark.parametrize(
    ("metric", "expected"),
    [
        ("SUM(price)", "SUM(CASE WHEN {c} THEN price END)"),
        ("COUNT(DISTINCT order_id)", "COUNT(DISTINCT CASE WHEN {c} THEN order_id END)"),
        ("COUNT(order_item_id)", "COUNT(CASE WHEN {c} THEN order_item_id END)"),
        ("price", "SUM(CASE WHEN {c} THEN price ELSE 0 END)"),
    ],
)
def test_period_aggregate_never_nests_aggregates(metric: str, expected: str) -> None:
    cond = f"{PERIOD} LIKE '2026-01-02%'"
    assert period_aggregate(metric, PERIOD, "2026-01-02") == expected.format(c=cond)


@pytest.mark.parametrize("metric", ["SUM(price)", "COUNT(DISTINCT order_id)", "price"])
async def test_driver_query_runs_on_duckdb_and_returns_period_values(metric: str) -> None:
    ad = DuckDBAdapter(":memory:")
    ad.get_connection().execute(
        "CREATE TABLE t AS SELECT * FROM (VALUES "
        "(DATE '2026-01-01','A',1,10.0),(DATE '2026-01-01','A',2,20.0),(DATE '2026-01-02','A',3,5.0),"
        "(DATE '2026-01-02','B',4,7.0)) v(dt, cat, order_id, price)"
    )
    cur = period_aggregate(metric, PERIOD, "2026-01-02")
    base = period_aggregate(metric, PERIOD, "2026-01-01")
    res = await ad.run(
        f"SELECT cat, COALESCE({cur},0) AS cur_val, COALESCE({base},0) AS base_val FROM t GROUP BY 1 ORDER BY 1"
    )
    by = {r["cat"]: (float(r["cur_val"]), float(r["base_val"])) for r in res.rows}
    expected = {
        "SUM(price)": {"A": (5.0, 30.0), "B": (7.0, 0.0)},
        "COUNT(DISTINCT order_id)": {"A": (1.0, 2.0), "B": (1.0, 0.0)},
        "price": {"A": (5.0, 30.0), "B": (7.0, 0.0)},
    }[metric]
    assert by == expected
