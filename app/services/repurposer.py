"""Content cloning and multi-platform repurposing engine."""

from __future__ import annotations

import json
import os
import re
import urllib.request
from dataclasses import dataclass
from typing import Any

PLATFORM_LIMITS: dict[str, int] = {
    "linkedin": 2800,
    "x_thread": 1400,
    "instagram": 2200,
    "youtube_short": 1200,
    "newsletter": 4000,
}


@dataclass(frozen=True)
class RepurposedPiece:
    platform: str
    format_type: str
    hook: str
    body: str
    hashtags: list[str]


def _split_sentences(text: str) -> list[str]:
    normalized = re.sub(r"\s+", " ", text).strip()
    parts = re.split(r"(?<=[.!?])\s+", normalized)
    return [p.strip() for p in parts if len(p.strip()) >= 12]


def _apply_banned_phrases(text: str, banned: list[str]) -> str:
    cleaned = text
    for phrase in banned:
        if not phrase.strip():
            continue
        cleaned = re.sub(re.escape(phrase.strip()), "", cleaned, flags=re.IGNORECASE)
    return re.sub(r"[ \t]{2,}", " ", cleaned).strip()


def _format_hashtags(tags: list[str], defaults: list[str], limit: int = 5) -> list[str]:
    seen: list[str] = []
    for raw in [*tags, *defaults]:
        clean = re.sub(r"[^a-zA-Z0-9]", "", raw)
        if not clean:
            continue
        tag = f"#{clean}"
        if tag.lower() not in {s.lower() for s in seen}:
            seen.append(tag)
        if len(seen) >= limit:
            break
    return seen


def _maybe_call_llm(prompt: str) -> str | None:
    api_url = os.getenv("LLM_API_URL", "")
    api_key = os.getenv("LLM_API_KEY", "")
    model = os.getenv("LLM_MODEL", "default-model")
    if not api_url or not api_key:
        return None
    payload = json.dumps(
        {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.5,
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        api_url,
        data=payload,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return str(data["choices"][0]["message"]["content"]).strip()
    except Exception:
        return None


def repurpose_content(
    *,
    title: str,
    body: str,
    platforms: list[str],
    topic_tags: list[str],
    voice: dict[str, Any] | None = None,
) -> list[RepurposedPiece]:
    sentences = _split_sentences(body)
    key_points = sentences[:4] if sentences else [body.strip()]
    tone = voice["tone"] if voice else "clear, practical"
    audience = voice["audience"] if voice else "builders and operators"
    cta = voice["cta_style"] if voice else "What part of this workflow saves you the most time?"
    default_tags = voice["default_hashtags"] if voice else []
    banned = voice["banned_phrases"] if voice else []
    hashtags = _format_hashtags(topic_tags, default_tags)
    tag_line = " ".join(hashtags)

    outputs: list[RepurposedPiece] = []
    for platform in platforms:
        llm_text = _maybe_call_llm(
            f"Adapt this content into a {platform} post in a {tone} tone for {audience}. "
            f"End with: {cta}\n\nTitle: {title}\nBody: {body}"
        )

        if platform == "linkedin":
            hook = f"{title} — what actually works for {audience}:"
            if llm_text:
                content = llm_text
            else:
                bullets = "\n".join(f"- {pt}" for pt in key_points)
                content = f"{hook}\n\n{bullets}\n\n{cta}\n\n{tag_line}".strip()
            fmt = "post"
        elif platform == "x_thread":
            hook = f"1/ {title} (a short breakdown)"
            if llm_text:
                content = llm_text
            else:
                tweets = [hook]
                for idx, pt in enumerate(key_points, start=2):
                    tweets.append(f"{idx}/ {pt[:240]}")
                tweets.append(f"{len(tweets) + 1}/ {cta} {tag_line}".strip())
                content = "\n\n".join(tweets)
            fmt = "thread"
        elif platform == "instagram":
            hook = f"{title}"
            if llm_text:
                content = llm_text
            else:
                summary = " ".join(key_points[:2])
                content = f"{hook}\n\n{summary}\n\nSave this for your next sprint. {cta}\n\n{tag_line}".strip()
            fmt = "caption"
        elif platform == "youtube_short":
            hook = f"HOOK (0-3s): Most people overcomplicate {title.lower()}."
            if llm_text:
                content = llm_text
            else:
                beats = "\n".join(f"BEAT {i}: {pt}" for i, pt in enumerate(key_points[:3], start=1))
                content = f"{hook}\n\n{beats}\n\nOUTRO: {cta}"
            fmt = "script"
        else:
            hook = f"Subject: {title}"
            if llm_text:
                content = llm_text
            else:
                paragraphs = "\n\n".join(key_points)
                content = f"{hook}\n\nHi everyone,\n\n{paragraphs}\n\n{cta}"
            fmt = "newsletter_section"

        cleaned = _apply_banned_phrases(content, banned)
        limit = PLATFORM_LIMITS.get(platform, 2800)
        if len(cleaned) > limit:
            cleaned = cleaned[: limit - 3].rstrip() + "..."
        outputs.append(
            RepurposedPiece(
                platform=platform,
                format_type=fmt,
                hook=hook,
                body=cleaned,
                hashtags=hashtags,
            )
        )
    return outputs
