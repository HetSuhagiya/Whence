"""The engine must give identical Evidence regardless of hash seed or call order."""

import hashlib
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

SCRIPT = r"""
import hashlib, json
from eval.bench import load_sets, run_one
from app.explain.engine import ExplainEngine
from app.explain.inputs import build_explain_inputs
from eval.generator import generate_scenario_data

def strip(o):
    if isinstance(o, dict):
        return {k: strip(v) for k, v in o.items() if k != "id"}
    if isinstance(o, list):
        return [strip(v) for v in o]
    return o

scenarios, _ = load_sets()
eng = ExplainEngine()
out = []
for sc in scenarios:
    d = generate_scenario_data(sc, seed=42)
    i = build_explain_inputs(
        metric_name=sc["metric"], metric_type=sc["metric_type"], time_grain="week",
        baseline_start="a", baseline_end="b", current_start="c", current_end="d",
        baseline_value=d["baseline_val"], current_value=d["current_val"],
        dimension_data=d["dimension_data"], history_deltas=d["history_deltas"],
        is_partial=d["is_partial"], partial_reason=d["partial_reason"],
        weekday_effect_share=d["weekday_effect_share"], two_way_data=d.get("two_way_data"),
        dimension_summaries=d.get("dimension_summaries"), min_rows=20)
    out.append(strip(eng.run_from_data(**i.model_dump()).model_dump(mode="json")))
print(hashlib.sha256(json.dumps(out, sort_keys=True).encode()).hexdigest())
"""


def _digest(hashseed: str) -> str:
    env = {**os.environ, "PYTHONHASHSEED": hashseed, "PYTHONPATH": f"{ROOT / 'backend'}:{ROOT}"}
    res = subprocess.run(
        [sys.executable, "-c", SCRIPT],
        capture_output=True,
        text=True,
        env=env,
        cwd=ROOT,
        check=True,
    )
    return res.stdout.strip()


def test_evidence_identical_under_three_hash_seeds() -> None:
    digests = {seed: _digest(seed) for seed in ("0", "1", "2")}
    assert len(set(digests.values())) == 1, digests
    assert len(hashlib.sha256(b"x").hexdigest()) == len(next(iter(digests.values())))


def test_naive_baseline_ranking_is_order_independent() -> None:
    from eval.baseline import NaiveBaseline

    data = {
        "d": {
            "baseline_values": {"a": 1.0, "b": 1.0, "c": 1.0},
            "current_values": {"a": 1.0, "b": 1.0, "c": 1.0},
        }
    }
    first = NaiveBaseline().rank(data)
    flipped = {
        "d": {
            "baseline_values": dict(reversed(list(data["d"]["baseline_values"].items()))),
            "current_values": dict(reversed(list(data["d"]["current_values"].items()))),
        }
    }
    assert NaiveBaseline().rank(flipped) == first
