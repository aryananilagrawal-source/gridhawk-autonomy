import asyncio
from datetime import datetime, timezone
from typing import Any, Callable
from uuid import uuid4


class BackgroundJobQueue:
    """In-process async job queue (drop-in interface for Redis/ARQ worker pools)."""

    def __init__(self) -> None:
        self.jobs: dict[str, dict[str, Any]] = {}

    def submit(self, job_type: str, fn: Callable[..., Any], *args: Any, **kwargs: Any) -> dict[str, Any]:
        job_id = str(uuid4())
        record = {
            "job_id": job_id,
            "job_type": job_type,
            "status": "QUEUED",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "completed_at": None,
            "result": None,
            "error": None,
        }
        self.jobs[job_id] = record

        async def _runner() -> None:
            record["status"] = "RUNNING"
            try:
                res = await fn(*args, **kwargs) if asyncio.iscoroutinefunction(fn) else fn(*args, **kwargs)
                record["result"] = res
                record["status"] = "COMPLETED"
            except Exception as exc:
                record["error"] = str(exc)
                record["status"] = "FAILED"
            finally:
                record["completed_at"] = datetime.now(timezone.utc).isoformat()

        asyncio.create_task(_runner())
        return record

    def get(self, job_id: str) -> dict[str, Any] | None:
        return self.jobs.get(job_id)


job_queue = BackgroundJobQueue()
