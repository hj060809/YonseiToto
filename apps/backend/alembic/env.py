from alembic import context
from sqlalchemy import create_engine

import libs.db.models  # noqa: F401
from libs.config import get_settings
from libs.db import Base

target_metadata = Base.metadata


def run_migrations_online() -> None:
    engine = create_engine(get_settings().direct_url)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


run_migrations_online()
