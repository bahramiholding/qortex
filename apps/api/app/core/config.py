
from functools import lru_cache

try:
    from typing import Annotated, Literal

    from pydantic import Field, computed_field, field_validator, model_validator
    from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict
    _HAS_PYDANTIC = True
except ImportError:
    _HAS_PYDANTIC = False


if _HAS_PYDANTIC:

    class Settings(BaseSettings):
        model_config = SettingsConfigDict(
            env_file=".env",
            env_file_encoding="utf-8",
            case_sensitive=False,
            extra="ignore",
        )

        app_name: str = "Qortex"
        app_env: Literal["development", "staging", "production"] = "development"
        debug: bool = False
        allowed_origins: Annotated[list[str], NoDecode] = Field(
            default=["http://localhost:3000", "http://localhost:5173"]
        )
        frontend_url: str = Field(default="http://localhost:3000")

        database_url: str = Field(
            default="postgresql+asyncpg://bizplan:password@localhost:5432/bizplan_db"
        )
        database_pool_size: int = 20
        database_max_overflow: int = 0

        redis_url: str = "redis://localhost:6379/0"
        redis_cache_ttl: int = 3600

        platform_domain: str = Field(default="qortex.ir")
        tenancy_enabled: bool = Field(default=False)
        deployment_signing_key: str = Field(default="")

        secret_key: str = Field(
            default="dev-only-CHANGE-THIS-in-production-min-32-chars!!",
            min_length=32,
        )
        algorithm: str = "HS512"
        access_token_expire_minutes: int = 30
        refresh_token_expire_days: int = 7
        previous_secret_keys: str = ""

        audit_retention_days: int = 90
        audit_archive_dir: str = "./logs/audit-archive"
        audit_archive_keep_days: int = 365

        audit_alerts_enabled: bool = True
        audit_alert_min_severity: Literal["high", "critical"] = "critical"
        audit_alert_cooldown_minutes: int = 15

        siem_sink: Literal["", "file", "syslog", "http"] = ""
        siem_file_path: str = "./logs/siem.jsonl"
        siem_syslog_host: str = ""
        siem_syslog_port: int = 514
        siem_syslog_protocol: Literal["udp", "tcp"] = "udp"
        siem_http_url: str = ""
        siem_http_token: str = ""
        siem_min_severity: Literal["low", "medium", "high", "critical"] = "medium"

        access_review_interval_days: int = 90

        erasure_grace_days: int = 7

        openai_api_key: str = ""
        openai_model: str = "gpt-4o"
        openai_base_url: str = ""
        ai_cache_ttl: int = 86400

        notify_base_url: str = ""
        notify_api_key: str = ""
        budget_service_key: str = ""

        google_oauth_client_id: str = ""
        google_oauth_client_secret: str = ""
        # نشانی بازگشت OAuth گوگل‌درایو — همین مقدار در Google Cloud Console ثبت شود.
        # خالی = {FRONTEND_URL}/api/v1/backup/google-drive/callback
        google_oauth_redirect_uri: str = ""

        gateway_allow_private_hosts: bool = False
        captcha_required: bool = True
        captcha_image: bool = True   # v8.4.2: سؤال امنیتی به‌صورت تصویر (false = متن، مثل قبل)
        sms_daily_per_phone: int = 10    # v8.4.2: سقف روزانهٔ پیامک هر شماره (۰ = خاموش)
        sms_daily_per_ip: int = 200      # v8.4.2: سقف روزانهٔ پیامک هر IP (CGNAT اپراتورها؛ ۰ = خاموش)
        # v8.3: وقتی سرویس پیامکِ فعال هست، ثبت‌نام فقط با موبایلِ تأییدشده با کد پیامکی انجام می‌شود
        register_phone_otp: bool = True

        gateway_cert_pins: str = ""

        throttle_read_per_minute: int = 300
        throttle_write_per_minute: int = 60
        throttle_burst: int = 40

        storage_backend: Literal["local", "s3"] = "local"
        aws_access_key_id: str = ""
        aws_secret_access_key: str = ""
        aws_bucket_name: str = "bizplan-files"
        aws_region: str = "us-east-1"
        local_storage_path: str = "./storage"

        exchange_rate_api_key: str = ""
        exchange_rate_cache_ttl: int = 3600
        metals_api_key: str = ""
        metals_api_url: str = "https://metals-api.com/api/latest"
        # نرخ برخط: gheymat (پیش‌فرض، رایگان تا ۲۵۰ درخواست در روز) | navasan (کلید EXCHANGE_RATE_API_KEY) | none
        price_provider: Literal["gheymat", "navasan", "none"] = "gheymat"
        gheymat_api_url: str = "https://backend.gheymat.online"
        gheymat_api_token: str = ""          # فقط طرح پولی (سرآیند x-api-token)
        gheymat_price_source: str = "GHEYMAT"
        gheymat_price_field: Literal["buy", "sell", "mid"] = "buy"
        price_cache_ttl: int = 900           # ۱۵ دقیقه ≈ ۹۶ درخواست در روز

        smtp_host: str = "smtp.gmail.com"
        smtp_port: int = 587
        smtp_user: str = ""
        smtp_password: str = ""
        email_from: str = "noreply@bizplan.ir"

        @computed_field
        @property
        def is_production(self) -> bool:
            return self.app_env == "production"

        @field_validator("secret_key")
        @classmethod
        def validate_secret_key(cls, v: str) -> str:
            if len(v) < 32:
                raise ValueError("SECRET_KEY باید حداقل ۳۲ کاراکتر باشد")
            return v

        @field_validator("allowed_origins", mode="before")
        @classmethod
        def parse_origins(cls, v: str | list) -> list[str]:
            if isinstance(v, str):
                return [origin.strip() for origin in v.split(",")]
            return v

        @model_validator(mode="after")
        def _production_guard(self):
            if self.app_env != "production":
                return self
            problems = []
            if self.secret_key.startswith("dev-only") or "change" in self.secret_key.lower():
                problems.append("SECRET_KEY پیش‌فرض است")
            elif len(self.secret_key) < 64:
                problems.append("SECRET_KEY کوتاه‌تر از ۶۴ کاراکتر است")
            if self.debug:
                problems.append("DEBUG در تولید روشن است")
            if any(o.strip() == "*" for o in self.allowed_origins):
                problems.append("ALLOWED_ORIGINS نباید «*» باشد (همراه با کوکی/اعتبارنامه)")
            if not self.captcha_required:
                problems.append("CAPTCHA_REQUIRED در تولید خاموش است")
            if self.budget_service_key and self.budget_service_key.startswith("dev-"):
                problems.append("BUDGET_SERVICE_KEY پیش‌فرض است")
            if problems:
                raise ValueError("تنظیمات تولید ناامن: " + "؛ ".join(problems))
            return self

