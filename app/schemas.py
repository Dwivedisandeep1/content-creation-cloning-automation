"""Pydantic request schemas for Content Creation & Cloning Automation."""

from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field

Platform = Literal["linkedin", "x_thread", "instagram", "youtube_short", "newsletter"]


class BrandVoiceCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=80)
    tone: str = Field(..., min_length=2, max_length=80)
    audience: str = Field(..., min_length=2, max_length=160)
    cta_style: str = Field(default="Invite readers to share their take.", max_length=240)
    default_hashtags: list[str] = Field(default_factory=list)
    banned_phrases: list[str] = Field(default_factory=list)


class RepurposeRequest(BaseModel):
    title: str = Field(..., min_length=3, max_length=180)
    body: str = Field(..., min_length=30, max_length=20000)
    source_type: Literal["article", "transcript", "notes", "newsletter"] = "article"
    topic_tags: list[str] = Field(default_factory=list)
    brand_voice_id: int | None = None
    platforms: list[Platform] = Field(
        default_factory=lambda: ["linkedin", "x_thread", "instagram", "newsletter"]
    )


class ScheduleRequest(BaseModel):
    variant_ids: list[int] = Field(..., min_length=1)
    start_iso: str | None = None
    cadence_hours: int = Field(default=24, ge=1, le=168)


class VariantUpdate(BaseModel):
    status: Literal["draft", "approved", "scheduled", "published"]
    body: str | None = Field(default=None, min_length=5, max_length=8000)
