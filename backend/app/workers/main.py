"""arq worker entrypoint:  `arq app.workers.main.WorkerSettings`

Scale horizontally: run N replicas; arq distributes jobs via Redis. Split heavy queues
(e.g. evaluation) onto their own worker deployment with `queue_name` when needed.
"""

from app.core.config import get_settings
from app.core.logging import setup_logging
from app.workers.tasks import TASKS


async def startup(ctx: dict) -> None:
    setup_logging()


def _redis_settings():
    from arq.connections import RedisSettings

    return RedisSettings.from_dsn(get_settings().redis_url)


class WorkerSettings:
    functions = list(TASKS.values())
    on_startup = startup
    max_jobs = 20  # concurrent jobs per worker (all I/O-bound LLM calls)
    job_timeout = 300
    max_tries = 3  # with idempotent jobs, retries are safe
    keep_result = 3600
    redis_settings = _redis_settings()
