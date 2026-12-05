"""应用入口：create_app() 供测试复用，app 供 uvicorn 使用。"""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI

from .api import health, members, spaces
from .cache import close_cache
from .config import get_settings
from .db import dispose_engine


@asynccontextmanager
async def lifespan(_: FastAPI):
    yield
    close_cache()
    dispose_engine()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.service_name,
        version="0.1.0",
        lifespan=lifespan,
    )
    app.include_router(health.router)
    app.include_router(members.router, prefix=settings.api_prefix)
    app.include_router(spaces.router, prefix=settings.api_prefix)
    return app


app = create_app()
