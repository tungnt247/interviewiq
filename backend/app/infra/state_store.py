"""Live interview state, shared by every API pod and realtime agent worker.

The scaffold kept sessions in an in-process `session_store`, which pins a user to one
pod and loses the interview on restart. Here state is a small JSON document keyed by
interview id (Redis in prod), plus a per-interview lock so two pods / duplicate STT
events never process the same turn concurrently.
"""

import asyncio
import contextlib
import json
import time
import uuid
from collections.abc import AsyncIterator
from functools import lru_cache
from typing import Protocol

from app.core.config import get_settings


class StateStore(Protocol):
    async def get(self, key: str) -> dict | None: ...
    async def set(self, key: str, value: dict, ttl_s: int) -> None: ...
    async def delete(self, key: str) -> None: ...
    def lock(self, key: str, timeout_s: float = 30) -> contextlib.AbstractAsyncContextManager: ...


class MemoryStateStore:
    def __init__(self) -> None:
        self._data: dict[str, tuple[float, str]] = {}
        self._locks: dict[str, asyncio.Lock] = {}

    async def get(self, key: str) -> dict | None:
        item = self._data.get(key)
        if item is None or item[0] < time.monotonic():
            self._data.pop(key, None)
            return None
        return json.loads(item[1])

    async def set(self, key: str, value: dict, ttl_s: int) -> None:
        self._data[key] = (time.monotonic() + ttl_s, json.dumps(value, ensure_ascii=False))

    async def delete(self, key: str) -> None:
        self._data.pop(key, None)

    @contextlib.asynccontextmanager
    async def lock(self, key: str, timeout_s: float = 30) -> AsyncIterator[None]:
        lk = self._locks.setdefault(key, asyncio.Lock())
        async with asyncio.timeout(timeout_s):
            await lk.acquire()
        try:
            yield
        finally:
            lk.release()


class RedisStateStore:
    def __init__(self, url: str) -> None:
        import redis.asyncio as redis  # optional dependency

        self._r = redis.from_url(url, decode_responses=True)

    async def get(self, key: str) -> dict | None:
        raw = await self._r.get(f"state:{key}")
        return json.loads(raw) if raw else None

    async def set(self, key: str, value: dict, ttl_s: int) -> None:
        await self._r.set(f"state:{key}", json.dumps(value, ensure_ascii=False), ex=ttl_s)

    async def delete(self, key: str) -> None:
        await self._r.delete(f"state:{key}")

    @contextlib.asynccontextmanager
    async def lock(self, key: str, timeout_s: float = 30) -> AsyncIterator[None]:
        token = uuid.uuid4().hex
        name = f"lock:{key}"
        deadline = time.monotonic() + timeout_s
        while not await self._r.set(name, token, nx=True, px=int(timeout_s * 1000)):
            if time.monotonic() > deadline:
                raise TimeoutError(f"Could not acquire {name}")
            await asyncio.sleep(0.05)
        try:
            yield
        finally:
            # Release only if we still own it (compare-and-delete).
            await self._r.eval(
                "if redis.call('get', KEYS[1]) == ARGV[1] then "
                "return redis.call('del', KEYS[1]) else return 0 end",
                1,
                name,
                token,
            )


@lru_cache
def get_state_store() -> StateStore:
    s = get_settings()
    return RedisStateStore(s.redis_url) if s.state_backend == "redis" else MemoryStateStore()
