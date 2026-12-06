from alembic import context

import libs.db.models  # noqa: F401
from libs.db import Base
from libs.db.session import make_sync_engine

target_metadata = Base.metadata


def run_migrations_online() -> None:
    engine = make_sync_engine()
    with engine.connect() as connection:
        sqlite = connection.dialect.name == "sqlite"
        if sqlite:
            # batch 는 표를 지우고 다시 만든다. 그사이 다른 표가 가리키는 행이 잠깐 사라지므로
            # 외래 키 검사를 끄고 (트랜잭션 밖에서만 바뀐다), 다 옮긴 뒤 한 번에 검사한다
            connection.exec_driver_sql("PRAGMA foreign_keys=OFF")
            connection.commit()
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            # SQLite 는 ALTER TABLE 이 약해서 표를 새로 만들어 옮기는 방식(batch)으로 바꾼다
            render_as_batch=sqlite,
            compare_type=True,
        )
        with context.begin_transaction():
            context.run_migrations()
            if sqlite:
                broken = connection.exec_driver_sql("PRAGMA foreign_key_check").fetchall()
                if broken:
                    raise RuntimeError(f"외래 키가 깨진 행이 있다: {broken[:5]}")


run_migrations_online()
