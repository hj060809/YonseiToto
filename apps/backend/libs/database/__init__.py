"""DB: 모델의 Base, 연결 (앱은 비동기, 마이그레이션·적재는 동기), 요청마다 쓰는 세션."""

from collections.abc import AsyncIterator
from uuid import uuid4

from sqlalchemy import Engine, MetaData, create_engine, event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.pool import NullPool

from libs.config import get_settings

# 제약 이름을 고정해 두면 SQLite 와 Postgres 에서 Alembic 마이그레이션이 같은 이름을 쓴다.
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


def _enable_sqlite_foreign_keys(engine: Engine) -> None:
    """SQLite 는 연결마다 켜야 외래 키를 검사한다. Postgres 는 늘 검사한다."""

    @event.listens_for(engine, "connect")
    def _on_connect(dbapi_connection, _record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


def _make_async_engine(url: str):
    if url.startswith("sqlite"):
        engine = create_async_engine(url)
        _enable_sqlite_foreign_keys(engine.sync_engine)
        return engine
    # Supabase 트랜잭션 풀러(pgbouncer)는 prepared statement 캐시를 쓰지 않는다.
    return create_async_engine(
        url,
        poolclass=NullPool,
        connect_args={
            "statement_cache_size": 0,
            "prepared_statement_name_func": lambda: f"__asyncpg_{uuid4()}__",
        },
    )


def make_sync_engine(url: str | None = None) -> Engine:
    """마이그레이션과 데이터 적재용 동기 엔진. 기본은 DIRECT_URL."""
    url = url or get_settings().direct_url
    if url.startswith("sqlite"):
        # 파일이 들어갈 폴더가 없으면 SQLite 가 파일을 만들지 못한다
        path = url.split("///", 1)[-1]
        if path and path != ":memory:":
            from pathlib import Path

            Path(path).parent.mkdir(parents=True, exist_ok=True)
        engine = create_engine(url)
        _enable_sqlite_foreign_keys(engine)
        return engine
    return create_engine(url)


engine = _make_async_engine(get_settings().database_url)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)


async def get_session() -> AsyncIterator[AsyncSession]:
    async with SessionLocal() as session:
        yield session
