from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel


class PredictionOut(BaseModel):
    label: str
    summary: str
    score: float | None
    threshold: float | None
    score_note: str = "Raw model score. It is not a probability that the content is authentic or fake."
    details: dict[str, Any]


class FrameOut(BaseModel):
    idx: int
    timestamp_s: float
    score: float | None
    face_found: bool
    flagged: bool


class AnalysisOut(BaseModel):
    id: UUID
    kind: str
    status: str
    provider: str | None
    original_name: str
    model_key: str
    model_version: str
    error_code: str | None
    created_at: datetime
    completed_at: datetime | None
    frames_total: int = 0
    frames_done: int = 0
    frames: list[FrameOut] | None = None  # video detail view only
    prediction: PredictionOut | None = None
    notes: list[str] = []
    disclaimer: str | None = None


class AnalysisPage(BaseModel):
    items: list[AnalysisOut]
    total: int
    page: int
    page_size: int
