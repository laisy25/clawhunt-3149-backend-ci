"""Redis 缓存封装：小接口、可注入、失败不抛到业务层。"""

from __future__ import annotations

import contextlib
import json
from typing import Any

from redis import Redis

from .config import get_settings

_cache: Cache | None = None


class Cache:
    """只暴露本工单用到的三类操作，便于用 fakeredis 替换。"""

    def __init__(self, client: Redis) -> None:
        self._client = client

    @property
    def client(self) -> Redis:
        return self._client

    def ping(self) -> bool:
        try:
            return bool(self._client.ping())
        except Exception:  # noqa: BLE001 - 探活用，任何异常都算不健康
            return False

    def get_json(self, key: str) -> Any | None:
        raw = self._client.get(key)
        if raw is None:
            return None
        if isinstance(raw, bytes):
            raw = raw.decode("utf-8")
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return None

    def set_json(self, key: str, value: Any, ttl_seconds: int | None = None) -> None:
        ttl = ttl_seconds if ttl_seconds is not None else get_settings().cache_ttl_seconds
        self._client.set(key, json.dumps(value, ensure_ascii=False, default=str), ex=ttl)

    def delete(self, key: str) -> int:
        return int(self._client.delete(key))

    def close(self) -> None:
        with contextlib.suppress(Exception):
            self._client.close()


def build_cache() -> Cache:
    settings = get_settings()
    return Cache(Redis.from_url(settings.redis_url, decode_responses=True))


def get_cache() -> Cache:
    """FastAPI 依赖：进程内单例。"""
    global _cache
    if _cache is None:
        _cache = build_cache()
    return _cache


def close_cache() -> None:
    global _cache
    if _cache is not None:
        _cache.close()
    _cache = None
