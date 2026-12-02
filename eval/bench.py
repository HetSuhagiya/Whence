"""Engine v1 benchmark lock.

Runs every versioned scenario over a sealed release seed set through
`build_explain_inputs` + `ExplainEngine.run_from_data` (the same inputs the
dashboard's stream_explain builds), computes the engine targets with Wilson
intervals, and compares against docs/engine_baseline.json.

    make engine-bench          # run, print the report
    make engine-check          # run and fail if any metric is worse than baseline
    python -m eval.bench --update-baseline   # only per the change policy
"""

import argparse
import json
import statistics
import sys
import time
from pathlib import Path
from typing import Any

from app.explain.config import ENGINE_VERSION
from app.explain.engine import ExplainEngine
from app.explain.inputs import build_explain_inputs
from eval.generator import generate_scenario_data
from eval.stats_utils import wilson_score_interval

ROOT = Path(__file__).resolve().parent
BASELINE_PATH = ROOT.parent / "docs" / "engine_baseline.json"
SCENARIOS_PATH = ROOT / "scenarios" / "v1.json"
SEEDS_PATH = ROOT / "seeds.json"

# Targets from docs/ENGINE_SPEC.md section 3. direction: "min" = rate must be >= value,
# "max_upper" = the 95% Wilson UPPER bound must be <= value, "max" = rate must be <= value.
TARGETS: list[dict[str, Any]] = [
    {"id": "T1", "name": "Wrong High (upper 95% bound over all runs)", "metric": "wrong_high", "kind": "max_upper", "value": 0.019, "min_n": 200},
    {"id": "T2", "name": "Noise false alarms", "metric": "noise_false_alarm", "kind": "max", "value": 0.02},
    {"id": "T3", "name": "Top-1 hit, planted effect >= 20%", "metric": "top1_ge20", "kind": "min", "value": 0.95},
    {"id": "T4", "name": "Top-3 hit, planted effect >= 10%", "metric": "top3_ge10", "kind": "min", "value": 0.95},
    {"id": "T5", "name": "Controls correctly declined", "metric": "controls_declined", "kind": "min", "value": 1.0},
    {"id": "T6", "name": "High confidence right", "metric": "high_precision", "kind": "min", "value": 0.99},
    {"id": "T7", "name": "Medium confidence right", "metric": "medium_precision", "kind": "min", "value": 0.90},
    {"id": "T8", "name": "Broad decline declined (Low confidence)", "metric": "no_driver_declined", "kind": "min", "value": 0.95},
]


def top1_top3(sc: dict[str, Any], ev: Any) -> tuple[bool, bool]:
    """Same hit definitions as eval/runner.py so numbers stay comparable."""
    expected = sc.get("expected_top_drivers", [])
    drivers = ev.drivers
    if "rate_effect" in expected:
        top = drivers[0] if drivers else None
        ok = bool(top and abs(top.rate_effect or 0.0) >= abs(top.mix_effect or 0.0))
        return ok, ok
    if "mix_effect" in expected:
        top = drivers[0] if drivers else None
        ok = bool(top and abs(top.mix_effect or 0.0) >= abs(top.rate_effect or 0.0))
        return ok, ok
    if sc.get("is_control") or not expected:
        ok = ev.confidence == "Low"
        return ok, ok
    top1 = bool(drivers and drivers[0].segment_value in expected)
    top3 = any(d.segment_value in expected for d in drivers[:3])
    return top1, top3


