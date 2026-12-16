---
title: Smart Device Maintenance & Video Translator
emoji: 🔧
colorFrom: blue
colorTo: indigo
sdk: docker
app_port: 8000
pinned: false
---

# Smart Device Maintenance & Video Translator

AI-powered **FastAPI** backend and **Remote MCP Server (Streamable HTTP)** built for the **Meta Muse Connector Platform** (`platform.muse.ai`).

## Features
1. **Smart Device Troubleshooting** (`/api/v1/diagnose`, MCP `diagnose_device`) — analyzes device type, manufacturer, model, and symptoms to return safe diagnostic steps, preventive maintenance, and when to consult a specialist.
2. **Preventive Maintenance Planning** (`/api/v1/maintenance-plan`, MCP `create_maintenance_plan`) — generates daily/weekly, monthly, and periodic maintenance schedules.
3. **Video Translation & Subtitles** (`/api/v1/video/translate`, MCP `translate_video`) — transcribes public video/audio URLs (via Whisper-compatible STT) or raw transcripts, translates into Arabic or other languages, and outputs synchronized **SRT** and **WebVTT** subtitles.
4. **Technical Video Explanation** (`/api/v1/video/explain`, MCP `explain_technical_video`) — summarizes technical repair videos and explains terminology in simple Arabic.
5. **Async Video Jobs** (`/api/v1/jobs/video-translate`, `/api/v1/jobs/{job_id}`) — background job queue for longer video tasks.

## Quick Start (Local)
```bash
python -m venv venv
# Windows: venv\Scripts\activate  |  Linux/macOS: source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Fill in LLM_API_KEY, STT_API_KEY, and API_AUTH_TOKEN in .env
uvicorn main:app --host 0.0.0.0 --port 8000
```

- **MCP Endpoint:** `http://127.0.0.1:8000/mcp/`
- **OpenAPI Docs:** `http://127.0.0.1:8000/docs`
- **Connector Manifest:** `http://127.0.0.1:8000/connector-manifest`

## Running Tests
```bash
pytest -v
```

## Muse Connector Documentation
See [docs/MUSE_CONNECTOR_SPEC.md](docs/MUSE_CONNECTOR_SPEC.md) for tool schemas, access classifications, authentication setup, and error codes.
