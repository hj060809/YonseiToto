from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


def local_db() -> Path:
    """로컬 SQLite 파일 (수집 데이터와 함께 crawl/data 에 둔다). 저장소 안에서 돌 때만 쓴다.

    DATABASE_URL, DIRECT_URL 을 Supabase 로 바꾸면 앱은 이 파일을 쓰지 않는다
    (db.push 의 원본으로만 쓴다).
    import 할 때 계산하지 않는다: Docker 이미지 안(/app)에는 저장소 위 폴더가 없어서
    계산하면 실패한다.
    """
    return BACKEND_DIR.parents[1] / "crawl" / "data" / "yonpick.db"


class Settings(BaseSettings):
    # 어느 폴더에서 실행해도(engine 포함) apps/backend/.env 를 읽는다
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    # development 이면 localhost 의 모든 포트를 CORS 로 받고, 세션 쿠키에 Secure 를 붙이지 않는다
    environment: str = "development"
    frontend_url: str = "http://localhost:3000"
    session_days: int = 30
    # 앱이 쓰는 비동기 연결 (sqlite+aiosqlite 또는 postgresql+asyncpg)
    # .env 에 값이 없을 때만 로컬 SQLite 경로를 계산한다
    database_url: str = Field(
        default_factory=lambda: f"sqlite+aiosqlite:///{local_db().as_posix()}"
    )
    # 마이그레이션과 데이터 적재가 쓰는 동기 연결 (sqlite 또는 postgresql+psycopg)
    direct_url: str = Field(default_factory=lambda: f"sqlite:///{local_db().as_posix()}")
    client_port: int = 4000
    admin_port: int = 4001
    # 메일 인증 코드를 보내는 SMTP 서버. smtp_host 가 비면
    # development 에서는 코드를 서버 로그에 찍고, 그 밖에서는 보낼 수 없다는 오류를 낸다
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    # 보내는 사람 (예: 연픽 <no-reply@example.com>)
    smtp_from: str = ""
    # 465 포트처럼 처음부터 암호화하는 서버면 true. 587 은 STARTTLS 를 쓴다
    smtp_ssl: bool = False

    @property
    def is_development(self) -> bool:
        return self.environment == "development"


@lru_cache
def get_settings() -> Settings:
    return Settings()