def run_one(sc: dict[str, Any], seed: int, engine: ExplainEngine) -> dict[str, Any]:
    data = generate_scenario_data(sc, seed=seed)
    inputs = build_explain_inputs(
        metric_name=sc["metric"],
        metric_type=sc["metric_type"],
        time_grain="week",
        baseline_start="2026-11-01",
        baseline_end="2026-11-07",
        current_start="2026-11-08",
        current_end="2026-11-14",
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
    t0 = time.perf_counter()
    ev = engine.run_from_data(**inputs.model_dump())
    latency_ms = (time.perf_counter() - t0) * 1000.0
    top1, top3 = top1_top3(sc, ev)
    kind = sc["kind"]
    names_driver = bool(ev.drivers)
    return {
        "scenario": sc["id"],
        "seed": seed,
        "kind": kind,
        "effect_size": sc["effect_size"],
        "expected_confidence": sc["expected_confidence"],
        "confidence": ev.confidence,
        "top1": top1,
        "top3": top3,
        "names_driver": names_driver,
        "top_driver": ev.drivers[0].segment_value if ev.drivers else None,
        "reason": ev.confidence_reason,
        "latency_ms": latency_ms,
    }


def _high_correct(r: dict[str, Any]) -> bool:
    return r["kind"] == "cause" and r["expected_confidence"] == "High" and r["top1"]


def _medium_correct(r: dict[str, Any]) -> bool:
    return (
        r["kind"] == "cause"
        and r["expected_confidence"] in ("High", "Medium")
        and r["top3"]
    )


def _rate(num: int, den: int) -> dict[str, Any]:
    low, high = wilson_score_interval(num, den)
    return {
        "k": num,
        "n": den,
        "rate": round(num / den, 4) if den else None,
        "wilson_low": low,
        "wilson_high": high,
    }


def compute_metrics(runs: list[dict[str, Any]]) -> dict[str, Any]:
    n = len(runs)
    highs = [r for r in runs if r["confidence"] == "High"]
    mediums = [r for r in runs if r["confidence"] == "Medium"]
    wrong_high = [r for r in highs if not _high_correct(r)]
    wrong_medium = [r for r in mediums if not _medium_correct(r)]
    controls = [r for r in runs if r["kind"] == "control"]
    noise = [r for r in runs if r["scenario"].endswith("noise_control")]
    cause_ge20 = [r for r in runs if r["kind"] == "cause" and r["effect_size"] >= 0.20]
    cause_ge10 = [r for r in runs if r["kind"] == "cause" and r["effect_size"] >= 0.10]
    no_driver = [r for r in runs if r["kind"] == "no_single_driver"]
    lat = sorted(r["latency_ms"] for r in runs)
    return {
        "n_runs": n,
        "wrong_high": _rate(len(wrong_high), n),
        "noise_false_alarm": _rate(sum(r["confidence"] != "Low" for r in noise), len(noise)),
        "control_false_alarm": _rate(sum(r["confidence"] != "Low" for r in controls), len(controls)),
        "top1_ge20": _rate(sum(r["top1"] for r in cause_ge20), len(cause_ge20)),
        "top3_ge10": _rate(sum(r["top3"] for r in cause_ge10), len(cause_ge10)),
        "controls_declined": _rate(sum(r["confidence"] == "Low" for r in controls), len(controls)),
        "high_precision": _rate(len(highs) - len(wrong_high), len(highs)),
        "medium_precision": _rate(len(mediums) - len(wrong_medium), len(mediums)),
        "no_driver_declined": _rate(
            sum(r["confidence"] == "Low" for r in no_driver), len(no_driver)
        ),
        # informational: the engine lists ranked movers even at Low; this counts runs where
        # it listed none (not a target, see ENGINE_SPEC known limitations)
        "no_driver_lists_nothing": _rate(
            sum(not r["names_driver"] for r in no_driver), len(no_driver)
        ),
        "latency_ms": {
            "p50": round(statistics.median(lat), 3),
            "p95": round(lat[int(0.95 * (len(lat) - 1))], 3),
            "max": round(lat[-1], 3),
        },
        "wrong_high_runs": [
            {k: r[k] for k in ("scenario", "seed", "confidence", "top_driver", "reason")}
            for r in wrong_high
        ],
        "wrong_medium_runs": [
            {k: r[k] for k in ("scenario", "seed", "confidence", "top_driver", "reason")}
            for r in wrong_medium
        ],
    }


def per_scenario(runs: list[dict[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for sid in dict.fromkeys(r["scenario"] for r in runs):
        rs = [r for r in runs if r["scenario"] == sid]
        dist: dict[str, int] = {}
        for r in rs:
            dist[r["confidence"]] = dist.get(r["confidence"], 0) + 1
        out[sid] = {
            "kind": rs[0]["kind"],
            "n": len(rs),
            "top1": sum(r["top1"] for r in rs),
            "top3": sum(r["top3"] for r in rs),
            "confidence": dict(sorted(dist.items())),
            "wrong_high": sum(r["confidence"] == "High" and not _high_correct(r) for r in rs),
        }
    return out


def evaluate_targets(metrics: dict[str, Any]) -> list[dict[str, Any]]:
    rows = []
    for t in TARGETS:
        m = metrics[t["metric"]]
        if m["n"] == 0:
            met, observed = False, None
        elif t["kind"] == "max_upper":
            observed = m["wilson_high"]
            met = observed <= t["value"] and m["n"] >= t.get("min_n", 0)
        elif t["kind"] == "max":
            observed = m["rate"]
            met = observed <= t["value"]
        else:
            observed = m["rate"]
            met = observed >= t["value"]
        rows.append({**t, "observed": observed, "k": m["k"], "n": m["n"], "met": met})
    return rows


def load_sets() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    scenarios = json.loads(SCENARIOS_PATH.read_text(encoding="utf-8"))["scenarios"]
    seeds = json.loads(SEEDS_PATH.read_text(encoding="utf-8"))
    return scenarios, seeds


def run_bench() -> dict[str, Any]:
    scenarios, seeds = load_sets()
    release_seeds = seeds["release_sets"][ENGINE_VERSION.rsplit(".", 1)[0] + ".0"]
    engine = ExplainEngine()
    runs = [run_one(sc, s, engine) for sc in scenarios for s in release_seeds]
    metrics = compute_metrics(runs)
    return {
        "engine_version": ENGINE_VERSION,
        "scenario_set_version": "1",
        "scenarios": len(scenarios),
        "release_seeds": release_seeds,
        "metrics": metrics,
        "targets": evaluate_targets(metrics),
        "per_scenario": per_scenario(runs),
    }


# Regression rules: (metric, direction). "up" = higher is better, "down" = lower is better.
REGRESSION_RULES = [
    ("wrong_high", "down"),
    ("noise_false_alarm", "down"),
    ("control_false_alarm", "down"),
    ("top1_ge20", "up"),
    ("top3_ge10", "up"),
    ("controls_declined", "up"),
    ("high_precision", "up"),
    ("medium_precision", "up"),
    ("no_driver_declined", "up"),
]


def compare(current: dict[str, Any], baseline: dict[str, Any]) -> list[str]:
    problems: list[str] = []
    for key, direction in REGRESSION_RULES:
        cur = current["metrics"][key]["rate"]
        base = baseline["metrics"][key]["rate"]
        if cur is None or base is None:
            continue
        if (direction == "up" and cur < base - 1e-9) or (direction == "down" and cur > base + 1e-9):
            problems.append(f"{key}: {base} -> {cur} (worse)")
    for sid, b in baseline["per_scenario"].items():
        c = current["per_scenario"].get(sid)
        if c is None:
            problems.append(f"scenario {sid} missing")
            continue
        if c["top1"] < b["top1"]:
            problems.append(f"{sid}: top1 {b['top1']}/{b['n']} -> {c['top1']}/{c['n']}")
        if c["wrong_high"] > b["wrong_high"]:
            problems.append(f"{sid}: wrong High {b['wrong_high']} -> {c['wrong_high']}")
    return problems


def print_report(result: dict[str, Any]) -> None:
    m = result["metrics"]
    print(f"Engine {result['engine_version']} | scenarios v{result['scenario_set_version']} "
          f"| {result['scenarios']} scenarios x {len(result['release_seeds'])} seeds = {m['n_runs']} runs")
    print(f"Release seeds: {result['release_seeds']}\n")
    print(f"{'Target':<56} {'Observed':>22} {'Goal':>10}  Status")
    print("-" * 100)
    for t in result["targets"]:
        mm = m[t["metric"]]
        if t["kind"] == "max_upper":
            obs = f"{mm['k']}/{mm['n']} upper {mm['wilson_high'] * 100:.2f}%"
            goal = f"<= {t['value'] * 100:.1f}%"
        else:
            obs = f"{mm['k']}/{mm['n']} = {mm['rate'] * 100:.1f}%" if mm["n"] else "n/a"
            goal = f"{'<=' if t['kind'] == 'max' else '>='} {t['value'] * 100:.0f}%"
        print(f"{t['id']} {t['name']:<53} {obs:>22} {goal:>10}  {'MET' if t['met'] else 'NOT MET'}")
    print(f"\nLatency per run_from_data (ms): {m['latency_ms']}")
    if m["wrong_high_runs"]:
        print(f"\nWrong High runs ({len(m['wrong_high_runs'])}):")
        for r in m["wrong_high_runs"]:
            print(f"  {r['scenario']} seed={r['seed']} driver={r['top_driver']}")
    if m["wrong_medium_runs"]:
        print(f"\nWrong Medium runs ({len(m['wrong_medium_runs'])}):")
        for r in m["wrong_medium_runs"]:
            print(f"  {r['scenario']} seed={r['seed']} driver={r['top_driver']}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="fail if worse than the baseline")
    ap.add_argument("--update-baseline", action="store_true")
    ap.add_argument("--json", action="store_true", help="print JSON only")
    args = ap.parse_args()

    result = run_bench()
    if args.json:
        print(json.dumps(result, indent=2))
        return 0
    print_report(result)

    if args.update_baseline:
        # latency is machine dependent; keep it informational in the baseline
        BASELINE_PATH.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(f"\nBaseline written to {BASELINE_PATH}")
        return 0

    if args.check:
        if not BASELINE_PATH.exists():
            print("\nNo baseline file; run with --update-baseline.")
            return 1
        baseline = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
        problems = compare(result, baseline)
        if baseline.get("engine_version") != result["engine_version"]:
            print(f"\nNote: baseline is engine {baseline.get('engine_version')}, now {result['engine_version']}.")
        if problems:
            print("\nENGINE BENCH REGRESSION vs docs/engine_baseline.json:")
            for p in problems:
                print(f"  - {p}")
            return 1
        print("\nEngine bench OK: no metric worse than baseline.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
