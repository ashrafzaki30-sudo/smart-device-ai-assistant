"""In-memory async job manager for long-running video translation tasks."""

from __future__ import annotations

import asyncio
from collections import OrderedDict
from datetime import datetime, timezone
import uuid

from app.config import settings
from app.errors import AppError
from app.schemas import JobStatusResponse, VideoTranslateRequest
from app.services.assistant import translate_video


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class JobManager:
    """Bounded in-memory background job registry."""

    def __init__(self, max_jobs: int = 100) -> None:
        self._jobs: OrderedDict[str, JobStatusResponse] = OrderedDict()
        self._max_jobs = max_jobs

    def _trim(self) -> None:
        while len(self._jobs) > self._max_jobs:
            self._jobs.popitem(last=False)

    def submit_video_translate(self, req: VideoTranslateRequest) -> JobStatusResponse:
        job_id = uuid.uuid4().hex[:12]
        now = _utc_now()
        job = JobStatusResponse(
            job_id=job_id,
            job_type="video_translate",
            status="queued",
            created_at=now,
            updated_at=now,
        )
        self._jobs[job_id] = job
        self._trim()
        asyncio.create_task(self._run_video_translate(job_id, req))
        return job

    async def _run_video_translate(self, job_id: str, req: VideoTranslateRequest) -> None:
        job = self._jobs[job_id]
        job.status = "processing"
        job.updated_at = _utc_now()
        try:
            result = await translate_video(req)
            job.result = result
            job.status = "completed"
        except AppError as exc:
            job.status = "failed"
            job.error = exc.message
        except Exception as exc:  # noqa: BLE001
            job.status = "failed"
            job.error = str(exc)
        finally:
            job.updated_at = _utc_now()

    def get_job(self, job_id: str) -> JobStatusResponse | None:
        return self._jobs.get(job_id)


job_manager = JobManager(max_jobs=settings.max_jobs_retained)
