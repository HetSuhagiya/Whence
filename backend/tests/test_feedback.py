import json
from pathlib import Path

import yaml
from fastapi.testclient import TestClient

from app.feedback.export import export_all, row_to_case
from app.feedback.service import feedback_service
from app.main import app

client = TestClient(app)

EVIDENCE = {
    "engine_version": "1.0.0",
    "metric_name": "revenue",
    "time_grain": "week",
    "confidence": "High",
    "percent_change": -14.3,
    "baseline_window": {"start": "2026-11-01", "end": "2026-11-07"},
    "current_window": {"start": "2026-11-08", "end": "2026-11-14"},
    "drivers": [{"dimension": "category", "segment_value": "Electronics", "share_of_change": 1.0}],
}


def test_post_feedback_stores_evidence_verdict_and_note() -> None:
    res = client.post(
        "/api/v1/explain-feedback",
        json={"verdict": "down", "note": "wrong week", "evidence": EVIDENCE, "chart_id": "c1"},
    )
    assert res.status_code == 201
    assert res.json()["engine_version"] == "1.0.0"
    rows = feedback_service.list_rows()
    assert len(rows) == 1
    assert rows[0]["verdict"] == "down" and rows[0]["note"] == "wrong week"
    assert rows[0]["evidence"] == EVIDENCE


def test_invalid_verdict_rejected() -> None:
    res = client.post("/api/v1/explain-feedback", json={"verdict": "meh", "evidence": EVIDENCE})
    assert res.status_code == 422


def test_thumbs_up_exports_labelled_case() -> None:
    case = row_to_case(
        {
            "id": "abcd1234ef",
            "verdict": "up",
            "note": "good",
            "evidence": EVIDENCE,
            "engine_version": "1.0.0",
        }
    )
    assert case["status"] == "labelled"
    assert case["expected"] == {"top_drivers": ["Electronics"]}
    assert case["window"]["start"] == "2026-11-08"


def test_thumbs_down_exports_unlabelled_case_with_note() -> None:
    case = row_to_case(
        {
            "id": "abcd1234ef",
            "verdict": "down",
            "note": "nope",
            "evidence": EVIDENCE,
            "engine_version": "1.0.0",
        }
    )
    assert case["status"] == "unlabelled" and case["expected"] is None
    assert "nope" in case["notes"] and case["engine_said"]["top_drivers"] == ["Electronics"]


def test_export_writes_yaml_loadable_by_golden_runner(tmp_path: Path) -> None:
    from eval.golden_runner import judge, load_cases, run_case

    client.post("/api/v1/explain-feedback", json={"verdict": "up", "evidence": EVIDENCE})
    paths = export_all(tmp_path)
    assert len(paths) == 1
    assert yaml.safe_load(paths[0].read_text())["status"] == "labelled"
    assert (
        json.loads(paths[0].with_suffix(".evidence.json").read_text())["metric_name"] == "revenue"
    )
    (case,) = load_cases(tmp_path)
    assert judge(case, run_case(case)) == "MATCH"
