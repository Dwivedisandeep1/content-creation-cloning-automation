"""Tests for brand voice filtering, multi-platform repurposing, and scheduling."""

from __future__ import annotations

from app.db import Database
from app.schemas import BrandVoiceCreate, RepurposeRequest, ScheduleRequest, VariantUpdate
from app.services.studio_service import ContentStudioService


def test_repurpose_pipeline_respects_brand_voice_and_schedules() -> None:
    svc = ContentStudioService(Database(":memory:"))
    voice = svc.create_brand_voice(
        BrandVoiceCreate(
            name="Pragmatic Builder",
            tone="direct, practical",
            audience="engineering managers",
            cta_style="Share your biggest reporting bottleneck.",
            default_hashtags=["Operations", "Automation"],
            banned_phrases=["game-changer", "synergy"],
        )
    )
    run = svc.run_repurpose_pipeline(
        RepurposeRequest(
            title="Cutting Reporting Overhead by Half",
            body=(
                "Manual weekly status updates are not a game-changer for anyone. "
                "Centralize metrics into one clean pipeline so teams trust the numbers. "
                "Add automated anomaly checks before publishing summaries. "
                "Schedule predictable digests instead of chasing ad-hoc spreadsheets."
            ),
            topic_tags=["Workflow", "SaaS"],
            brand_voice_id=voice["id"],
            platforms=["linkedin", "x_thread", "instagram", "youtube_short", "newsletter"],
        )
    )
    assert run["variants_created"] == 5
    for variant in run["variants"]:
        assert "game-changer" not in variant["body"].lower()
        assert variant["char_count"] == len(variant["body"])

    ids = [run["variants"][0]["id"], run["variants"][1]["id"]]
    scheduled = svc.schedule_variants(
        ScheduleRequest(variant_ids=ids, start_iso="2026-06-01T09:00:00+00:00", cadence_hours=12)
    )
    assert scheduled[0]["scheduled_for"] == "2026-06-01T09:00:00+00:00"
    assert scheduled[1]["scheduled_for"] == "2026-06-01T21:00:00+00:00"

    published = svc.update_variant(ids[0], VariantUpdate(status="published"))
    assert published["status"] == "published"
    assert len(svc.calendar_export()) == 2
