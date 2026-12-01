"""Versioned, JSON-serializable production records. Money uses integer micro-units."""

from datetime import datetime, timezone
from enum import StrEnum
from typing import Annotated, Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, JsonValue, field_validator, model_validator

Text = Annotated[str, Field(min_length=1, max_length=20000)]
Money = Annotated[int, Field(strict=True, ge=0, le=9_000_000_000_000_000)]


def now() -> datetime:
    return datetime.now(timezone.utc)


class WorkflowStatus(StrEnum):
    DRAFT = "draft"
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"
    AWAITING_APPROVAL = "awaiting_approval"


class Modality(StrEnum):
    TEXT = "text"
    IMAGE = "image"
    VIDEO = "video"
    VOICE = "voice"
    MUSIC = "music"
    SOUND_EFFECT = "sound_effect"


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)
    schema_version: Literal[1] = 1
    id: UUID = Field(default_factory=uuid4)
    created_at: datetime = Field(default_factory=now)
    updated_at: datetime = Field(default_factory=now)
    metadata: dict[str, JsonValue] = Field(default_factory=dict)

    @field_validator("created_at", "updated_at")
    @classmethod
    def aware(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Timestamps must include timezone")
        return value.astimezone(timezone.utc)

    @model_validator(mode="after")
    def chronological(self):
        if self.updated_at < self.created_at:
            raise ValueError("updated_at cannot precede created_at")
        return self


class Project(Record):
    name: Annotated[str, Field(min_length=1, max_length=200)]
    description: str = ""
    budget_micros: Money = 0
    currency: str = Field(default="USD", pattern=r"^[A-Z]{3}$")
    status: WorkflowStatus = WorkflowStatus.DRAFT


class ProjectRecord(Record):
    project_id: UUID


class CreativeBrief(ProjectRecord):
    objective: Text
    audience: Text
    tone: Text
    constraints: list[str] = Field(default_factory=list)


class ProductionScript(ProjectRecord):
    brief_id: UUID
    title: Text
    body: Text


class Character(ProjectRecord):
    name: Text
    description: Text
    reference_asset_ids: list[UUID] = Field(default_factory=list)


class Environment(ProjectRecord):
    name: Text
    description: Text
    reference_asset_ids: list[UUID] = Field(default_factory=list)


class Scene(ProjectRecord):
    script_id: UUID | None = None
    sequence: int = Field(ge=1)
    description: Text
    duration_seconds: float = Field(gt=0, le=86400, allow_inf_nan=False)
    character_ids: list[UUID] = Field(default_factory=list)
    environment_id: UUID | None = None


class Storyboard(ProjectRecord):
    script_id: UUID
    scene_ids: list[UUID] = Field(min_length=1)


class MediaAsset(ProjectRecord):
    scene_id: UUID | None = None
    attempt_id: UUID | None = None
    modality: Modality
    relative_path: Text
    mime_type: Text
    size_bytes: int = Field(ge=0)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    simulated: bool = True

    @field_validator("relative_path")
    @classmethod
    def safe_path(cls, value: str) -> str:
        from .workspace import validate_relative
        validate_relative(value)
        return value


class AIProvider(Record):
    name: Text
    is_mock: bool = True


class AIModel(Record):
    provider_id: UUID
    name: Text
    modalities: list[Modality] = Field(min_length=1)
    capabilities: dict[str, JsonValue] = Field(default_factory=dict)
    limitations: list[str] = Field(default_factory=list)


class GenerationRequest(ProjectRecord):
    scene_id: UUID | None = None
    provider_id: UUID
    model_id: UUID
    modality: Modality
    prompt: Text
    parameters: dict[str, JsonValue] = Field(default_factory=dict)
    reference_asset_ids: list[UUID] = Field(default_factory=list)
    estimated_cost_micros: Money | None = None
    currency: str = Field(default="USD", pattern=r"^[A-Z]{3}$")


class GenerationAttempt(ProjectRecord):
    request_id: UUID
    provider_id: UUID
    model_id: UUID
    attempt_number: int = Field(ge=1)
    status: WorkflowStatus = WorkflowStatus.QUEUED
    job_id: str | None = None
    reserved_micros: Money
    actual_cost_micros: Money | None = None
    error: str | None = None

    @model_validator(mode="after")
    def validate_job_state(self):
        active = {WorkflowStatus.QUEUED, WorkflowStatus.RUNNING}
        terminal = {WorkflowStatus.SUCCEEDED, WorkflowStatus.FAILED, WorkflowStatus.CANCELLED}
        if self.status not in active | terminal:
            raise ValueError("Invalid generation job status")
        if self.status in terminal and self.actual_cost_micros is None:
            raise ValueError("Terminal attempts require a known actual cost")
        if self.status in active and self.actual_cost_micros is not None:
            raise ValueError("Active attempts cannot have a settled actual cost")
        return self


class GenerationResult(ProjectRecord):
    request_id: UUID
    attempt_id: UUID
    status: WorkflowStatus
    asset_ids: list[UUID] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_result(self):
        if self.status not in {WorkflowStatus.SUCCEEDED, WorkflowStatus.FAILED, WorkflowStatus.CANCELLED}:
            raise ValueError("Generation result must be terminal")
        if self.status == WorkflowStatus.SUCCEEDED and not self.asset_ids:
            raise ValueError("Successful result requires registered assets")
        return self


class ProductionCost(ProjectRecord):
    attempt_id: UUID
    provider_id: UUID
    model_id: UUID
    amount_micros: Money
    currency: str = Field(default="USD", pattern=r"^[A-Z]{3}$")
    simulated: bool = True


class QualityReview(ProjectRecord):
    asset_id: UUID
    passed: bool
    reviewer: Text
    notes: Text


class HumanApproval(ProjectRecord):
    target_id: UUID
    decision: Literal["approved", "rejected"]
    reviewer: Text
    purpose: Literal["knowledge", "creative", "paid_operation"]
    notes: str = ""


class WorkflowProgress(ProjectRecord):
    stage: Text
    status: WorkflowStatus
    detail: str = ""


class KnowledgeEntry(ProjectRecord):
    category: Literal["successful_prompt", "unsuccessful_prompt", "failed_attempt",
                      "model_strength", "model_weakness", "character_consistency",
                      "camera_movement", "storytelling", "editing", "human_feedback",
                      "workflow", "lesson", "expense", "technical_decision"]
    content: Text
    source: Literal["automatic", "human"] = "automatic"
    approval_id: UUID | None = None
    related_id: UUID | None = None


class RetryPolicy(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    max_attempts: int = Field(default=1, ge=1, le=3)
    max_polls: int = Field(default=3, ge=2, le=10)
