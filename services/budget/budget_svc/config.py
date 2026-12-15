
from __future__ import annotations

from functools import lru_cache
from typing import Annotated

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = Field("development", validation_alias=AliasChoices("BUDGET_APP_ENV", "APP_ENV"))
    debug: bool = False

    database_url: str = Field(
        "postgresql+asyncpg://qortex:qortex@localhost:5432/qortex_budget",
        validation_alias=AliasChoices("BUDGET_DATABASE_URL"),
    )
    database_pool_size: int = 10

    secret_key: str = Field("dev-only-CHANGE-THIS-in-production-min-32-chars!!",
                            validation_alias=AliasChoices("SECRET_KEY"))
    algorithm: str = Field("HS512", validation_alias=AliasChoices("ALGORITHM", "JWT_ALGORITHM"))
    previous_secret_keys: str = Field("", validation_alias=AliasChoices("PREVIOUS_SECRET_KEYS"))
    redis_url: str = Field("redis://localhost:6379/0", validation_alias=AliasChoices("REDIS_URL"))

    core_url: str = Field("http://localhost:8000", validation_alias=AliasChoices("QORTEX_CORE_URL"))
    service_key: str = Field("dev-budget-service-key", validation_alias=AliasChoices("BUDGET_SERVICE_KEY"))
    core_timeout_seconds: float = 5.0
    context_cache_seconds: int = Field(30, validation_alias=AliasChoices("BUDGET_CONTEXT_CACHE_SECONDS"))

    boq_provider_url: str = Field("", validation_alias=AliasChoices("BUDGET_BOQ_PROVIDER_URL"))

    allowed_origins: Annotated[list[str], NoDecode] = ["http://localhost:3000"]
    max_upload_mb: int = 15
    report_scheduler_seconds: int = Field(600, validation_alias=AliasChoices("BUDGET_REPORT_SCHEDULER_SECONDS"))

    @field_validator("allowed_origins", mode="before")
    @classmethod
    def _origins(cls, v):
        if isinstance(v, str):
            return [o.strip() for o in v.split(",") if o.strip()]
        return v

    @field_validator("secret_key")
    @classmethod
    def _secret_len(cls, v: str) -> str:
        if len(v) < 32:
            raise ValueError("SECRET_KEY باید دست‌کم ۳۲ نویسه باشد (همان کلید هسته)")
        return v

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    def verification_keys(self) -> list[str]:
        """v8.3.9 (QX-SEC-11): هسته JWT را با کلید جدای «jwt» (مشتق از SECRET_KEY، subkeys.py) امضا می‌کند؛
        کلیدهای خام برای توکن‌های صادرشده پیش از به‌روزرسانی (حداکثر ۷ روز) و کلیدهای قبلی."""
        from .subkeys import key_str
        prev = [k.strip() for k in self.previous_secret_keys.split(",") if k.strip()]
        raw = [self.secret_key, *prev]
        return [*(key_str(k, "jwt") for k in raw), *raw]


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    if s.is_production:
        if s.secret_key.startswith("dev-only") or "change" in s.secret_key.lower():
            raise RuntimeError("SECRET_KEY پیش‌فرض در production مجاز نیست")
        if s.service_key.startswith("dev-"):
            raise RuntimeError("BUDGET_SERVICE_KEY پیش‌فرض در production مجاز نیست")
        if any(o.strip() == "*" for o in s.allowed_origins):
            raise RuntimeError("ALLOWED_ORIGINS نباید «*» باشد")
        if s.debug:
            raise RuntimeError("DEBUG در تولید روشن است")
    return s


settings = get_settings()
