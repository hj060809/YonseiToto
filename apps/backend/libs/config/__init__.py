from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    frontend_url: str = "http://localhost:3000"
    database_url: str = ""
    direct_url: str = ""
    client_port: int = 4000
    admin_port: int = 4001


@lru_cache
def get_settings() -> Settings:
    return Settings()
