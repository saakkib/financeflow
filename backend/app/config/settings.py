"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[3]
ENV_FILE = PROJECT_ROOT / ".env"


class Settings(BaseSettings):
    """Typed runtime configuration for FinanceFlow."""

    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE) if ENV_FILE.exists() else None,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application
    app_name: str = "FinanceFlow"
    app_env: str = "development"
    log_level: str = "INFO"

    # Database (PostgreSQL primary)
    database_url: str = (
        "postgresql+psycopg://postgres:postgres@localhost:5432/financeflow"
    )
    allow_sqlite_fallback: bool = False
    sqlite_fallback_path: str = str(
        PROJECT_ROOT / "data" / "processed" / "financeflow_dev.db"
    )

    # Data Generator & Streaming Simulation
    generator_seed: int = 42
    historical_tx_count: int = 100000
    auto_seed_if_empty: bool = False
    auto_seed_tx_count: int = 10000
    stream_interval_ms: int = 1000
    stream_batch_size: int = 3

    # Risk Engine Thresholds (Simulated Analytical Thresholds)
    risk_threshold_medium: int = 30
    risk_threshold_high: int = 60
    risk_threshold_critical: int = 80
    velocity_window_minutes: int = 15
    velocity_max_tx_count: int = 4
    amount_anomaly_multiplier: float = 3.0

    # API & CORS
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
