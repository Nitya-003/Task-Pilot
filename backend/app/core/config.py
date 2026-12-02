from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "TaskPilot"
    env: Literal["development", "test", "production"] = "development"
    api_prefix: str = "/api"

    host: str = "127.0.0.1"
    port: int = 8000
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    database_url: str = "sqlite:///./taskpilot.db"
    workspace_root: Path = Path("./sandbox_workspace")
    dry_run_default: bool = True
    max_file_read_bytes: int = 1_048_576
    max_file_write_bytes: int = 5_242_880

    ai_provider: Literal["rule_based", "openai", "gemini", "ollama"] = "rule_based"
    llm_model: str = ""
    llm_api_key: str = ""

    model_config = SettingsConfigDict(
        env_prefix="TASKPILOT_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