else:
    import os
    from dataclasses import dataclass, field

    def _env_list(key: str, default: list[str]) -> list[str]:
        raw = os.environ.get(key)
        if not raw:
            return default
        return [x.strip() for x in raw.split(",")]

    @dataclass
    class Settings:
        app_name: str = "Qortex"
        app_env: str = "development"
        debug: bool = False
        allowed_origins: list[str] = field(
            default_factory=lambda: _env_list(
                "ALLOWED_ORIGINS", ["http://localhost:3000", "http://localhost:5173"]
            )
        )
        frontend_url: str = os.environ.get("FRONTEND_URL", "http://localhost:3000")
        database_url: str = os.environ.get(
            "DATABASE_URL", "postgresql+asyncpg://bizplan:password@localhost:5432/bizplan_db"
        )
        database_pool_size: int = 20
        database_max_overflow: int = 0
        redis_url: str = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
        redis_cache_ttl: int = 3600

        platform_domain: str = os.environ.get("PLATFORM_DOMAIN", "qortex.ir")
        tenancy_enabled: bool = os.environ.get("TENANCY_ENABLED", "").lower() in ("1", "true", "yes")
        deployment_signing_key: str = os.environ.get("DEPLOYMENT_SIGNING_KEY", "")
        secret_key: str = os.environ.get(
            "SECRET_KEY", "dev-only-CHANGE-THIS-in-production-min-32-chars!!"
        )
        algorithm: str = "HS512"
        access_token_expire_minutes: int = 30
        refresh_token_expire_days: int = 7
        previous_secret_keys: str = os.environ.get("PREVIOUS_SECRET_KEYS", "")
        audit_retention_days: int = int(os.environ.get("AUDIT_RETENTION_DAYS", "90"))
        audit_archive_dir: str = os.environ.get("AUDIT_ARCHIVE_DIR", "./logs/audit-archive")
        audit_archive_keep_days: int = int(os.environ.get("AUDIT_ARCHIVE_KEEP_DAYS", "365"))
        audit_alerts_enabled: bool = os.environ.get("AUDIT_ALERTS_ENABLED", "1").lower() not in ("0", "false", "no")
        audit_alert_min_severity: str = os.environ.get("AUDIT_ALERT_MIN_SEVERITY", "critical")
        audit_alert_cooldown_minutes: int = int(os.environ.get("AUDIT_ALERT_COOLDOWN_MINUTES", "15"))
        siem_sink: str = os.environ.get("SIEM_SINK", "")
        siem_file_path: str = os.environ.get("SIEM_FILE_PATH", "./logs/siem.jsonl")
        siem_syslog_host: str = os.environ.get("SIEM_SYSLOG_HOST", "")
        siem_syslog_port: int = int(os.environ.get("SIEM_SYSLOG_PORT", "514"))
        siem_syslog_protocol: str = os.environ.get("SIEM_SYSLOG_PROTOCOL", "udp")
        siem_http_url: str = os.environ.get("SIEM_HTTP_URL", "")
        siem_http_token: str = os.environ.get("SIEM_HTTP_TOKEN", "")
        siem_min_severity: str = os.environ.get("SIEM_MIN_SEVERITY", "medium")
        access_review_interval_days: int = int(os.environ.get("ACCESS_REVIEW_INTERVAL_DAYS", "90"))
        erasure_grace_days: int = int(os.environ.get("ERASURE_GRACE_DAYS", "7"))
        gateway_cert_pins: str = os.environ.get("GATEWAY_CERT_PINS", "")
        openai_api_key: str = os.environ.get("OPENAI_API_KEY", "")
        openai_model: str = os.environ.get("OPENAI_MODEL", "gpt-4o")
        openai_base_url: str = os.environ.get("OPENAI_BASE_URL", "")
        ai_cache_ttl: int = 86400
        notify_base_url: str = os.environ.get("NOTIFY_BASE_URL", "")
        notify_api_key: str = os.environ.get("NOTIFY_API_KEY", "")
        budget_service_key: str = os.environ.get("BUDGET_SERVICE_KEY", "")
        google_oauth_client_id: str = os.environ.get("GOOGLE_OAUTH_CLIENT_ID", "")
        google_oauth_client_secret: str = os.environ.get("GOOGLE_OAUTH_CLIENT_SECRET", "")
        google_oauth_redirect_uri: str = os.environ.get("GOOGLE_OAUTH_REDIRECT_URI", "")
        gateway_allow_private_hosts: bool = os.environ.get("GATEWAY_ALLOW_PRIVATE_HOSTS", "").lower() in ("1", "true", "yes")
        captcha_required: bool = os.environ.get("CAPTCHA_REQUIRED", "true").lower() not in ("0", "false", "no")
        captcha_image: bool = os.environ.get("CAPTCHA_IMAGE", "true").lower() not in ("0", "false", "no")
        sms_daily_per_phone: int = int(os.environ.get("SMS_DAILY_PER_PHONE", "10") or 10)
        sms_daily_per_ip: int = int(os.environ.get("SMS_DAILY_PER_IP", "200") or 200)
        register_phone_otp: bool = os.environ.get("REGISTER_PHONE_OTP", "true").lower() not in ("0", "false", "no")
        throttle_read_per_minute: int = int(os.environ.get("THROTTLE_READ_PER_MINUTE", "300"))
        throttle_write_per_minute: int = int(os.environ.get("THROTTLE_WRITE_PER_MINUTE", "60"))
        throttle_burst: int = int(os.environ.get("THROTTLE_BURST", "40"))
        storage_backend: str = os.environ.get("STORAGE_BACKEND", "local")
        aws_access_key_id: str = ""
        aws_secret_access_key: str = ""
        aws_bucket_name: str = "bizplan-files"
        aws_region: str = "us-east-1"
        local_storage_path: str = os.environ.get("LOCAL_STORAGE_PATH", "./storage")
        exchange_rate_api_key: str = os.environ.get("EXCHANGE_RATE_API_KEY", "")
        exchange_rate_cache_ttl: int = 3600
        price_provider: str = os.environ.get("PRICE_PROVIDER", "gheymat")
        gheymat_api_url: str = os.environ.get("GHEYMAT_API_URL", "https://backend.gheymat.online")
        gheymat_api_token: str = os.environ.get("GHEYMAT_API_TOKEN", "")
        gheymat_price_source: str = os.environ.get("GHEYMAT_PRICE_SOURCE", "GHEYMAT")
        gheymat_price_field: str = os.environ.get("GHEYMAT_PRICE_FIELD", "buy")
        price_cache_ttl: int = int(os.environ.get("PRICE_CACHE_TTL", "900"))
        metals_api_key: str = os.environ.get("METALS_API_KEY", "")
        metals_api_url: str = os.environ.get("METALS_API_URL", "https://metals-api.com/api/latest")
        smtp_host: str = "smtp.gmail.com"
        smtp_port: int = 587
        smtp_user: str = ""
        smtp_password: str = ""
        email_from: str = "noreply@bizplan.ir"

        @property
        def is_production(self) -> bool:
            return self.app_env == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()


def _upper_alias(self, name: str):
    if name.isupper():
        lower = name.lower()
        try:
            return object.__getattribute__(self, lower)
        except AttributeError:
            pass
        if hasattr(type(self), lower):
            return getattr(self, lower)
    raise AttributeError(name)


type(settings).__getattr__ = _upper_alias
