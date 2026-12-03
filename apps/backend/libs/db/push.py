"""로컬 SQLite DB(apps/backend/data/yonpick.db)의 모든 표 내용을
DIRECT_URL 의 DB(Supabase)로 옮긴다.

실행 (apps/backend 에서)
    1. .env 에 DATABASE_URL, DIRECT_URL 을 Supabase 주소로 적는다
    2. alembic upgrade head          # Supabase 에 표를 만든다
    3. python -m libs.db.push        # 내용을 옮긴다

받는 쪽 표의 내용은 모두 지우고 다시 넣는다. 번호(id)는 그대로 옮긴다.
"""

from sqlalchemy import Integer, delete, insert, select, text
from sqlalchemy.orm import Session

import libs.db.models  # noqa: F401
from libs.config import LOCAL_DB, get_settings
from libs.db.base import Base
from libs.db.session import make_sync_engine

CHUNK = 5000


def _reset_sequences(session: Session) -> None:
    """Postgres: 번호를 직접 넣은 자동 증가 열의 다음 번호를 최댓값 뒤로 맞춘다."""
    for table in Base.metadata.sorted_tables:
        pk = list(table.primary_key.columns)
        if len(pk) == 1 and isinstance(pk[0].type, Integer) and pk[0].autoincrement is not False:
            col = pk[0].name
            session.execute(
                text(
                    f"SELECT setval(pg_get_serial_sequence('{table.name}', '{col}'),"
                    f" COALESCE((SELECT MAX({col}) FROM {table.name}), 0) + 1, false)"
                )
            )


def push(source_url: str, target_url: str) -> dict[str, int]:
    source = make_sync_engine(source_url)
    target = make_sync_engine(target_url)
    tables = Base.metadata.sorted_tables  # 가리키는 표가 먼저
    counts: dict[str, int] = {}
    with source.connect() as src, Session(target) as dst, dst.begin():
        for table in reversed(tables):
            dst.execute(delete(table))
        for table in tables:
            rows = src.execute(select(table)).mappings()
            n, batch = 0, []
            for row in rows:
                batch.append(dict(row))
                if len(batch) >= CHUNK:
                    dst.execute(insert(table), batch)
                    n, batch = n + len(batch), []
            if batch:
                dst.execute(insert(table), batch)
                n += len(batch)
            counts[table.name] = n
        if target.dialect.name == "postgresql":
            _reset_sequences(dst)
    return counts


def main() -> None:
    source_url = f"sqlite:///{LOCAL_DB.as_posix()}"
    target_url = get_settings().direct_url
    if target_url.startswith("sqlite"):
        raise SystemExit(
            "DIRECT_URL 이 로컬 SQLite 다. .env 에 Supabase 주소를 적은 뒤 다시 실행한다."
        )
    for name, n in push(source_url, target_url).items():
        print(f"{name}: {n}")


if __name__ == "__main__":
    main()
