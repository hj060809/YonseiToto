from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
# 로컬 개발용 SQLite 파일. DATABASE_URL, DIRECT_URL 을 Supabase 로 바꾸면 이 파일은 쓰지 않는다.
LOCAL_DB = BACKEND_DIR / "data" / "yonpick.db"


class Settings(BaseSettings):
    # 어느 폴더에서 실행해도(engine 포함) apps/backend/.env 를 읽는다
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    # development 이면 localhost 의 모든 포트를 CORS 로 받고, 세션 쿠키에 Secure 를 붙이지 않는다
    environment: str = "development"
    frontend_url: str = "http://localhost:3000"
    session_days: int = 30
    # 앱이 쓰는 비동기 연결 (sqlite+aiosqlite 또는 postgresql+asyncpg)
    database_url: str = f"sqlite+aiosqlite:///{LOCAL_DB.as_posix()}"
    # 마이그레이션과 데이터 적재가 쓰는 동기 연결 (sqlite 또는 postgresql+psycopg)
    direct_url: str = f"sqlite:///{LOCAL_DB.as_posix()}"
    client_port: int = 4000
    admin_port: int = 4001

    @property
    def is_development(self) -> bool:
        return self.environment == "development"


@lru_cache
def get_settings() -> Settings:
    return Settings()
