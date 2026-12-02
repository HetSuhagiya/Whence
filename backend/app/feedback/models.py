from typing import Any, Literal

from pydantic import BaseModel, Field

Verdict = Literal["up", "down"]


class FeedbackCreate(BaseModel):
    verdict: Verdict
    note: str | None = Field(default=None, max_length=2000)
    evidence: dict[str, Any]
    dashboard_id: str | None = None
    chart_id: str | None = None


class FeedbackPublic(BaseModel):
    id: str
    created_at: str
    verdict: Verdict
    note: str | None = None
    engine_version: str | None = None
    dashboard_id: str | None = None
    chart_id: str | None = None
