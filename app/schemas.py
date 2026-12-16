"""Pydantic v2 request and response schemas for REST and MCP tools."""

from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field


class DiagnoseRequest(BaseModel):
    device_type: str = Field(..., min_length=2, max_length=100, description="Type of device (e.g., smartphone, laptop, router, AC unit)")
    manufacturer: str | None = Field(default=None, max_length=100, description="Device brand/manufacturer (e.g., Samsung, Apple, LG)")
    model: str | None = Field(default=None, max_length=100, description="Specific device model (e.g., Galaxy S24, ThinkPad X1)")
    problem_description: str = Field(..., min_length=5, max_length=2000, description="Detailed description of the issue")
    symptoms: list[str] = Field(default_factory=list, description="Observable symptoms (e.g., overheating, no power, blinking red LED)")
    language: str = Field(default="ar", max_length=32, description="Preferred response language code or name (e.g., ar, en)")


class DiagnoseResponse(BaseModel):
    device_summary: str
    possible_causes: list[str]
    safe_diagnostic_steps: list[str]
    preventive_maintenance: list[str]
    when_to_call_technician: list[str]
    safety_warnings: list[str]
    confidence_note: str


class MaintenancePlanRequest(BaseModel):
    device_type: str = Field(..., min_length=2, max_length=100, description="Type of device")
    manufacturer: str | None = Field(default=None, max_length=100, description="Manufacturer name")
    model: str | None = Field(default=None, max_length=100, description="Model name or number")
    usage_level: Literal["light", "moderate", "heavy"] = Field(default="moderate", description="Typical daily usage intensity")
    language: str = Field(default="ar", max_length=32, description="Preferred response language")


class MaintenancePlanResponse(BaseModel):
    device_summary: str
    daily_or_weekly_checks: list[str]
    monthly_checks: list[str]
    periodic_or_annual_checks: list[str]
    warnings: list[str]


class SubtitleSegment(BaseModel):
    index: int
    start_seconds: float
    end_seconds: float
    text: str
    translated_text: str | None = None


class VideoTranslateRequest(BaseModel):
    video_url: str | None = Field(default=None, description="Direct HTTPS URL to a video or audio file (MP4, WebM, MP3, WAV, M4A)")
    transcript_text: str | None = Field(default=None, max_length=50000, description="Optional raw transcript, SRT, or VTT text if already available")
    source_language: str | None = Field(default=None, max_length=32, description="Source language code (auto-detected if omitted)")
    target_language: str = Field(default="ar", max_length=32, description="Target translation language (default: ar)")
    subtitle_format: Literal["srt", "vtt", "both"] = Field(default="both", description="Subtitle output format")


class VideoTranslateResponse(BaseModel):
    detected_language: str
    target_language: str
    transcript: str
    translated_text: str
    srt_subtitles: str | None = None
    vtt_subtitles: str | None = None
    segments: list[SubtitleSegment] = Field(default_factory=list)


class TechnicalVideoExplainRequest(BaseModel):
    video_url: str | None = Field(default=None, description="Direct HTTPS URL to a technical video or audio file")
    transcript_text: str | None = Field(default=None, max_length=50000, description="Optional transcript or captions text of the technical video")
    topic_hint: str | None = Field(default=None, max_length=200, description="Optional device or topic context")
    target_language: str = Field(default="ar", max_length=32, description="Explanation language (default: ar)")
    detail_level: Literal["brief", "standard", "detailed"] = Field(default="standard", description="Depth of explanation")


class TechnicalTerm(BaseModel):
    term: str
    simple_explanation: str


class TechnicalVideoExplainResponse(BaseModel):
    summary: str
    key_concepts: list[str]
    step_by_step_instructions: list[str]
    technical_terms_explained: list[TechnicalTerm]
    safety_notes: list[str]


class JobStatusResponse(BaseModel):
    job_id: str
    job_type: str
    status: Literal["queued", "processing", "completed", "failed"]
    created_at: str
    updated_at: str
    result: VideoTranslateResponse | None = None
    error: str | None = None
