"""Core Smart Device AI Assistant workflows shared by REST API and MCP tools."""

from __future__ import annotations

from app.errors import ValidationInputError
from app.schemas import (
    DiagnoseRequest,
    DiagnoseResponse,
    MaintenancePlanRequest,
    MaintenancePlanResponse,
    SubtitleSegment,
    TechnicalTerm,
    TechnicalVideoExplainRequest,
    TechnicalVideoExplainResponse,
    VideoTranslateRequest,
    VideoTranslateResponse,
)
from app.services.llm_client import chat_json
from app.services.media_stt import transcribe_media_url
from app.subtitles import build_srt, build_vtt, text_to_segments


async def diagnose_device(req: DiagnoseRequest) -> DiagnoseResponse:
    """Analyze device issue and return safe, structured troubleshooting guidance."""
    system_prompt = (
        "You are a senior smart device hardware & software diagnostics engineer. "
        "Always prioritize user safety (warn against opening high-voltage parts, swelling batteries, or voiding warranties). "
        "Respond ONLY with a valid JSON object matching these exact keys:\n"
        '{"device_summary": str, "possible_causes": [str], "safe_diagnostic_steps": [str], '
        '"preventive_maintenance": [str], "when_to_call_technician": [str], '
        '"safety_warnings": [str], "confidence_note": str}.'
    )
    user_prompt = (
        f"Language for all output text: {req.language}\n"
        f"Device Type: {req.device_type}\n"
        f"Manufacturer: {req.manufacturer or 'Not specified'}\n"
        f"Model: {req.model or 'Not specified'}\n"
        f"Symptoms: {', '.join(req.symptoms) if req.symptoms else 'None listed'}\n"
        f"Problem Description: {req.problem_description}"
    )

    data = await chat_json(system_prompt, user_prompt, temperature=0.2)
    return DiagnoseResponse(
        device_summary=str(data.get("device_summary", "")),
        possible_causes=[str(x) for x in data.get("possible_causes", [])],
        safe_diagnostic_steps=[str(x) for x in data.get("safe_diagnostic_steps", [])],
        preventive_maintenance=[str(x) for x in data.get("preventive_maintenance", [])],
        when_to_call_technician=[str(x) for x in data.get("when_to_call_technician", [])],
        safety_warnings=[str(x) for x in data.get("safety_warnings", [])],
        confidence_note=str(data.get("confidence_note", "")),
    )


async def create_maintenance_plan(req: MaintenancePlanRequest) -> MaintenancePlanResponse:
    """Generate a tailored preventive maintenance schedule for a smart device."""
    system_prompt = (
        "You are a smart device reliability & maintenance specialist. "
        "Respond ONLY with a valid JSON object matching these exact keys:\n"
        '{"device_summary": str, "daily_or_weekly_checks": [str], '
        '"monthly_checks": [str], "periodic_or_annual_checks": [str], "warnings": [str]}.'
    )
    user_prompt = (
        f"Language for all output text: {req.language}\n"
        f"Device Type: {req.device_type}\n"
        f"Manufacturer: {req.manufacturer or 'Not specified'}\n"
        f"Model: {req.model or 'Not specified'}\n"
        f"Usage Level: {req.usage_level}"
    )

    data = await chat_json(system_prompt, user_prompt, temperature=0.2)
    return MaintenancePlanResponse(
        device_summary=str(data.get("device_summary", "")),
        daily_or_weekly_checks=[str(x) for x in data.get("daily_or_weekly_checks", [])],
        monthly_checks=[str(x) for x in data.get("monthly_checks", [])],
        periodic_or_annual_checks=[str(x) for x in data.get("periodic_or_annual_checks", [])],
        warnings=[str(x) for x in data.get("warnings", [])],
    )


