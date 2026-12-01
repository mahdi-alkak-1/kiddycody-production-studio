"""Foundational editing boundary. No renderer or automated editing is implemented."""

from typing import Protocol
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .workspace import validate_relative


class EditPlan(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    project_id: UUID
    ordered_asset_ids: list[UUID] = Field(min_length=1)
    output_relative_path: str = "exports/final.mp4"

    @field_validator("output_relative_path")
    @classmethod
    def safe_output(cls, value: str) -> str:
        validate_relative(value)
        return value


class Editor(Protocol):
    def render(self, plan: EditPlan) -> UUID:
        """Return the registered output asset ID; future implementations require policy review."""
        ...
