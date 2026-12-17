import json
import uuid
from datetime import UTC, datetime
from typing import Any

from app.db import get_connection_db
from app.feedback.models import FeedbackCreate, FeedbackPublic


class FeedbackService:
    """Stores Explain verdicts locally (SQLite) together with the full Evidence snapshot."""

    def create(self, req: FeedbackCreate) -> FeedbackPublic:
        fid = str(uuid.uuid4())
        created = datetime.now(UTC).isoformat()
        engine_version = req.evidence.get("engine_version")
        conn = get_connection_db()
        try:
            conn.execute(
                "INSERT INTO explain_feedback (id, created_at, dashboard_id, chart_id, "
                "engine_version, verdict, note, evidence_json) VALUES (?,?,?,?,?,?,?,?)",
                (
                    fid,
                    created,
                    req.dashboard_id,
                    req.chart_id,
                    engine_version,
                    req.verdict,
                    req.note,
                    json.dumps(req.evidence),
                ),
            )
            conn.commit()
        finally:
            conn.close()
        return FeedbackPublic(
            id=fid,
            created_at=created,
            verdict=req.verdict,
            note=req.note,
            engine_version=engine_version,
            dashboard_id=req.dashboard_id,
            chart_id=req.chart_id,
        )

    def list_rows(self) -> list[dict[str, Any]]:
        conn = get_connection_db()
        try:
            rows = conn.execute(
                "SELECT id, created_at, dashboard_id, chart_id, engine_version, verdict, note, "
                "evidence_json FROM explain_feedback ORDER BY created_at"
            ).fetchall()
        finally:
            conn.close()
        return [{**dict(r), "evidence": json.loads(r["evidence_json"])} for r in rows]


feedback_service = FeedbackService()
