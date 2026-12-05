"""应用配置：只从环境变量读取，代码里不出现任何真实口令。"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """运行期配置。

    字段名即环境变量名（大小写不敏感）：
    DATABASE_URL / REDIS_URL / APP_ENV / COV_MIN / CACHE_TTL_SECONDS。
    """

    model_config = SettingsConfigDict(extra="ignore", case_sensitive=False)

    app_env: Literal["ci", "dev", "prod"] = "dev"
    service_name: str = "member-space-backend"
    database_url: str = "postgresql+psycopg://app:app@127.0.0.1:5432/app"
    redis_url: str = "redis://127.0.0.1:6379/0"
    cov_min: int = 80
    cache_ttl_seconds: int = 60
    api_prefix: str = "/api/v1"

    @property
    def is_ci(self) -> bool:
        return self.app_env == "ci"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """进程内单例；测试用 `get_settings.cache_clear()` 重置。"""
    return Settings()
