from alembic import context

import libs.db.models  # noqa: F401
from libs.db import Base
from libs.db.session import make_sync_engine

target_metadata = Base.metadata


def run_migrations_online() -> None:
    engine = make_sync_engine()
    with engine.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            # SQLite 는 ALTER TABLE 이 약해서 표를 새로 만들어 옮기는 방식(batch)으로 바꾼다
            render_as_batch=connection.dialect.name == "sqlite",
            compare_type=True,
        )
        with context.begin_transaction():
            context.run_migrations()


run_migrations_online()
