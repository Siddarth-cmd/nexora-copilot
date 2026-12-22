import logging
import os
from functools import lru_cache
from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field, ValidationError, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings. Required values fail fast at startup. Secrets are never logged."""

    # Repo-root .env (backend runs from backend/). Real environment variables take precedence.
    model_config = SettingsConfigDict(
        env_file=("../.env", ".env"), hide_input_in_errors=True, extra="ignore", case_sensitive=False
    )

    app_env: Literal["development", "test", "staging", "production"] = "development"
    log_level: Literal["INFO", "WARNING", "ERROR"] = "INFO"
    jooble_india_enabled: bool = False
    jooble_india_api_key: str | None = Field(default=None, repr=False)
    jobs_provider: Literal["disabled", "remotive", "mock"] = "disabled"

    @model_validator(mode="after")
    def validate_environment(self):
        hosted = self.app_env in {"staging", "production"}
        if hosted and self.jobs_provider == "mock":
            raise ValueError("Production cannot use demo listings")
        origins = self.cors_origin_list
        if not origins or not self.supabase_jwt_audience.strip():
            raise ValueError("Configure CORS origins and JWT audience")
        for raw in [self.supabase_url, *origins]:
            url = urlsplit(raw)
            _ = url.port
            local = url.hostname in {"localhost", "127.0.0.1", "::1"}
            if (not url.hostname or "*" in raw or url.netloc.endswith(":") or url.username is not None or url.query or url.fragment
                    or url.path not in ("", "/") or (hosted and local)
                    or (url.scheme != "https" and not (local and url.scheme == "http"))):
                raise ValueError("Use valid HTTPS origins or development loopback URLs")
        db = urlsplit(self.database_url)
        if not db.hostname or not db.path.strip("/") or db.scheme not in {"postgresql", "postgresql+asyncpg", "postgres"}:
            raise ValueError("Configure a PostgreSQL connection")
        if hosted and ((db.username or "").split(".")[0] != "nexora_app"
                       or not db.password or db.hostname in {"127.0.0.1", "localhost", "::1"}
                       or db.query not in {"", "sslmode=verify-full"} or db.fragment
                       or self.supabase_jwt_secret or self.supabase_jwt_audience != "authenticated"):
            raise ValueError("Production requires restricted runtime credentials and JWKS")
        if hosted:
            auth_host = urlsplit(self.supabase_url).hostname
            if auth_host.endswith(".supabase.co"):
                ref = auth_host.removesuffix(".supabase.co")
                direct = db.hostname == f"db.{ref}.supabase.co" and db.username == "nexora_app"
                pooled = (db.hostname.endswith(".pooler.supabase.com")
                          and db.username == f"nexora_app.{ref}")
                if not (direct or pooled) or db.port not in (None, 5432):
                    raise ValueError("Use the matching Supabase project and direct or session port")
            if self.jooble_india_enabled and not (self.jooble_india_api_key or "").strip():
                raise ValueError("Jooble requires regional credentials")
        if min(self.resume_max_bytes, self.resume_parse_max_concurrency,
               self.rate_limit_resume_parses_per_hour, self.task_timeout_resume_parse_seconds,
               self.task_watchdog_interval_seconds, self.task_watchdog_grace_seconds) < 1:
            raise ValueError("Limits and intervals must be positive")
        return self

    ai_global_concurrency: int = Field(4, ge=1, le=16)
    ai_global_per_minute: int = Field(30, ge=1, le=500)
    ai_global_per_day: int = Field(500, ge=1, le=10000)

    cors_origins: str = "http://localhost:5173"

    supabase_url: str = Field(..., min_length=1)
    supabase_jwt_audience: str = "authenticated"
    supabase_jwt_secret: str | None = Field(default=None, repr=False)

    database_url: str = Field(..., min_length=1, repr=False)
    migration_database_url: str | None = Field(default=None, repr=False)

    # AI provider (optional; deterministic fallback when unset)
    ai_enabled: bool = False
    ai_provider: Literal["gemini","groq","deterministic"] = "gemini"
    groq_api_key: str | None = Field(default=None, repr=False)
    groq_model: str = ""
    ai_timeout_seconds: int = Field(15,ge=2,le=25)
    ai_max_retries:int=Field(0,ge=0,le=1)
    ai_daily_limit:int=Field(20,ge=1,le=200)
    ai_minute_limit:int=Field(4,ge=1,le=20)
    gemini_api_key: str | None = Field(default=None, repr=False)
    gemini_model: str = "gemini-2.5-flash"

    # Resume upload and parsing (contract §5, §16)
    resume_max_bytes: int = 5_242_880  # 5 MiB
    resume_parse_max_concurrency: int = 2
    rate_limit_resume_parses_per_hour: int = 10

    # Task runner (contract §2, §16)
    task_timeout_resume_parse_seconds: int = 60
    task_watchdog_interval_seconds: int = 60
    task_watchdog_grace_seconds: int = 30

    @field_validator("supabase_url")
    @classmethod
    def _strip_url(cls, v: str) -> str:
        return v.rstrip("/")

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def jwt_issuer(self) -> str:
        return f"{self.supabase_url}/auth/v1"

    @property
    def jwks_url(self) -> str:
        return f"{self.supabase_url}/auth/v1/.well-known/jwks.json"


@lru_cache
def get_settings() -> Settings:
    try:
        # Only the native development launcher may implicitly read private files.
        env = os.getenv("APP_ENV", "development").lower()
        if env == "development":
            settings = Settings()
            if settings.app_env != "development":
                raise RuntimeError("Set APP_ENV explicitly outside development")
            return settings
        return Settings(_env_file=None)
    except ValidationError:
        logging.getLogger("nexora").error('{"event":"configuration_invalid"}')
        raise RuntimeError("Check environment URLs, credentials and limits") from None
