"""Central configuration. Every secret comes from the environment; nothing is hardcoded."""
from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="EWUNET_", env_file=(".env", "../.env"), extra="ignore")
    env: str = "development"  # development | production | test
    database_url: str = "sqlite:///./ewunet_dev.db"  # use postgresql+psycopg://... in Compose
    secret_key: str = Field(default="", description="Required. Used to derive CSRF tokens.")
    allowed_origins: list[str] = ["http://localhost:3000"]
    cookie_secure: bool = False  # MUST be true behind HTTPS in production
    session_ttl_hours: int = 24 * 7
    storage_dir: Path = Path("./private_storage")
    model_registry: Path = Path("../model_artifacts/registry.json")

    # --- auth policy
    password_min_length: int = 10
    login_max_failures: int = 5
    login_window_seconds: int = 15 * 60
    reset_token_ttl_minutes: int = 30
    verify_token_ttl_hours: int = 48

    # --- upload limits (standard defaults; see docs/ARCHITECTURE.md)
    max_image_bytes: int = 10 * 1024 * 1024
    max_image_pixels: int = 25_000_000
    min_image_side: int = 64
    max_video_bytes: int = 100 * 1024 * 1024
    max_video_seconds: int = 60
    video_frame_interval_s: float = 1.0
    video_max_frames: int = 60
    video_max_frame_pixels: int = 8_300_000  # 4K
    video_job_timeout_s: int = 600
    max_request_bytes: int = 110 * 1024 * 1024
    upload_rate_per_hour: int = 30
    face_gate: bool = True  # Model 1 only understands faces; skip images with none
    job_backend: str = "thread"  # thread (single worker, local PC) | sync (tests) | celery (P6)

    # --- email (professional sender configured by the operator)
    mail_backend: str = "console"  # console | smtp
    mail_from: str = "Ewunet AI <no-reply@example.com>"
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    frontend_base_url: str = "http://localhost:3000"

    @field_validator("secret_key")
    @classmethod
    def _need_secret(cls, v: str, info):
        # Fail closed: never run with an empty/guessable secret outside tests.
        if not v and info.data.get("env") != "test":
            raise ValueError("EWUNET_SECRET_KEY must be set (generate with: python -c 'import secrets;print(secrets.token_urlsafe(48))')")
        return v or "test-only-secret"


@lru_cache
def get_settings() -> Settings:
    return Settings()
