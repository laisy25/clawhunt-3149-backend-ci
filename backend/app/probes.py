"""就绪探针：数据库与缓存各自独立，任一失败都返回可读原因。"""

from __future__ import annotations

from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from .cache import Cache


def probe_database(session: Session) -> dict[str, Any]:
    try:
        session.execute(text("select 1")).scalar_one()
        return {"ok": True, "detail": "select 1"}
    except Exception as exc:  # noqa: BLE001 - 探针需要吞掉异常并回报
        return {"ok": False, "detail": type(exc).__name__}


def probe_cache(cache: Cache) -> dict[str, Any]:
    ok = cache.ping()
    return {"ok": ok, "detail": "ping" if ok else "unreachable"}
