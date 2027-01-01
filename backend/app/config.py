from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="allow",
        case_sensitive=False,
    )

    app_name: str = Field(default="NCU-TLDR Backend")
    app_version: str = Field(default="0.1.0")
    log_level: str = Field(default="INFO")
    cors_origins: list[str] = Field(
        default=["http://localhost:5173", "http://127.0.0.1:5173"],
    )

    jwt_secret_key: str = Field(..., min_length=1)
    access_token_expire_minutes: int = Field(default=15)
    refresh_token_expire_days: int = Field(default=1)
    refresh_token_remember_me_expire_days: int = Field(default=30)
    cookie_secure: bool = Field(default=True)
    cookie_samesite: str = Field(default="lax")

    database_url: str = Field(..., min_length=1)
    sqlalchemy_echo: bool = Field(default=False)

    # AWS SES
    aws_access_key_id: str = Field(..., min_length=1)
    aws_secret_access_key: str = Field(..., min_length=1)
    aws_region: str = Field(default="ap-southeast-1")
    email_from: str = Field(default="NCU-TLDR <noreply@ncutldr.com>")
    verify_base_url: str = Field(default="https://ncutldr.com")

    # Course sync (ADR 0003). Comma-separated; empty sends no alert mail.
    course_sync_alert_emails: str = Field(default="")
    # Months (Asia/Taipei) the host timer runs daily; keep in step with deploy/systemd.
    course_sync_months: str = Field(default="1,2,5,9,12")
    # In those months, the admin console flags a sync older than this.
    course_sync_overdue_hours: int = Field(default=36)

    # Redis / Arq
    redis_url: str = Field(default="redis://localhost:6379/0")
    arq_queue_name: str = Field(default="background_queue")
    arq_max_jobs: int = Field(default=10)
    arq_job_timeout: int = Field(default=300)
    arq_keep_result: int = Field(default=3600)

    # AI worker / review moderation
    ai_arq_queue_name: str = Field(default="ai_queue")
    ai_worker_max_jobs: int = Field(default=1)
    ai_job_timeout_seconds: int = Field(default=600)
    review_moderation_max_attempts: int = Field(default=3)
    # Defer after an edit so rapid edits merge into one review of the latest version.
    review_moderation_debounce_seconds: int = Field(default=30)
    review_moderation_retry_base_seconds: int = Field(default=30)
    review_moderation_retry_max_seconds: int = Field(default=900)
    # A job running longer than this is recoverable.
    review_moderation_stale_after_seconds: int = Field(default=900)
    # A pending job enqueued earlier than this is re-enqueued by recovery.
    review_moderation_requeue_after_seconds: int = Field(default=300)
    # Placeholder only: NOT calibrated and NOT an approved product threshold.
    review_moderation_confidence_threshold: float = Field(default=0.8)
    jev_provider: str = Field(default="fake")
    # "uncertain" -> needs_review; "accept" -> accepted
    jev_fake_mode: str = Field(default="uncertain")
    # Provider "typesafe" (TypeSafe System One); the key is read from TYPESAFE_API_KEY only.
    typesafe_api_key: str | None = Field(default=None)
    typesafe_base_url: str = Field(default="https://api.typesafe.ai")
    jev_model: str = Field(default="jev-1.16.0")
    jev_request_timeout_seconds: float = Field(default=60)
    jev_input_cost_per_million_usd: float = Field(default=0.042)
    # Review points (rewards). Changes apply to future grants only.
    review_points_base: int = Field(default=5)
    review_points_specific: int = Field(default=20)
    review_points_first_writer: int = Field(default=15)
    # Account credit score (penalties), kept in the credit ledger within 0..credit_score_max.
    credit_score_initial: int = Field(default=100)
    credit_score_max: int = Field(default=100)
    credit_score_penalty: int = Field(default=20)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()  # type: ignore
