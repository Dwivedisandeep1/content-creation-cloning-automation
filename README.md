# Content Creation & Cloning Automation

Workflow engine for generating, adapting, and repurposing source content into social-media-ready posts with brand voice profiles and publishing queues.

## Architecture

```mermaid
flowchart LR
    SRC["Source Asset\n(article / notes / transcript)"] --> PIP["Repurposing Pipeline"]
    BV["Brand Voice Profile\n(tone, audience, banned terms)"] --> PIP
    PIP --> LLM["Optional HTTP LLM API\nor Local Transformer"]
    LLM --> VAR["Platform Variants\n(LinkedIn, X, IG, Shorts, Newsletter)"]
    VAR --> SCH["Publishing Queue & Calendar"]
```

## Features

- **Brand Voice Profiles:** Store target audience, tone, call-to-action style, default hashtags, and banned phrases enforced across all outputs.
- **Multi-Platform Cloning:** Convert a single long-form asset into LinkedIn posts, X threads, Instagram captions, YouTube Short scripts, and newsletter sections while respecting platform character limits.
- **Configurable Generation Backend:** Works offline with a deterministic local transformer or connects to an external HTTP LLM endpoint via environment variables.
- **Scheduling & Calendar Export:** Assign staggered publishing slots (`cadence_hours`) and export queued items chronologically.

## Quickstart

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload
```

Visit `http://localhost:8000` for the web studio or `http://localhost:8000/docs` for the OpenAPI docs.

## Core Endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| `POST` | `/api/voices` | Create a brand voice profile |
| `GET` | `/api/voices` | List brand voice profiles |
| `POST` | `/api/repurpose` | Repurpose source content across platforms |
| `GET` | `/api/variants` | List generated content variants |
| `PATCH` | `/api/variants/{id}` | Edit copy or update lifecycle status |
| `POST` | `/api/schedule` | Schedule variants onto publishing slots |
| `GET` | `/api/calendar` | Export scheduled calendar entries |

## Testing

```bash
pytest -v
```

## License

MIT — Copyright (c) 2026 Sandeep Dwivedi.
