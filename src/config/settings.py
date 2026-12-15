from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field
from typing import Optional
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Optional at import time; validated at login time
    linkedin_email: Optional[str] = Field(None, description="LinkedIn login email")
    linkedin_password: Optional[str] = Field(None, description="LinkedIn login password")

    # Gemini API — required for Phase 2+ (profile analysis, message generation)
    # Free tier available at https://aistudio.google.com
    gemini_api_key: Optional[str] = Field(None, description="Google Gemini API key")
    gemini_model: str = Field("gemini-2.5-flash-lite", description="Gemini model for profile analysis")

    browser_headless: bool = Field(False, description="Run browser headlessly")
    browser_slow_mo_ms: int = Field(50, description="Slow-mo delay in ms between actions")

    log_level: str = Field("INFO", description="Logging level")
    log_file: str = Field("logs/agent.log", description="Log file path relative to project root")

    profiles_dir: str = Field("data/profiles", description="Directory for saved profile JSON files")

    @property
    def log_file_path(self) -> Path:
        return ROOT_DIR / self.log_file

    @property
    def profiles_dir_path(self) -> Path:
        return ROOT_DIR / self.profiles_dir


settings = Settings()  # type: ignore[call-arg]
