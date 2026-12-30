"""FastAPI application for Content Creation & Cloning Automation."""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse

from app.db import Database
from app.schemas import BrandVoiceCreate, RepurposeRequest, ScheduleRequest, VariantUpdate
from app.services.studio_service import ContentStudioService

db = Database(os.getenv("DATABASE_PATH", "data/content_studio.db"))
service = ContentStudioService(db)

app = FastAPI(
    title="Content Creation & Cloning Automation",
    description="Multi-platform content repurposing, brand-voice adaptation, and scheduling API.",
    version="1.0.0",
)

STATIC_INDEX = Path(__file__).parent / "static" / "index.html"


@app.get("/")
def home() -> FileResponse:
    return FileResponse(STATIC_INDEX)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/voices", status_code=201)
def create_voice(payload: BrandVoiceCreate) -> dict:
    try:
        return service.create_brand_voice(payload)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/voices")
def list_voices() -> list[dict]:
    return service.list_brand_voices()


@app.post("/api/repurpose", status_code=201)
def repurpose(payload: RepurposeRequest) -> dict:
    try:
        return service.run_repurpose_pipeline(payload)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/api/variants")
def list_variants(
    status: str | None = Query(default=None),
    platform: str | None = Query(default=None),
) -> list[dict]:
    return service.list_variants(status=status, platform=platform)


@app.patch("/api/variants/{variant_id}")
def update_variant(variant_id: int, payload: VariantUpdate) -> dict:
    try:
        return service.update_variant(variant_id, payload)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/schedule")
def schedule(payload: ScheduleRequest) -> list[dict]:
    try:
        return service.schedule_variants(payload)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/api/calendar")
def calendar() -> list[dict]:
    return service.calendar_export()
