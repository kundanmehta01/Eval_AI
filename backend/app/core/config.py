from functools import lru_cache
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # ─── App ──────────────────────────────────────────────────────
    app_name: str = "AI Evaluation System"
    app_version: str = "1.0.0"
    debug: bool = False

    # ─── Security ─────────────────────────────────────────────────
    secret_key: str
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 1440  # 24 hours

    # ─── Database ─────────────────────────────────────────────────
    database_url: str = "sqlite+aiosqlite:///./ai_evaluation.db"

    # ─── Storage ──────────────────────────────────────────────────
    upload_dir: str = "./uploads"

    # ─── AI Models ────────────────────────────────────────────────
    embedding_model: str = "all-MiniLM-L6-v2"
    spacy_model: str = "en_core_web_sm"

    # ─── Google Gemini Vision (Handwriting OCR) ───────────────────
    google_api_key: str = ""

    # ─── Gmail OTP ────────────────────────────────────────────────
    gmail_user: str = ""
    gmail_app_password: str = ""

    # ─── CORS ─────────────────────────────────────────────────────
    allowed_origins: str = "http://localhost:3000"

    @property
    def allowed_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.allowed_origins.split(",")]


@lru_cache()
def get_settings() -> Settings:
    """Return cached Settings instance. Use as FastAPI dependency."""
    return Settings()
