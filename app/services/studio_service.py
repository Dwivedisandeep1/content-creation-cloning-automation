"""Service layer for brand voices, repurposing runs, and publishing schedules."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Any

from app.db import Database, utc_now
from app.schemas import BrandVoiceCreate, RepurposeRequest, ScheduleRequest, VariantUpdate
from app.services.repurposer import repurpose_content


class ContentStudioService:
    def __init__(self, db: Database) -> None:
        self.db = db

    def create_brand_voice(self, payload: BrandVoiceCreate) -> dict[str, Any]:
        now = utc_now()
        with self.db.connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO brand_voices (
                    name, tone, audience, cta_style, default_hashtags_json, banned_phrases_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    payload.name,
                    payload.tone,
                    payload.audience,
                    payload.cta_style,
                    json.dumps(payload.default_hashtags),
                    json.dumps(payload.banned_phrases),
                    now,
                ),
            )
            voice_id = int(cur.lastrowid)
        return self.get_brand_voice(voice_id)

    def get_brand_voice(self, voice_id: int) -> dict[str, Any]:
        with self.db.connect() as conn:
            row = conn.execute("SELECT * FROM brand_voices WHERE id = ?", (voice_id,)).fetchone()
        if row is None:
            raise KeyError(f"Brand voice {voice_id} not found")
        return {
            "id": row["id"],
            "name": row["name"],
            "tone": row["tone"],
            "audience": row["audience"],
            "cta_style": row["cta_style"],
            "default_hashtags": json.loads(row["default_hashtags_json"]),
            "banned_phrases": json.loads(row["banned_phrases_json"]),
            "created_at": row["created_at"],
        }

    def list_brand_voices(self) -> list[dict[str, Any]]:
        with self.db.connect() as conn:
            rows = conn.execute("SELECT * FROM brand_voices ORDER BY id DESC").fetchall()
        return [
            {
                "id": row["id"],
                "name": row["name"],
                "tone": row["tone"],
                "audience": row["audience"],
                "cta_style": row["cta_style"],
                "default_hashtags": json.loads(row["default_hashtags_json"]),
                "banned_phrases": json.loads(row["banned_phrases_json"]),
                "created_at": row["created_at"],
            }
            for row in rows
        ]

    def run_repurpose_pipeline(self, payload: RepurposeRequest) -> dict[str, Any]:
        voice = self.get_brand_voice(payload.brand_voice_id) if payload.brand_voice_id else None
        now = utc_now()
        with self.db.connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO source_assets (brand_voice_id, title, body, source_type, topic_tags_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    payload.brand_voice_id,
                    payload.title,
                    payload.body,
                    payload.source_type,
                    json.dumps(payload.topic_tags),
                    now,
                ),
            )
            asset_id = int(cur.lastrowid)

        pieces = repurpose_content(
            title=payload.title,
            body=payload.body,
            platforms=payload.platforms,
            topic_tags=payload.topic_tags,
            voice=voice,
        )

        created_variants: list[dict[str, Any]] = []
        with self.db.connect() as conn:
            for piece in pieces:
                cur = conn.execute(
                    """
                    INSERT INTO content_variants (
                        source_asset_id, platform, format_type, hook, body,
                        hashtags_json, char_count, status, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, 'draft', ?, ?)
                    """,
                    (
                        asset_id,
                        piece.platform,
                        piece.format_type,
                        piece.hook,
                        piece.body,
                        json.dumps(piece.hashtags),
                        len(piece.body),
                        now,
                        now,
                    ),
                )
                row = conn.execute("SELECT * FROM content_variants WHERE id = ?", (int(cur.lastrowid),)).fetchone()
                created_variants.append(self._serialize_variant(row))

        return {"source_asset_id": asset_id, "variants_created": len(created_variants), "variants": created_variants}

    def list_variants(self, status: str | None = None, platform: str | None = None) -> list[dict[str, Any]]:
        query = "SELECT * FROM content_variants WHERE 1=1"
        params: list[Any] = []
        if status:
            query += " AND status = ?"
            params.append(status)
        if platform:
            query += " AND platform = ?"
            params.append(platform)
        query += " ORDER BY id DESC"
        with self.db.connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [self._serialize_variant(row) for row in rows]

    def update_variant(self, variant_id: int, payload: VariantUpdate) -> dict[str, Any]:
        with self.db.connect() as conn:
            row = conn.execute("SELECT * FROM content_variants WHERE id = ?", (variant_id,)).fetchone()
            if row is None:
                raise KeyError(f"Variant {variant_id} not found")
            body = payload.body if payload.body is not None else row["body"]
            conn.execute(
                """
                UPDATE content_variants
                SET body = ?, char_count = ?, status = ?, updated_at = ?
                WHERE id = ?
                """,
                (body, len(body), payload.status, utc_now(), variant_id),
            )
            updated = conn.execute("SELECT * FROM content_variants WHERE id = ?", (variant_id,)).fetchone()
        return self._serialize_variant(updated)

    def schedule_variants(self, payload: ScheduleRequest) -> list[dict[str, Any]]:
        start = (
            datetime.fromisoformat(payload.start_iso)
            if payload.start_iso
            else datetime.now(timezone.utc) + timedelta(hours=1)
        )
        scheduled: list[dict[str, Any]] = []
        with self.db.connect() as conn:
            for idx, variant_id in enumerate(payload.variant_ids):
                row = conn.execute("SELECT * FROM content_variants WHERE id = ?", (variant_id,)).fetchone()
                if row is None:
                    raise KeyError(f"Variant {variant_id} not found")
                slot = (start + timedelta(hours=payload.cadence_hours * idx)).isoformat()
                conn.execute(
                    """
                    UPDATE content_variants
                    SET status = 'scheduled', scheduled_for = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (slot, utc_now(), variant_id),
                )
                updated = conn.execute("SELECT * FROM content_variants WHERE id = ?", (variant_id,)).fetchone()
                scheduled.append(self._serialize_variant(updated))
        return scheduled

    def calendar_export(self) -> list[dict[str, Any]]:
        with self.db.connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM content_variants
                WHERE scheduled_for IS NOT NULL
                ORDER BY scheduled_for ASC
                """
            ).fetchall()
        return [self._serialize_variant(row) for row in rows]

    @staticmethod
    def _serialize_variant(row: Any) -> dict[str, Any]:
        return {
            "id": row["id"],
            "source_asset_id": row["source_asset_id"],
            "platform": row["platform"],
            "format_type": row["format_type"],
            "hook": row["hook"],
            "body": row["body"],
            "hashtags": json.loads(row["hashtags_json"]),
            "char_count": row["char_count"],
            "status": row["status"],
            "scheduled_for": row["scheduled_for"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }
