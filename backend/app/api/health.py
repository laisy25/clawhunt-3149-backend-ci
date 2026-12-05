"""健康检查：/healthz 只判进程存活，/healthz/ready 才查依赖。"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from ..cache import Cache, get_cache
from ..config import Settings, get_settings
from ..db import get_session
from ..probes import probe_cache, probe_database
from ..schemas import HealthOut

router = APIRouter(tags=["health"])


@router.get("/healthz", response_model=HealthOut)
def healthz(settings: Settings = Depends(get_settings)) -> HealthOut:
    return HealthOut(status="ok", app_env=settings.app_env, service=settings.service_name)


@router.get("/healthz/ready")
def ready(
    session: Session = Depends(get_session),
    cache: Cache = Depends(get_cache),
) -> JSONResponse:
    db = probe_database(session)
    rc = probe_cache(cache)
    ready_now = bool(db["ok"] and rc["ok"])
    body = {
        "status": "ok" if ready_now else "degraded",
        "checks": {"database": db["ok"], "cache": rc["ok"]},
        "details": {"database": db["detail"], "cache": rc["detail"]},
    }
    return JSONResponse(status_code=200 if ready_now else 503, content=body)
