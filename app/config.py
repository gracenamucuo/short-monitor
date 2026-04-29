from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = Field(default="YouTube Shorts Catcher", validation_alias="APP_NAME")
    debug: bool = Field(default=False, validation_alias="APP_DEBUG")
    database_path: Path = Field(default=Path("data/app.db"), validation_alias="APP_DATABASE_PATH")
    youtube_api_key: str = Field(default="", validation_alias="YOUTUBE_API_KEY")
    youtube_keyword_max_results: int = Field(default=5, validation_alias="YOUTUBE_KEYWORD_MAX_RESULTS")
    youtube_account_max_results: int = Field(default=10, validation_alias="YOUTUBE_ACCOUNT_MAX_RESULTS")
    auto_fetch_enabled: bool = Field(default=False, validation_alias="AUTO_FETCH_ENABLED")
    auto_fetch_keyword_interval_minutes: int = Field(
        default=180,
        validation_alias="AUTO_FETCH_KEYWORD_INTERVAL_MINUTES",
    )
    auto_fetch_account_interval_minutes: int = Field(
        default=240,
        validation_alias="AUTO_FETCH_ACCOUNT_INTERVAL_MINUTES",
    )

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
