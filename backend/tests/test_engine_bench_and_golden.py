import json
from pathlib import Path

import pytest
from eval import bench
from eval.golden_runner import GoldenCaseError, judge, load_case, load_cases, run_case

ROOT = Path(__file__).resolve().parents[2]


def test_scenario_set_v1_matches_legacy_scenarios_json() -> None:
    legacy = json.loads((ROOT / "eval/scenarios.json").read_text())
    v1 = json.loads((ROOT / "eval/scenarios/v1.json").read_text())["scenarios"]
    stripped = [{k: v for k, v in s.items() if k not in ("kind", "effect_size")} for s in v1]
    assert stripped == legacy


def test_release_seeds_are_disjoint_from_tuning_and_legacy_seeds() -> None:
    seeds = json.loads((ROOT / "eval/seeds.json").read_text())
    release = set(seeds["release_sets"]["1.0.0"])
    used = set(seeds["dev"]) | set(seeds["legacy_test"]) | set(seeds["closeout_fresh"])
    assert not release & used
    assert len(release) >= 11  # 19 scenarios x 11 seeds >= 200 runs


def test_bench_meets_no_worse_than_baseline() -> None:
    baseline = json.loads(bench.BASELINE_PATH.read_text())
    assert bench.compare(bench.run_bench(), baseline) == []


def test_bench_compare_flags_a_regression() -> None:
    cur = bench.run_bench()
    worse = json.loads(json.dumps(cur))
    worse["metrics"]["high_precision"]["rate"] = 0.5
    assert any("high_precision" in p for p in bench.compare(worse, cur))


def test_bench_has_at_least_200_runs() -> None:
    assert bench.run_bench()["metrics"]["n_runs"] >= 200


def test_golden_cases_load_and_unlabelled_are_never_mismatches() -> None:
    cases = load_cases()
    assert {c["id"] for c in cases} >= {"olist_black_friday_2017", "fixture_category_drop"}
    for c in cases:
        if c["status"] == "unlabelled":
            assert judge(c, run_case(c)) in ("UNLABELLED", "NO RESULT")


def test_golden_labelled_fixture_matches() -> None:
    case = next(c for c in load_cases() if c["id"] == "fixture_category_drop")
    assert judge(case, run_case(case)) == "MATCH"


def test_golden_none_expectation_requires_low() -> None:
    case = {"expected": "none"}
    assert judge(case, {"confidence": "Low", "top_drivers": []}) == "MATCH"
    assert judge(case, {"confidence": "High", "top_drivers": []}) == "MISMATCH"


def test_golden_loader_rejects_labelled_case_without_answer(tmp_path: Path) -> None:
    p = tmp_path / "bad.yaml"
    p.write_text(
        "id: x\nsource: olist\nmetric: revenue\nwindow: {}\nbaseline: {}\nexpected: null\nstatus: labelled\nnotes: n\n"
    )
    with pytest.raises(GoldenCaseError):
        load_case(p)
