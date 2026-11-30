"""Background job port.

inline → run the job in-process right away (dev/tests, zero infra)
arq    → push to Redis; `arq app.workers.main.WorkerSettings` pods consume it.
         Scale by adding worker replicas (HPA on queue depth).

Jobs must be idempotent: they load the entity, skip if already done, and are keyed by
`_job_id` so a duplicate enqueue is a no-op.
"""

import logging
from functools import lru_cache
from typing import Any, Protocol

from app.core.config import get_settings

log = logging.getLogger(__name__)


class TaskQueue(Protocol):
    async def enqueue(self, task: str, *, job_id: str | None = None, **kwargs: Any) -> None: ...


class InlineQueue:
    async def enqueue(self, task: str, *, job_id: str | None = None, **kwargs: Any) -> None:
        from app.workers.tasks import TASKS

        log.info("inline job", extra={"job": task})
        await TASKS[task]({"queue": self}, **kwargs)


class ArqQueue:
    def __init__(self, redis_url: str) -> None:
        self._redis_url = redis_url
        self._pool = None

    async def _get_pool(self):
        if self._pool is None:
            from arq import create_pool
            from arq.connections import RedisSettings

            self._pool = await create_pool(RedisSettings.from_dsn(self._redis_url))
        return self._pool

    async def enqueue(self, task: str, *, job_id: str | None = None, **kwargs: Any) -> None:
        pool = await self._get_pool()
        await pool.enqueue_job(task, _job_id=job_id, **kwargs)


@lru_cache
def get_queue() -> TaskQueue:
    s = get_settings()
    return ArqQueue(s.redis_url) if s.queue_backend == "arq" else InlineQueue()
