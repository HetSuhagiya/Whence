"""Golden-set loader, runner and report.

Cases live in eval/golden/*.yaml. Every run goes through build_explain_inputs and
ExplainEngine.run_from_data, the same input path stream_explain uses.

    PYTHONPATH=backend .venv/bin/python3 -m eval.golden_runner              # fixtures + recorded Olist
    PYTHONPATH=backend .venv/bin/python3 -m eval.golden_runner --connection-id <id>   # live Olist
"""

import argparse
import asyncio
import json
import sys
from pathlib import Path
from typing import Any

import yaml

from app.explain.engine import ExplainEngine
from app.explain.inputs import build_explain_inputs

GOLDEN_DIR = Path(__file__).parent / "golden"
RECORDED_OLIST = Path(__file__).parent / "results" / "olist_real_data_results.json"
REQUIRED_FIELDS = ("id", "source", "metric", "window", "baseline", "expected", "status", "notes")


class GoldenCaseError(ValueError):
    pass


def load_case(path: Path) -> dict[str, Any]:
    case = yaml.safe_load(path.read_text(encoding="utf-8"))
    case["_path"] = str(path)
    missing = [f for f in REQUIRED_FIELDS if f not in case]
    if missing:
        raise GoldenCaseError(f"{path.name}: missing fields {missing}")
    exp = case["expected"]
    if exp is not None and exp != "none" and not (isinstance(exp, dict) and "top_drivers" in exp):
        raise GoldenCaseError(f"{path.name}: expected must be null, 'none' or {{top_drivers: [...]}}")
    if case["status"] == "labelled" and exp is None:
        raise GoldenCaseError(f"{path.name}: labelled case needs an expected answer")
    return case


def load_cases(directory: Path = GOLDEN_DIR) -> list[dict[str, Any]]:
    return [load_case(p) for p in sorted(directory.glob("*.yaml"))]


def summarise_evidence(ev: Any) -> dict[str, Any]:
    return {
        "confidence": ev.confidence,
        "confidence_reason": ev.confidence_reason,
        "percent_change": ev.percent_change,
        "top_drivers": [
            {"dimension": d.dimension, "segment": d.segment_value, "share": d.share_of_change}
            for d in ev.drivers[:3]
        ],
    }


