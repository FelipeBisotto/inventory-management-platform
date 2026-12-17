from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings, loaded from environment variables (or a local .env file)."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "FbbStock Inventory API"
    app_version: str = "2.1.0"
    environment: Literal["local", "test", "staging", "production"] = "local"
    log_level: str = "INFO"
    log_json: bool = True

    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/inventory"
    database_pool_size: int = Field(default=5, ge=1)
    database_echo: bool = False

    cors_origins: list[str] = ["http://localhost:5173"]

    # Dashboard and reports look back this many days when no period is given.
    default_period_days: int = Field(default=365, ge=1)
    # Largest page a client can request on list endpoints.
    max_page_size: int = Field(default=100, ge=1)
    # How many products the "most moved" ranking returns.
    top_products_limit: int = Field(default=10, ge=1)

    currency: str = "BRL"
    # Day and month boundaries for reports are computed in the business time zone, not UTC.
    business_timezone: str = "America/Sao_Paulo"

    otel_enabled: bool = False
    otel_service_name: str = "inventory-api"
    otel_exporter_otlp_endpoint: str = "http://localhost:4318"
    otel_metric_export_interval_ms: int = Field(default=15_000, ge=1_000)

    # Order saga with the Order & Checkout service (fbbstock-platform), used by the worker only.
    rabbitmq_url: str = "amqp://guest:guest@localhost:5672/%2F"
    messaging_exchange: str = "fbbstock.events"
    worker_queue: str = "inventory.orders"
    worker_prefetch: int = Field(default=10, ge=1)
    # A message that keeps failing is retried this many times, this far apart, then dead-lettered.
    worker_max_retries: int = Field(default=5, ge=0)
    worker_retry_delay_ms: int = Field(default=5_000, ge=100)


@lru_cache
def get_settings() -> Settings:
    return Settings()
