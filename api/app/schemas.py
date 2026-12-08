"""Pydantic request/response models."""

from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: Optional[str] = Field(default=None, max_length=2000)
    symbol: str = Field(min_length=1, max_length=20)
    timeframe: str = Field(min_length=1, max_length=8)


class ProjectUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    description: Optional[str] = Field(default=None, max_length=2000)
    symbol: Optional[str] = Field(default=None, min_length=1, max_length=20)
    timeframe: Optional[str] = Field(default=None, min_length=1, max_length=8)


class ProjectOut(BaseModel):
    id: str
    name: str
    description: Optional[str] = None
    symbol: str
    timeframe: str
    production_run_id: Optional[str] = None
    created_at: str


class ProductionSetRequest(BaseModel):
    run_id: str


class CombineConfigRequest(BaseModel):
    run_ids: List[str] = Field(min_length=2, max_length=50)


class RunCreate(BaseModel):
    seed: int = 0
    groups: List[str] = Field(default_factory=list)
    timeframe: Optional[str] = None
    dataset_id: Optional[str] = None
    notes: Optional[str] = None


class IssueOut(BaseModel):
    row: Optional[int] = None
    message: str
    field: Optional[str] = None


class ValidationOut(BaseModel):
    ok: bool
    errors: List[IssueOut] = Field(default_factory=list)
    warnings: List[IssueOut] = Field(default_factory=list)
    symbol: Optional[str] = None
    n_trades: int = 0


class DatasetOut(BaseModel):
    id: str
    project_id: str
    filename: str
    description: Optional[str] = None
    status: str
    symbol: Optional[str] = None
    n_trades: Optional[int] = None
    validation: Optional[ValidationOut] = None
    created_at: str


class RunOut(BaseModel):
    id: str
    project_id: str
    dataset_id: str
    status: str
    seed: int
    groups: List[str]
    threshold: Optional[float] = None
    verdict: Optional[str] = None
    expectancy: Optional[float] = None
    net_profit: Optional[float] = None
    n_kept: Optional[int] = None
    locked: bool = False
    contaminated: bool = False
    error: Optional[str] = None
    notes: Optional[str] = None
    insight: Optional[str] = None
    parent_run_id: Optional[str] = None
    version: int = 1
    n_trades: Optional[int] = None
    created_at: str


class EaModifyRequest(BaseModel):
    source: str = Field(min_length=1, max_length=100_000)


class EaModifyResponse(BaseModel):
    ok: bool
    code: Optional[str] = None
    summary: Optional[str] = None
    warnings: List[str] = Field(default_factory=list)
    reason: Optional[str] = None


class InsightResponse(BaseModel):
    ok: bool
    insight: Optional[str] = None
    reason: Optional[str] = None


class SetMergeRequest(BaseModel):
    existing_set: str = ""


class HealthOut(BaseModel):
    status: str = "ok"
    version: str = "1.0.0"


# ---- sefaAI settings (per-user provider + API key) ----

class AiSettingsOut(BaseModel):
    provider: str = "deepseek"
    model: str = ""
    has_key: bool = False
    key_masked: str = ""


class AiSettingsUpdate(BaseModel):
    provider: str = Field(default="deepseek", max_length=32)
    model: Optional[str] = Field(default=None, max_length=120)
    api_key: Optional[str] = Field(default=None, max_length=400)
