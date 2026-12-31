"""Typed response contracts for FastAPI/OpenAPI."""
from typing import Literal
from pydantic import BaseModel

Group = Literal["day", "week", "month"]
SessionStatus = Literal["open", "complete"]
FilterStatus = Literal["all", "open", "complete"]


class TotalsResponse(BaseModel):
    session_count: int
    elapsed_ms: int
    upright_ms: int
    slouch_ms: int
    unknown_ms: int
    excluded_ms: int
    classified_ms: int
    ml_ms: int
    fallback_ms: int
    rule_ms: int
    slouch_episodes: int
    alert_count: int
    score_pct: float | None
    coverage_pct: float | None


class BucketResponse(TotalsResponse):
    start_date: str
    end_date: str


class AnalyticsResponse(BaseModel):
    start: str
    end: str
    group: Group
    totals: TotalsResponse
    previous_period: TotalsResponse
    buckets: list[BucketResponse]


class SessionResponse(BaseModel):
    session_id: str
    started_at_utc: str
    start_local_date: str
    ended_at_utc: str | None
    status: SessionStatus
    stop_reason: str | None
    elapsed_ms: int
    upright_ms: int
    slouch_ms: int
    unknown_ms: int
    excluded_ms: int
    ml_ms: int
    fallback_ms: int
    slouch_episodes: int
    alert_count: int
    classified_ms: int
    score_pct: float | None
    coverage_pct: float | None


class IntervalResponse(BaseModel):
    session_id: str
    start_ms: int
    end_ms: int
    posture: Literal["upright", "slouch", "unknown", "excluded"]
    source: Literal["rule", "ml", "fallback", "none", "calibration", "training"]


class AlertResponse(BaseModel):
    session_id: str
    offset_ms: int
    source: Literal["rule", "ml", "fallback"]


class PageInfo(BaseModel):
    total: int
    limit: int
    offset: int


class SessionPage(PageInfo):
    items: list[SessionResponse]


class IntervalPage(PageInfo):
    items: list[IntervalResponse]


class AlertPage(PageInfo):
    items: list[AlertResponse]


class HealthResponse(BaseModel):
    status: Literal["ok"]
    application: str
    version: str
    database: Literal["ready"]
