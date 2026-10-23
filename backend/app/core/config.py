from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Clinical Insights API"
    api_prefix: str = "/api/v1"
    database_url: str = "sqlite:///./clinical_insights.db"
    jwt_secret: str = "development-only-change-this-secret"
    access_token_expire_minutes: int = 480
    cors_origins: str = "http://localhost:3000"
    storage_root: Path = Path("./storage")
    max_upload_mb: int = 15
    model_weights: str = "densenet121-res224-all"
    model_cache: Path = Path("./model-cache")
    model_auto_download: bool = True
    cookie_secure: bool = False
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def cors_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()

