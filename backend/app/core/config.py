from functools import lru_cache
from typing import Literal
from urllib.parse import quote

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All runtime configuration, read from env / .env. One object, injected everywhere."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    env: Literal["dev", "test", "staging", "prod"] = "dev"
    app_name: str = "InterviewIQ"
    # Web dev server + Capacitor WebView origins (iOS: capacitor://localhost,
    # Android: https://localhost) + Ionic dev server.
    cors_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://localhost:5174",
            "capacitor://localhost",
            "https://localhost",
            "http://localhost",
        ]
    )

    # --- Persistence ---------------------------------------------------------------
    database_url: str = "sqlite+aiosqlite:///./interviewiq.db"
    db_pool_size: int = 10
    db_max_overflow: int = 20
    auto_create_schema: bool = True  # dev convenience; prod runs Alembic instead
    # Cloud: the password is injected by ECS from the RDS-managed secret, so the URL is
    # assembled here instead of storing a full DSN anywhere.
    db_host: str | None = None
    db_port: int = 5432
    db_name: str = "interviewiq"
    db_user: str = "interviewiq"
    db_password: str | None = None

    # --- Shared state / queue --------------------------------------------------------
    # "memory"/"inline" keep everything in-process (dev, tests).
    # "redis"/"arq" make API pods + workers stateless and horizontally scalable.
    redis_url: str = "redis://localhost:6379/0"
    state_backend: Literal["memory", "redis"] = "memory"
    queue_backend: Literal["inline", "arq"] = "inline"
    interview_state_ttl_s: int = 6 * 3600

    # --- Blob storage ------------------------------------------------------------------
    storage_backend: Literal["local", "s3"] = "local"
    storage_local_dir: str = "./.data/blobs"
    s3_bucket: str = "interviewiq"
    s3_endpoint_url: str | None = None  # MinIO in dev
    max_upload_mb: int = 10
    # Absolute API origin for links handed to browsers (signed background URLs).
    # Empty → relative paths; the frontend prefixes its API base.
    public_api_url: str = ""

    # --- Auth ------------------------------------------------------------------------
    # HS256 for dev; in prod point jwt_jwks_url at your IdP (Keycloak/Auth0/Cognito).
    jwt_secret: str = "dev-secret-change-me-min-32-bytes-long"
    jwt_algorithm: str = "HS256"
    jwt_audience: str = "interviewiq"
    jwt_ttl_s: int = 3600

    # --- LLM -------------------------------------------------------------------------
    llm_provider: Literal["fake", "anthropic"] = "fake"
    anthropic_api_key: str | None = None
    # Model routing: cheap/fast model for extraction & live turns, strong model for scoring.
    llm_model_fast: str = "claude-haiku-5-5"
    llm_model_smart: str = "claude-sonnet-5-5"
    llm_timeout_s: float = 60.0
    llm_max_retries: int = 2

    # --- Realtime (LiveKit) ------------------------------------------------------------
    livekit_url: str = "ws://localhost:7880"
    livekit_api_key: str = "devkey"
    livekit_api_secret: str = "secret-at-least-32-chars-long-xxxxx"
    livekit_token_ttl_s: int = 2 * 3600

    # --- Interview policy --------------------------------------------------------------
    # Hard ceiling; each interview style sets its own (lower or equal) limit.
    max_follow_ups_per_question: int = 3
    default_question_count: int = 8

    @model_validator(mode="after")
    def _derive_and_check(self) -> "Settings":
        if self.db_host and self.db_password:
            user, pw = quote(self.db_user, safe=""), quote(self.db_password, safe="")
            self.database_url = (
                f"postgresql+asyncpg://{user}:{pw}@{self.db_host}:{self.db_port}/{self.db_name}"
            )
        if self.env in ("staging", "prod"):
            weak = len(self.jwt_secret) < 32 or self.jwt_secret.startswith(("dev-secret", "set-me"))
            if weak and self.jwt_algorithm.startswith("HS"):
                raise ValueError("JWT_SECRET must be a real secret (>= 32 chars) in staging/prod")
            if self.auto_create_schema:
                self.auto_create_schema = False  # Alembic owns the schema outside dev
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
