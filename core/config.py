from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    client_bot_token: str = Field(alias="CLIENT_BOT_TOKEN")
    worker_bot_token: str = Field(alias="WORKER_BOT_TOKEN")
    database_url: str = Field(alias="DATABASE_URL")
    admin_telegram_ids: str = Field(default="", alias="ADMIN_TELEGRAM_IDS")

    city_default: str = Field(default="Irkutsk", alias="CITY_DEFAULT")
    service_fee_small: int = Field(default=100, alias="SERVICE_FEE_SMALL")
    service_fee_large: int = Field(default=80, alias="SERVICE_FEE_LARGE")
    min_rate_small: int = Field(default=500, alias="MIN_RATE_SMALL")
    min_rate_large: int = Field(default=400, alias="MIN_RATE_LARGE")
    confirm_enroute_timeout_seconds: int = Field(default=240, alias="CONFIRM_ENROUTE_TIMEOUT_SECONDS")
    collecting_window_seconds: int = Field(default=180, alias="COLLECTING_WINDOW_SECONDS")

    @property
    def admin_ids(self) -> set[int]:
        if not self.admin_telegram_ids.strip():
            return set()
        return {int(item.strip()) for item in self.admin_telegram_ids.split(",") if item.strip()}


@lru_cache

def get_settings() -> Settings:
    return Settings()
