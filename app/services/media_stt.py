"""Safe media URL downloader and Whisper-compatible Speech-to-Text client."""

from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlparse
import httpx

from app.config import settings
from app.errors import ServiceNotConfiguredError, UpstreamServiceError, ValidationInputError
from app.schemas import SubtitleSegment

ALLOWED_EXTENSIONS = (".mp4", ".webm", ".mp3", ".wav", ".m4a", ".ogg", ".mpeg", ".mpga")


def validate_public_media_url(raw_url: str) -> str:
    """Validate that a media URL is public HTTP/HTTPS and does not target private/loopback IPs."""
    parsed = urlparse(raw_url.strip())
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValidationInputError("video_url must be a valid http:// or https:// URL.")

    hostname = parsed.hostname
    if not hostname:
        raise ValidationInputError("video_url is missing a valid hostname.")

    if hostname.lower() in ("localhost", "127.0.0.1", "::1", "0.0.0.0"):
        raise ValidationInputError("Localhost/loopback URLs are not permitted.")

    try:
        infos = socket.getaddrinfo(hostname, None)
        for info in infos:
            ip_str = info[4][0]
            ip_obj = ipaddress.ip_address(ip_str)
            if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_reserved:
                raise ValidationInputError("Private or internal network URLs are not permitted.")
    except socket.gaierror as exc:
        raise ValidationInputError(f"Could not resolve hostname '{hostname}': {exc}") from exc

    return raw_url.strip()


async def download_media_bytes(url: str) -> tuple[bytes, str, str]:
    """Stream-download a remote media file enforcing max_media_mb."""
    safe_url = validate_public_media_url(url)
    max_bytes = settings.max_media_mb * 1024 * 1024

    try:
        async with httpx.AsyncClient(timeout=settings.request_timeout_seconds, follow_redirects=True) as client:
            async with client.stream("GET", safe_url) as resp:
                if resp.status_code >= 400:
                    raise UpstreamServiceError(f"Failed to download media URL (HTTP {resp.status_code}).")

                content_length = resp.headers.get("content-length")
                if content_length and int(content_length) > max_bytes:
                    raise ValidationInputError(
                        f"Media file exceeds maximum allowed size of {settings.max_media_mb} MB."
                    )

                chunks: list[bytes] = []
                total = 0
                async for chunk in resp.aiter_bytes(chunk_size=65536):
                    total += len(chunk)
                    if total > max_bytes:
                        raise ValidationInputError(
                            f"Media file exceeds maximum allowed size of {settings.max_media_mb} MB."
                        )
                    chunks.append(chunk)

                content_type = resp.headers.get("content-type", "application/octet-stream").split(";")[0].strip()
                path_lower = urlparse(safe_url).path.lower()
                filename = "media.mp4"
                for ext in ALLOWED_EXTENSIONS:
                    if path_lower.endswith(ext):
                        filename = f"media{ext}"
                        break
                else:
                    if "audio/mpeg" in content_type:
                        filename = "media.mp3"
                    elif "audio/wav" in content_type:
                        filename = "media.wav"
                    elif "video/webm" in content_type:
                        filename = "media.webm"

                return b"".join(chunks), filename, content_type
    except httpx.TimeoutException as exc:
        raise UpstreamServiceError(f"Media download timed out: {exc}", status_code=504) from exc
    except httpx.HTTPError as exc:
        raise UpstreamServiceError(f"Media download failed: {exc}") from exc


async def transcribe_media_url(
    video_url: str, source_language: str | None = None
) -> tuple[str, str, list[SubtitleSegment]]:
    """Download media from URL and transcribe with Whisper-compatible STT endpoint."""
    if not settings.stt_api_key:
        raise ServiceNotConfiguredError(
            "Speech-to-Text provider is not configured. Set STT_API_KEY (or GROQ_API_KEY / OPENAI_API_KEY), "
            "or provide transcript_text directly."
        )

    media_bytes, filename, content_type = await download_media_bytes(video_url)
    url = f"{settings.resolved_stt_base_url()}/audio/transcriptions"
    headers = {"Authorization": f"Bearer {settings.stt_api_key}"}

    data: dict[str, str] = {
        "model": settings.resolved_stt_model(),
        "response_format": "verbose_json",
    }
    if source_language:
        data["language"] = source_language

    files = {"file": (filename, media_bytes, content_type)}

    try:
        async with httpx.AsyncClient(timeout=max(settings.request_timeout_seconds, 120.0)) as client:
            resp = await client.post(url, headers=headers, data=data, files=files)
    except httpx.TimeoutException as exc:
        raise UpstreamServiceError(f"STT request timed out: {exc}", status_code=504) from exc
    except httpx.HTTPError as exc:
        raise UpstreamServiceError(f"STT connection failed: {exc}") from exc

    if resp.status_code >= 400:
        raise UpstreamServiceError(f"STT provider returned HTTP {resp.status_code}: {resp.text[:400]}")

    payload = resp.json()
    transcript = str(payload.get("text", "")).strip()
    detected_lang = str(payload.get("language") or source_language or "unknown")

    raw_segments = payload.get("segments") or []
    segments: list[SubtitleSegment] = []
    for idx, seg in enumerate(raw_segments, start=1):
        seg_text = str(seg.get("text", "")).strip()
        if not seg_text:
            continue
        segments.append(
            SubtitleSegment(
                index=idx,
                start_seconds=float(seg.get("start", 0.0)),
                end_seconds=float(seg.get("end", 0.0)),
                text=seg_text,
            )
        )

    return transcript, detected_lang, segments
