"""Subtitle formatting and timestamp parsing helpers (SRT and WebVTT)."""

from __future__ import annotations

import re
from app.schemas import SubtitleSegment


def _format_timestamp(seconds: float, separator: str) -> str:
    total_ms = max(0, int(round(seconds * 1000)))
    hours, rem = divmod(total_ms, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1_000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}{separator}{ms:03d}"


def build_srt(segments: list[SubtitleSegment], use_translated: bool = True) -> str:
    """Render segments into standard SubRip (.srt) format."""
    blocks: list[str] = []
    for idx, seg in enumerate(segments, start=1):
        text = (seg.translated_text if use_translated and seg.translated_text else seg.text).strip()
        start = _format_timestamp(seg.start_seconds, ",")
        end = _format_timestamp(seg.end_seconds, ",")
        blocks.append(f"{idx}\n{start} --> {end}\n{text}")
    return "\n\n".join(blocks)


def build_vtt(segments: list[SubtitleSegment], use_translated: bool = True) -> str:
    """Render segments into standard WebVTT (.vtt) format."""
    blocks: list[str] = ["WEBVTT"]
    for seg in segments:
        text = (seg.translated_text if use_translated and seg.translated_text else seg.text).strip()
        start = _format_timestamp(seg.start_seconds, ".")
        end = _format_timestamp(seg.end_seconds, ".")
        blocks.append(f"{start} --> {end}\n{text}")
    return "\n\n".join(blocks)


def text_to_segments(text: str, words_per_segment: int = 12, seconds_per_segment: float = 4.0) -> list[SubtitleSegment]:
    """Split plain transcript text into evenly timed subtitle segments when timestamps are absent."""
    cleaned = re.sub(r"\s+", " ", text).strip()
    if not cleaned:
        return []
    words = cleaned.split(" ")
    segments: list[SubtitleSegment] = []
    for i in range(0, len(words), words_per_segment):
        chunk = " ".join(words[i : i + words_per_segment])
        idx = (i // words_per_segment) + 1
        start = (idx - 1) * seconds_per_segment
        end = idx * seconds_per_segment
        segments.append(SubtitleSegment(index=idx, start_seconds=start, end_seconds=end, text=chunk))
    return segments