async def _resolve_transcript_and_segments(
    video_url: str | None, transcript_text: str | None, source_language: str | None
) -> tuple[str, str, list[SubtitleSegment]]:
    if not video_url and not transcript_text:
        raise ValidationInputError("Provide either 'video_url' or 'transcript_text'.")

    if video_url:
        transcript, detected_lang, segments = await transcribe_media_url(video_url, source_language)
        if not segments and transcript:
            segments = text_to_segments(transcript)
        return transcript, detected_lang, segments

    assert transcript_text is not None
    cleaned = transcript_text.strip()
    segments = text_to_segments(cleaned)
    return cleaned, source_language or "auto", segments


async def translate_video(req: VideoTranslateRequest) -> VideoTranslateResponse:
    """Transcribe (if video_url), translate into target_language, and generate SRT/VTT subtitles."""
    transcript, detected_lang, segments = await _resolve_transcript_and_segments(
        req.video_url, req.transcript_text, req.source_language
    )

    system_prompt = (
        "You are an expert technical video translator and subtitler. "
        "Translate each numbered segment accurately into the target language while keeping subtitle lines concise and natural. "
        "Respond ONLY with a valid JSON object matching:\n"
        '{"detected_language": str, "translated_full_text": str, "translations": [{"index": int, "translated_text": str}]}.'
    )
    segment_lines = "\n".join(f"[{s.index}] {s.text}" for s in segments)
    user_prompt = (
        f"Target Language: {req.target_language}\n"
        f"Source Language Hint: {detected_lang}\n"
        f"Segments:\n{segment_lines}"
    )

    data = await chat_json(system_prompt, user_prompt, temperature=0.1)
    translation_map = {
        int(item["index"]): str(item["translated_text"])
        for item in data.get("translations", [])
        if "index" in item and "translated_text" in item
    }

    for seg in segments:
        seg.translated_text = translation_map.get(seg.index, seg.text)

    translated_text = str(data.get("translated_full_text") or " ".join(s.translated_text or s.text for s in segments))
    final_detected = str(data.get("detected_language") or detected_lang)

    srt_out = build_srt(segments) if req.subtitle_format in ("srt", "both") else None
    vtt_out = build_vtt(segments) if req.subtitle_format in ("vtt", "both") else None

    return VideoTranslateResponse(
        detected_language=final_detected,
        target_language=req.target_language,
        transcript=transcript,
        translated_text=translated_text,
        srt_subtitles=srt_out,
        vtt_subtitles=vtt_out,
        segments=segments,
    )


async def explain_technical_video(req: TechnicalVideoExplainRequest) -> TechnicalVideoExplainResponse:
    """Summarize and explain technical video instructions and terminology in simple language."""
    transcript, _, _ = await _resolve_transcript_and_segments(req.video_url, req.transcript_text, None)

    system_prompt = (
        "You are an expert technical educator who explains complex device repair and engineering videos clearly. "
        "Respond ONLY with a valid JSON object matching:\n"
        '{"summary": str, "key_concepts": [str], "step_by_step_instructions": [str], '
        '"technical_terms_explained": [{"term": str, "simple_explanation": str}], "safety_notes": [str]}.'
    )
    user_prompt = (
        f"Explanation Language: {req.target_language}\n"
        f"Detail Level: {req.detail_level}\n"
        f"Topic Hint: {req.topic_hint or 'General technical / device maintenance'}\n"
        f"Video Transcript:\n{transcript[:25000]}"
    )

    data = await chat_json(system_prompt, user_prompt, temperature=0.2)
    terms = [
        TechnicalTerm(term=str(t.get("term", "")), simple_explanation=str(t.get("simple_explanation", "")))
        for t in data.get("technical_terms_explained", [])
        if isinstance(t, dict)
    ]

    return TechnicalVideoExplainResponse(
        summary=str(data.get("summary", "")),
        key_concepts=[str(x) for x in data.get("key_concepts", [])],
        step_by_step_instructions=[str(x) for x in data.get("step_by_step_instructions", [])],
        technical_terms_explained=terms,
        safety_notes=[str(x) for x in data.get("safety_notes", [])],
    )
