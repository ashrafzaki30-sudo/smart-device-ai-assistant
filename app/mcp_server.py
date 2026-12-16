"""Remote MCP Server (Streamable HTTP) for Meta Muse Connector Platform."""

from __future__ import annotations

from typing import Literal
from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations

from app.config import settings
from app.jobs import job_manager
from app.schemas import (
    DiagnoseRequest,
    MaintenancePlanRequest,
    TechnicalVideoExplainRequest,
    VideoTranslateRequest,
)
from app.services.assistant import (
    create_maintenance_plan,
    diagnose_device,
    explain_technical_video,
    translate_video,
)

mcp_server = MCPServer(
    name=settings.app_name,
    title="Smart Device Maintenance & Video Translator",
    description=(
        "AI-powered assistant for smart device troubleshooting, preventive maintenance planning, "
        "video speech-to-text translation with SRT/VTT subtitles, and simplified Arabic technical video explanations."
    ),
    version=settings.app_version,
)


@mcp_server.tool(
    name="diagnose_device",
    title="Diagnose Smart Device Issue",
    description=(
        "Analyze a smart device problem and return possible causes, safe diagnostic steps, "
        "preventive maintenance tips, and when to consult a qualified technician."
    ),
    annotations=ToolAnnotations(
        read_only_hint=True,
        destructive_hint=False,
        idempotent_hint=True,
        open_world_hint=False,
    ),
)
async def tool_diagnose_device(
    device_type: str,
    problem_description: str,
    manufacturer: str | None = None,
    model: str | None = None,
    symptoms: list[str] | None = None,
    language: str = "ar",
) -> dict:
    """Diagnose a smart device issue safely."""
    res = await diagnose_device(
        DiagnoseRequest(
            device_type=device_type,
            manufacturer=manufacturer,
            model=model,
            problem_description=problem_description,
            symptoms=symptoms or [],
            language=language,
        )
    )
    return res.model_dump()


@mcp_server.tool(
    name="create_maintenance_plan",
    title="Create Device Maintenance Plan",
    description="Generate a structured preventive maintenance schedule (daily/weekly, monthly, annual) for a smart device.",
    annotations=ToolAnnotations(
        read_only_hint=True,
        destructive_hint=False,
        idempotent_hint=True,
        open_world_hint=False,
    ),
)
async def tool_create_maintenance_plan(
    device_type: str,
    manufacturer: str | None = None,
    model: str | None = None,
    usage_level: Literal["light", "moderate", "heavy"] = "moderate",
    language: str = "ar",
) -> dict:
    """Create a preventive maintenance schedule."""
    res = await create_maintenance_plan(
        MaintenancePlanRequest(
            device_type=device_type,
            manufacturer=manufacturer,
            model=model,
            usage_level=usage_level,
            language=language,
        )
    )
    return res.model_dump()


@mcp_server.tool(
    name="translate_video",
    title="Translate Video & Generate Subtitles",
    description=(
        "Transcribe a public video/audio URL (or use provided transcript_text), translate it into the target language "
        "(default Arabic), and generate synchronized SRT and WebVTT subtitles."
    ),
    annotations=ToolAnnotations(
        read_only_hint=True,
        destructive_hint=False,
        idempotent_hint=True,
        open_world_hint=True,
    ),
)
async def tool_translate_video(
    video_url: str | None = None,
    transcript_text: str | None = None,
    source_language: str | None = None,
    target_language: str = "ar",
    subtitle_format: Literal["srt", "vtt", "both"] = "both",
) -> dict:
    """Translate video speech or transcript and produce SRT/VTT subtitles."""
    res = await translate_video(
        VideoTranslateRequest(
            video_url=video_url,
            transcript_text=transcript_text,
            source_language=source_language,
            target_language=target_language,
            subtitle_format=subtitle_format,
        )
    )
    return res.model_dump()


@mcp_server.tool(
    name="explain_technical_video",
    title="Explain Technical Video in Simple Language",
    description=(
        "Summarize a technical or repair video from its URL or transcript, explain technical terms, "
        "and output clear step-by-step instructions in Arabic or another target language."
    ),
    annotations=ToolAnnotations(
        read_only_hint=True,
        destructive_hint=False,
        idempotent_hint=True,
        open_world_hint=True,
    ),
)
async def tool_explain_technical_video(
    video_url: str | None = None,
    transcript_text: str | None = None,
    topic_hint: str | None = None,
    target_language: str = "ar",
    detail_level: Literal["brief", "standard", "detailed"] = "standard",
) -> dict:
    """Explain a technical video tutorial in simple terms."""
    res = await explain_technical_video(
        TechnicalVideoExplainRequest(
            video_url=video_url,
            transcript_text=transcript_text,
            topic_hint=topic_hint,
            target_language=target_language,
            detail_level=detail_level,
        )
    )
    return res.model_dump()


@mcp_server.tool(
    name="submit_video_translation_job",
    title="Submit Async Video Translation Job",
    description=(
        "Queue a long-running video translation task in the background and immediately return a job_id "
        "that can be polled with get_video_job_status."
    ),
    annotations=ToolAnnotations(
        read_only_hint=False,
        destructive_hint=False,
        idempotent_hint=False,
        open_world_hint=True,
    ),
)
async def tool_submit_video_translation_job(
    video_url: str | None = None,
    transcript_text: str | None = None,
    source_language: str | None = None,
    target_language: str = "ar",
    subtitle_format: Literal["srt", "vtt", "both"] = "both",
) -> dict:
    """Submit a background video translation job."""
    job = job_manager.submit_video_translate(
        VideoTranslateRequest(
            video_url=video_url,
            transcript_text=transcript_text,
            source_language=source_language,
            target_language=target_language,
            subtitle_format=subtitle_format,
        )
    )
    return job.model_dump()


@mcp_server.tool(
    name="get_video_job_status",
    title="Get Video Translation Job Status",
    description="Check the status and result of a previously submitted background video translation job.",
    annotations=ToolAnnotations(
        read_only_hint=True,
        destructive_hint=False,
        idempotent_hint=True,
        open_world_hint=False,
    ),
)
async def tool_get_video_job_status(job_id: str) -> dict:
    """Retrieve background job status by job_id."""
    job = job_manager.get_job(job_id)
    if not job:
        return {"error": "not_found", "message": f"Job '{job_id}' was not found."}
    return job.model_dump()


def create_mcp_asgi_app():
    """Build the Starlette ASGI app for Streamable HTTP MCP transport."""
    return mcp_server.streamable_http_app(
        streamable_http_path="/",
        stateless_http=True,
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
    )
