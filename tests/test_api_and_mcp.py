"""Automated tests for Smart Device AI Assistant REST API and Streamable HTTP MCP Server."""

from __future__ import annotations

import json
import pytest
from fastapi.testclient import TestClient

import main as app_module
from app import config as config_module
from app.services import assistant as assistant_module
from app.services.media_stt import validate_public_media_url
from app.errors import ValidationInputError
from app.subtitles import build_srt, build_vtt, text_to_segments


@pytest.fixture(scope="module")
def client():
    with TestClient(app_module.app) as c:
        yield c


def test_health_and_manifest(client):
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "healthy"

    m = client.get("/connector-manifest")
    assert m.status_code == 200
    assert m.json()["transport"] == "streamable_http"
    assert len(m.json()["tools"]) == 6


def test_bearer_auth_enforced_when_token_set(client, monkeypatch):
    monkeypatch.setattr(config_module.settings, "api_auth_token", "secret-test-token")
    # Public health stays accessible
    assert client.get("/health").status_code == 200

    # Protected REST endpoint rejects missing token
    r_unauth = client.post("/api/v1/diagnose", json={"device_type": "laptop", "problem_description": "won't boot"})
    assert r_unauth.status_code == 401

    # Wrong token rejected
    r_wrong = client.post(
        "/api/v1/diagnose",
        headers={"Authorization": "Bearer wrong-token"},
        json={"device_type": "laptop", "problem_description": "won't boot"},
    )
    assert r_wrong.status_code == 401


def test_unconfigured_llm_returns_503_not_fake_data(client, monkeypatch):
    monkeypatch.setattr(config_module.settings, "api_auth_token", "")
    monkeypatch.setattr(config_module.settings, "llm_api_key", "")
    r = client.post(
        "/api/v1/diagnose",
        json={"device_type": "router", "problem_description": "red light blinking"},
    )
    assert r.status_code == 503
    assert r.json()["error"] == "service_not_configured"


def test_ssrf_blocks_localhost_and_private_urls():
    with pytest.raises(ValidationInputError):
        validate_public_media_url("http://127.0.0.1:8000/secret.mp4")
    with pytest.raises(ValidationInputError):
        validate_public_media_url("http://localhost/video.mp4")
    with pytest.raises(ValidationInputError):
        validate_public_media_url("file:///etc/passwd")


def test_subtitle_generation_srt_and_vtt():
    segments = text_to_segments("Hello world this is a technical repair test video", words_per_segment=5, seconds_per_segment=3.0)
    assert len(segments) == 2
    segments[0].translated_text = "مرحبا بالعالم هذا اختبار"
    segments[1].translated_text = "فيديو صيانة تقني"

    srt = build_srt(segments)
    vtt = build_vtt(segments)
    assert "00:00:00,000 --> 00:00:03,000" in srt
    assert "مرحبا بالعالم هذا اختبار" in srt
    assert vtt.startswith("WEBVTT")
    assert "00:00:03.000 --> 00:00:06.000" in vtt


def test_diagnose_and_translate_with_mocked_llm(client, monkeypatch):
    monkeypatch.setattr(config_module.settings, "api_auth_token", "")

    async def fake_chat_json(system_prompt: str, user_prompt: str, temperature: float = 0.2):
        if "diagnostics engineer" in system_prompt:
            return {
                "device_summary": "Samsung Galaxy S24 - بطارية تسخن بسرعة",
                "possible_causes": ["تطبيق يستهلك المعالج في الخلفية", "شاحن غير أصلي"],
                "safe_diagnostic_steps": ["افحص استهلاك البطارية من الإعدادات", "أعد تشغيل الجهاز"],
                "preventive_maintenance": ["استخدم شاحنًا معتمدًا", "تجنب الشحن تحت الوسادة"],
                "when_to_call_technician": ["إذا انتفخت البطارية أو ظهرت رائحة حريق"],
                "safety_warnings": ["لا تحاول فتح الجهاز أو ثقب البطارية"],
                "confidence_note": "تشخيص مبدئي يعتمد على الأعراض المذكورة",
            }
        return {
            "detected_language": "en",
            "translated_full_text": "أهلاً بكم في شرح صيانة الجهاز.",
            "translations": [{"index": 1, "translated_text": "أهلاً بكم في شرح صيانة الجهاز."}],
        }

    monkeypatch.setattr(assistant_module, "chat_json", fake_chat_json)

    r1 = client.post(
        "/api/v1/diagnose",
        json={
            "device_type": "smartphone",
            "manufacturer": "Samsung",
            "model": "Galaxy S24",
            "problem_description": "Phone gets very hot while charging",
            "language": "ar",
        },
    )
    assert r1.status_code == 200
    assert "Samsung Galaxy S24" in r1.json()["device_summary"]

    r2 = client.post(
        "/api/v1/video/translate",
        json={
            "transcript_text": "Welcome to the device maintenance tutorial.",
            "target_language": "ar",
            "subtitle_format": "both",
        },
    )
    assert r2.status_code == 200
    body2 = r2.json()
    assert body2["srt_subtitles"] is not None
    assert body2["vtt_subtitles"] is not None
    assert "أهلاً بكم" in body2["translated_text"]


def test_mcp_streamable_http_initialize_and_list_tools(client, monkeypatch):
    monkeypatch.setattr(config_module.settings, "api_auth_token", "")
    init_payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2025-03-26",
            "capabilities": {},
            "clientInfo": {"name": "muse-test-client", "version": "1.0.0"},
        },
    }
    r_no_slash = client.post(
        "/mcp",
        headers={
            "Accept": "application/json, text/event-stream",
            "Content-Type": "application/json",
        },
        json=init_payload,
        follow_redirects=False,
    )
    assert r_no_slash.status_code == 200
    assert "Smart Device Maintenance & Video Translator" in r_no_slash.text

    r = client.post(
        "/mcp/",
        headers={
            "Accept": "application/json, text/event-stream",
            "Content-Type": "application/json",
        },
        json=init_payload,
    )
    assert r.status_code == 200
    assert "Smart Device Maintenance & Video Translator" in r.text

    list_payload = {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}
    r_tools = client.post(
        "/mcp/",
        headers={
            "Accept": "application/json, text/event-stream",
            "Content-Type": "application/json",
        },
        json=list_payload,
    )
    assert r_tools.status_code == 200
    for tool_name in [
        "diagnose_device",
        "create_maintenance_plan",
        "translate_video",
        "explain_technical_video",
        "submit_video_translation_job",
        "get_video_job_status",
    ]:
        assert tool_name in r_tools.text
