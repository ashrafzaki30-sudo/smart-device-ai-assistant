# Muse Connector Technical Documentation

## Connector Overview
- **Connector Name:** `Smart Device Maintenance & Video Translator`
- **Description:** Smart Device AI Assistant is an AI-powered assistant designed to help users troubleshoot device problems, understand maintenance procedures, translate videos into Arabic and other languages, and generate subtitles. Our goal is to provide simple, reliable, and accessible technical assistance.
- **Website / Policies:** `https://sites.google.com/view/smart-device-ai-assistant-/`

## Integration & Transport
- **Protocol:** Model Context Protocol (MCP) over **Streamable HTTP** (`https://<YOUR_PUBLIC_HOST>/mcp/`)
- **REST & OpenAPI Spec:** `https://<YOUR_PUBLIC_HOST>/openapi.json` (interactive docs at `/docs`)
- **Connector Manifest:** `https://<YOUR_PUBLIC_HOST>/connector-manifest`
- **Health Check:** `https://<YOUR_PUBLIC_HOST>/health`

## Authentication
- **Type:** HTTP Bearer Token (`Authorization: Bearer <API_AUTH_TOKEN>`)
- **Public Endpoints:** `/`, `/health`, `/docs`, `/openapi.json`, `/connector-manifest`
- **Protected Endpoints:** `/mcp/*`, `/api/v1/*`, `/diagnose`
- **Reviewer Test Access:** Provide a dedicated static Bearer token (`API_AUTH_TOKEN`) configured in the deployment environment so Muse QA reviewers can test all tools without interactive MFA/OTP.

## Tool Catalog & Classifications

| Tool Name | Purpose | Access Type | Side Effects | Key Inputs | Key Outputs |
|---|---|---|---|---|---|
| `diagnose_device` | Analyze device issues & provide safe troubleshooting | **Read** | None (stateless LLM analysis) | `device_type`, `problem_description`, `manufacturer`, `model`, `symptoms`, `language` | `device_summary`, `possible_causes`, `safe_diagnostic_steps`, `preventive_maintenance`, `when_to_call_technician`, `safety_warnings` |
| `create_maintenance_plan` | Generate preventive maintenance schedule | **Read** | None | `device_type`, `manufacturer`, `model`, `usage_level`, `language` | `daily_or_weekly_checks`, `monthly_checks`, `periodic_or_annual_checks`, `warnings` |
| `translate_video` | Transcribe public video/audio URL or transcript & generate SRT/VTT | **Read** | Fetches public `video_url` (max `MAX_MEDIA_MB`) | `video_url` or `transcript_text`, `source_language`, `target_language`, `subtitle_format` | `detected_language`, `transcript`, `translated_text`, `srt_subtitles`, `vtt_subtitles`, `segments` |
| `explain_technical_video` | Summarize technical video & explain terms in simple Arabic | **Read** | Fetches public `video_url` if provided | `video_url` or `transcript_text`, `topic_hint`, `target_language`, `detail_level` | `summary`, `key_concepts`, `step_by_step_instructions`, `technical_terms_explained`, `safety_notes` |
| `submit_video_translation_job` | Queue long-running video translation task | **Write** (creates in-memory job) | Allocates bounded in-memory job record | Same as `translate_video` | `job_id`, `status` (`queued`), `created_at` |
| `get_video_job_status` | Poll status & result of queued video job | **Read** | None | `job_id` | `status` (`queued`/`processing`/`completed`/`failed`), `result`, `error` |

## Error Handling & Limits
- `400 invalid_input`: Invalid or unsafe URL (localhost/private IP/non-HTTP blocked for SSRF protection) or missing required inputs.
- `401 unauthorized`: Missing or invalid `Authorization: Bearer <token>` header.
- `404 not_found`: Job ID does not exist or was evicted after `MAX_JOBS_RETAINED` (default 100).
- `503 service_not_configured`: `LLM_API_KEY` or `STT_API_KEY` is not configured in server environment.
- `502 / 504 upstream_error`: Upstream AI/STT or media host failure or timeout (`REQUEST_TIMEOUT_SECONDS`, default 60s).
- **Media Size Limit:** `MAX_MEDIA_MB` (default `25` MB).

## Privacy & Security
- No user prompts, transcripts, or API keys are persisted to disk or committed to source control.
- Constant-time token comparison (`secrets.compare_digest`) is used for Bearer authentication.
- SSRF protection blocks `localhost`, loopback, link-local, and private RFC1918 IP ranges on `video_url`.