def run_fixture(case: dict[str, Any]) -> dict[str, Any]:
    from eval.generator import generate_scenario_data

    _, scenario_id, seed = case["source"].split(":")
    scenarios = json.loads((Path(__file__).parent / "scenarios" / "v1.json").read_text())["scenarios"]
    sc = next(s for s in scenarios if s["id"] == scenario_id)
    data = generate_scenario_data(sc, seed=int(seed))
    inputs = build_explain_inputs(
        metric_name=case["metric"],
        metric_type=sc["metric_type"],
        time_grain=case["window"]["grain"],
        baseline_start=case["baseline"]["start"],
        baseline_end=case["baseline"]["end"],
        current_start=case["window"]["start"],
        current_end=case["window"]["end"],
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
    return summarise_evidence(ExplainEngine().run_from_data(**inputs.model_dump()))


def run_recorded_olist(case: dict[str, Any]) -> dict[str, Any] | None:
    if not RECORDED_OLIST.exists():
        return None
    for rec in json.loads(RECORDED_OLIST.read_text(encoding="utf-8")):
        if rec["name"] == case.get("recorded_name"):
            return {
                "confidence": rec["confidence"],
                "confidence_reason": rec["confidence_reason"],
                "percent_change": float(rec["percent_change"].rstrip("%")),
                "top_drivers": [
                    {"dimension": d["dimension"], "segment": d["segment"], "share": d["share"]}
                    for d in rec["top_drivers"]
                ],
                "note": "recorded artifact (not re-run)",
            }
    return None


async def run_live_olist(case: dict[str, Any], connection_id: str) -> dict[str, Any]:
    from app.semantic.service import semantic_service
    from eval.run_olist_real_data import fetch_history_deltas, fetch_week_data

    adapter = semantic_service.get_adapter_for_connection(connection_id)
    b0, b1 = case["baseline"]["start"], case["baseline"]["end"]
    c0, c1 = case["window"]["start"], case["window"]["end"]
    b = await fetch_week_data(adapter, b0, b1)
    c = await fetch_week_data(adapter, c0, c1)
    hist = await fetch_history_deltas(adapter, c0, limit=26)
    dims = {
        "category": {
            "baseline_values": b["category_rev"],
            "current_values": c["category_rev"],
            "baseline_counts": b["category_ord"],
            "current_counts": c["category_ord"],
        },
        "state": {
            "baseline_values": b["state_rev"],
            "current_values": c["state_rev"],
            "baseline_counts": b["state_ord"],
            "current_counts": c["state_ord"],
        },
    }
    inputs = build_explain_inputs(
        metric_name=case["metric"],
        metric_type="additive",
        time_grain=case["window"]["grain"],
        baseline_start=b0,
        baseline_end=b1,
        current_start=c0,
        current_end=c1,
        baseline_value=b["revenue"],
        current_value=c["revenue"],
        dimension_data=dims,
        history_deltas=hist,
        min_rows=15,
    )
    return summarise_evidence(ExplainEngine().run_from_data(**inputs.model_dump()))


def judge(case: dict[str, Any], result: dict[str, Any] | None) -> str:
    if result is None:
        return "NO RESULT"
    exp = case["expected"]
    if exp is None:
        return "UNLABELLED"
    if exp == "none":
        return "MATCH" if result["confidence"] == "Low" else "MISMATCH"
    wanted = {str(x).lower() for x in exp["top_drivers"]}
    got = {d["segment"].lower() for d in result["top_drivers"]}
    return "MATCH" if wanted <= got else "MISMATCH"


def run_feedback_snapshot(case: dict[str, Any]) -> dict[str, Any] | None:
    snap = Path(case["_path"]).with_suffix(".evidence.json")
    if not snap.exists():
        return None
    ev = json.loads(snap.read_text(encoding="utf-8"))
    return {
        "confidence": ev.get("confidence", ""),
        "confidence_reason": ev.get("confidence_reason", ""),
        "percent_change": float(ev.get("percent_change", 0.0)),
        "top_drivers": [
            {"dimension": d.get("dimension", ""), "segment": d["segment_value"], "share": d.get("share_of_change")}
            for d in (ev.get("drivers") or [])[:3]
        ],
        "note": "stored Evidence snapshot (not re-run: inputs are not stored)",
    }


def run_case(case: dict[str, Any], connection_id: str | None = None) -> dict[str, Any] | None:
    src = case["source"]
    if src.startswith("fixture:"):
        return run_fixture(case)
    if src.startswith("feedback:"):
        return run_feedback_snapshot(case)
    if src == "olist":
        if connection_id:
            return asyncio.run(run_live_olist(case, connection_id))
        return run_recorded_olist(case)
    raise GoldenCaseError(f"{case['id']}: unknown source {src!r}")


def format_report(rows: list[tuple[dict[str, Any], dict[str, Any] | None, str]]) -> str:
    out = []
    for case, result, verdict in rows:
        exp = case["expected"]
        exp_txt = "(unlabelled)" if exp is None else ("none" if exp == "none" else ", ".join(map(str, exp["top_drivers"])))
        out.append(f"[{verdict}] {case['id']}  ({case['window']['start']}..{case['window']['end']})")
        out.append(f"    expected : {exp_txt}")
        if result:
            drv = ", ".join(f"{d['segment']} ({d['share']})" for d in result["top_drivers"]) or "-"
            out.append(f"    engine   : {result['confidence']}, {result['percent_change']:+.1f}%, top: {drv}")
            out.append(f"    why      : {result['confidence_reason']}")
            if result.get("note"):
                out.append(f"    note     : {result['note']}")
        else:
            out.append("    engine   : no result (needs --connection-id or a recorded artifact)")
        out.append(f"    notes    : {case['notes'].strip()}")
    counts: dict[str, int] = {}
    for _, _, v in rows:
        counts[v] = counts.get(v, 0) + 1
    out.append("\nSUMMARY: " + ", ".join(f"{k}={v}" for k, v in sorted(counts.items())))
    return "\n".join(out)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--connection-id")
    ap.add_argument("--dir", type=Path, default=GOLDEN_DIR)
    args = ap.parse_args()
    rows = []
    for case in load_cases(args.dir):
        result = run_case(case, args.connection_id)
        rows.append((case, result, judge(case, result)))
    print(format_report(rows))
    return 1 if any(v == "MISMATCH" for _, _, v in rows) else 0


if __name__ == "__main__":
    sys.exit(main())
