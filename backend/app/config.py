"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # App
    app_name: str = "DocuNova"
    app_version: str = "1.0.0"
    app_env: str = "development"
    debug: bool = False
    secret_key: str = "dev-only-change-in-production-pdf-master-pro-secret"
    access_token_expire_minutes: int = 60 * 24
    cors_origins: str = "http://localhost:5173,http://localhost:3000,http://127.0.0.1:5173"

    # Limits & storage
    max_upload_size_mb: int = 100
    max_files_per_job: int = 30
    temp_storage_dir: str = "./tmp_storage"
    file_retention_minutes: int = 60
    cleanup_interval_minutes: int = 15

    # Database
    database_url: str = "sqlite:///./pdf_master_pro.db"

    # Background processing
    use_celery: bool = False
    redis_url: str = "redis://localhost:6379/0"
    worker_concurrency: int = 4
    job_timeout_seconds: int = 300

    # S3 storage (optional)
    storage_backend: str = "local"  # "local" or "s3"
    s3_endpoint_url: str = ""
    s3_access_key_id: str = ""
    s3_secret_access_key: str = ""
    s3_bucket_name: str = "pdf-master-pro"
    s3_region: str = "us-east-1"

    # AI provider (optional, backend-only)
    ai_provider: str = "openai"
    ai_api_key: str = ""
    ai_model: str = "gpt-4o-mini"
    ai_base_url: str = "https://api.openai.com/v1"

    # Security
    rate_limit_default: str = "120/minute"
    rate_limit_process: str = "30/minute"
    clamav_host: str = ""
    clamav_port: int = 3310

    # Optional signing cert
    signing_cert_path: str = ""
    signing_key_path: str = ""

    @property
    def max_upload_size_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def storage_path(self) -> Path:
        p = Path(self.temp_storage_dir).resolve()
        p.mkdir(parents=True, exist_ok=True)
        return p


@lru_cache
def get_settings() -> Settings:
    return Settings()

