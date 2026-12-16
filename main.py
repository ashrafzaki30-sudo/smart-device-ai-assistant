"""FastAPI + Streamable HTTP MCP entrypoint for Smart Device Maintenance & Video Translator."""

from __future__ import annotations

from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.auth import BearerAuthMiddleware
from app.config import settings
from app.errors import AppError
from app.jobs import job_manager
from app.mcp_server import create_mcp_asgi_app, mcp_server
from app.schemas import (
    DiagnoseRequest,
    DiagnoseResponse,
    JobStatusResponse,
    MaintenancePlanRequest,
    MaintenancePlanResponse,
    TechnicalVideoExplainRequest,
    TechnicalVideoExplainResponse,
    VideoTranslateRequest,
    VideoTranslateResponse,
)
from app.services.assistant import (
    create_maintenance_plan,
    diagnose_device,
    explain_technical_video,
    translate_video,
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    async with mcp_server.session_manager.run():
        yield


app = FastAPI(
    title=settings.app_name,
    description=(
        "Smart Device AI Assistant API & Remote MCP Server for device troubleshooting, "
        "preventive maintenance planning, video translation with SRT/VTT subtitles, "
        "and simplified technical video explanations."
    ),
    version=settings.app_version,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)
app.add_middleware(BearerAuthMiddleware)


@app.exception_handler(AppError)
async def app_error_handler(_: Request, exc: AppError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": exc.code, "detail": exc.message},
    )


@app.get("/", tags=["System"])
def home():
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "status": "running",
        "mcp_endpoint": "/mcp",
        "docs": "/docs",
        "openapi": "/openapi.json",
    }


@app.get("/health", tags=["System"])
def health():
    return {
        "status": "healthy",
        "llm_configured": bool(settings.llm_api_key),
        "stt_configured": bool(settings.stt_api_key),
        "auth_enabled": bool(settings.api_auth_token),
    }


@app.get("/connector-manifest", tags=["System"])
def connector_manifest():
    """Metadata summary aligned with Muse Connector Platform requirements."""
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "transport": "streamable_http",
        "mcp_path": "/mcp",
        "auth_type": "bearer" if settings.api_auth_token else "none",
        "tools": [
            {"name": "diagnose_device", "access": "read"},
            {"name": "create_maintenance_plan", "access": "read"},
            {"name": "translate_video", "access": "read"},
            {"name": "explain_technical_video", "access": "read"},
            {"name": "submit_video_translation_job", "access": "write"},
            {"name": "get_video_job_status", "access": "read"},
        ],
    }


@app.post("/diagnose", response_model=DiagnoseResponse, tags=["Device Diagnostics"])
async def diagnose_legacy(
    device: str = Query(..., description="Device name or type"),
    problem: str = Query(..., description="Problem description"),
    language: str = Query("ar", description="Response language"),
):
    """Backward-compatible endpoint upgraded to real AI diagnostics."""
    return await diagnose_device(
        DiagnoseRequest(device_type=device, problem_description=problem, language=language)
    )


@app.post("/api/v1/diagnose", response_model=DiagnoseResponse, tags=["Device Diagnostics"])
async def api_diagnose(req: DiagnoseRequest):
    """Analyze a smart device problem and return safe troubleshooting steps."""
    return await diagnose_device(req)


@app.post("/api/v1/maintenance-plan", response_model=MaintenancePlanResponse, tags=["Device Diagnostics"])
async def api_maintenance_plan(req: MaintenancePlanRequest):
    """Generate a tailored preventive maintenance plan for a smart device."""
    return await create_maintenance_plan(req)


@app.post("/api/v1/video/translate", response_model=VideoTranslateResponse, tags=["Video Intelligence"])
async def api_video_translate(req: VideoTranslateRequest):
    """Transcribe (from URL) or translate transcript and generate SRT/VTT subtitles."""
    return await translate_video(req)


@app.post("/api/v1/video/explain", response_model=TechnicalVideoExplainResponse, tags=["Video Intelligence"])
async def api_video_explain(req: TechnicalVideoExplainRequest):
    """Summarize and explain technical video tutorials and terminology in simple language."""
    return await explain_technical_video(req)


@app.post("/api/v1/jobs/video-translate", response_model=JobStatusResponse, tags=["Async Jobs"])
async def api_submit_video_job(req: VideoTranslateRequest):
    """Queue a long-running video translation task and return a job_id."""
    return job_manager.submit_video_translate(req)


@app.get("/api/v1/jobs/{job_id}", response_model=JobStatusResponse, tags=["Async Jobs"])
async def api_get_job(job_id: str):
    """Retrieve status and output of an async video translation job."""
    job = job_manager.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")
    return job


# Mount Streamable HTTP MCP server at /mcp and rewrite /mcp -> /mcp/ to avoid 307 redirects
app.mount("/mcp", create_mcp_asgi_app())


@app.middleware("http")
async def normalize_mcp_path(request: Request, call_next):
    if request.scope.get("path") == "/mcp":
        request.scope["path"] = "/mcp/"
        if "raw_path" in request.scope:
            request.scope["raw_path"] = b"/mcp/"
    return await call_next(request)
