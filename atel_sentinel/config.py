"""Configuration management for ATel-Sentinel using environment variables."""

from pathlib import Path
from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Model Configuration
    GEMINI_API_KEY: Optional[str] = None
    PRIMARY_MODEL: str = "gemini-3.7-flash"
    
    # Local Fallback (Fast Gemma 4 E2B MLX model)
    OLLAMA_HOST: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "gemma4:e2b-mlx"
    ENABLE_LOCAL_FALLBACK: bool = True
    LLM_TIMEOUT_SECONDS: float = 20.0
    
    # Storage Configuration
    DATA_DIR: Path = Path("data")
    DUCKDB_PATH: Path = Path("data/atel_sentinel.duckdb")
    LANCEDB_URI: Path = Path("data/lancedb")
    
    # Memgraph In-Memory Knowledge Graph Configuration
    MEMGRAPH_HOST: str = "localhost"
    MEMGRAPH_PORT: int = 7687
    MEMGRAPH_USER: str = ""
    MEMGRAPH_PASSWORD: str = ""
    ENABLE_MEMGRAPH_SYNC: bool = True
    
    # Ingestion Configuration
    ATEL_RSS_URL: str = "https://www.astronomerstelegram.org/?rss"
    ATEL_BASE_URL: str = "https://www.astronomerstelegram.org"
    POLL_INTERVAL_SECONDS: int = 300
    
    # Logging & Debug
    LOG_LEVEL: str = "INFO"
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )


settings = Settings()
settings.DATA_DIR.mkdir(parents=True, exist_ok=True)
