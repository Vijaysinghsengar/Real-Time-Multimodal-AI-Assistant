import os
from pathlib import Path
from typing import List, Optional
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    """
    Application Settings powered by Pydantic V2.
    Provides strict type-checking, environment variable parsing, and default fallbacks.
    """
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore"
    )

    PROJECT_NAME: str = "Real-Time Multimodal AI Assistant"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"
    DEBUG: bool = True

    # Database Configuration (PostgreSQL + Asyncpg with SQLite async fallback)
    # Default URL can be overridden in .env or docker-compose
    DATABASE_URL: str = Field(
        default="postgresql+asyncpg://postgres:postgres@localhost:5432/multimodal_ai",
        description="Async PostgreSQL connection string (e.g. postgresql+asyncpg://...)"
    )
    # When PostgreSQL is unreachable locally during development, fall back to SQLite async
    USE_SQLITE_FALLBACK: bool = True
    SQLITE_DATABASE_URL: str = f"sqlite+aiosqlite:///{BASE_DIR / 'data' / 'multimodal_ai.db'}"

    # Database Connection Pool Settings
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20
    DB_POOL_PRE_PING: bool = True

    # Redis & Celery Configuration
    REDIS_URL: str = Field(
        default="redis://localhost:6379/0",
        description="Redis connection URL used as message broker and result backend"
    )
    CELERY_BROKER_URL: Optional[str] = None
    CELERY_RESULT_BACKEND: Optional[str] = None

    # OpenAI / Groq / AI Services Configuration
    OPENAI_API_KEY: str = Field(
        default="",
        description="OpenAI API key. If empty or 'mock', mock multimodal engine is used."
    )
    OPENAI_MODEL: str = "gpt-4o"
    OPENAI_VISION_MODEL: str = "gpt-4o"
    OPENAI_WHISPER_MODEL: str = "whisper-1"
    
    # Groq / Grok Integration (Ultra-fast inference & Whisper)
    GROK_API: Optional[str] = Field(
        default=None,
        description="Groq / Grok API key (e.g. gsk_...)"
    )
    GROQ_API_KEY: Optional[str] = Field(
        default=None,
        description="Alias for GROK_API"
    )
    GROQ_BASE_URL: str = "https://api.groq.com/openai/v1"
    GROQ_MODEL: str = "openai/gpt-oss-120b"
    GROQ_WHISPER_MODEL: str = "whisper-large-v3-turbo"
    MOCK_AI_SERVICES: bool = False

    # File Upload Directory
    UPLOAD_DIR: Path = BASE_DIR / "uploads"
    MAX_FILE_SIZE_MB: int = 25
    ALLOWED_AUDIO_EXTENSIONS: List[str] = [".wav", ".mp3", ".m4a", ".ogg", ".webm"]
    ALLOWED_IMAGE_EXTENSIONS: List[str] = [".jpg", ".jpeg", ".png", ".webp"]

    # Security & CORS
    CORS_ORIGINS: List[str] = ["*"]

    def get_effective_database_url(self) -> str:
        """Return configured PostgreSQL URL or SQLite fallback if set."""
        if not self.DATABASE_URL or "sqlite" in self.DATABASE_URL:
            return self.SQLITE_DATABASE_URL
        return self.DATABASE_URL

    def get_celery_broker(self) -> str:
        return self.CELERY_BROKER_URL or self.REDIS_URL

    def get_celery_backend(self) -> str:
        return self.CELERY_RESULT_BACKEND or self.REDIS_URL

    def get_effective_llm_api_key(self) -> Optional[str]:
        """Returns the active LLM key, prioritizing GROK_API/GROQ_API_KEY if present."""
        key = self.GROK_API or self.GROQ_API_KEY or self.OPENAI_API_KEY
        if key and key.strip() not in ("", "mock", "your_openai_api_key_here"):
            return key.strip()
        return None

    def get_llm_base_url(self) -> Optional[str]:
        """Returns base URL for provider (Groq or None for OpenAI)."""
        key = self.get_effective_llm_api_key()
        if key and key.startswith("gsk_"):
            return self.GROQ_BASE_URL
        return None

    def get_llm_model(self) -> str:
        key = self.get_effective_llm_api_key()
        if key and key.startswith("gsk_"):
            return self.GROQ_MODEL
        return self.OPENAI_MODEL

    def get_whisper_model(self) -> str:
        key = self.get_effective_llm_api_key()
        if key and key.startswith("gsk_"):
            return self.GROQ_WHISPER_MODEL
        return self.OPENAI_WHISPER_MODEL

    def is_mock_ai(self) -> bool:
        if self.MOCK_AI_SERVICES:
            return True
        return self.get_effective_llm_api_key() is None



settings = Settings()

# Ensure directories exist
settings.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
(BASE_DIR / "data").mkdir(parents=True, exist_ok=True)
