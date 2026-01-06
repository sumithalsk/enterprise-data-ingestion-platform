from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="EDIP_", extra="ignore")

    database_url: str = "sqlite+aiosqlite:///./edip.db"


settings = Settings()
