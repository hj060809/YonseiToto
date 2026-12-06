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
            elif connection.dialect.name == "postgresql":
                # Supabase 는 public 표를 anon 키로 REST API 에 연다.
                # 이 앱은 그 API 를 쓰지 않으므로 모든 표에 RLS 를 켜 둔다 (정책이 없으면 막힌다).
                # 앱은 표 주인(postgres)이라 영향이 없다.
                # 마이그레이션이 새로 만든 표도 여기서 켜진다
                connection.exec_driver_sql(RLS_ON)


RLS_ON = """
DO $$
DECLARE t record;
BEGIN
  FOR t IN SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
           WHERE n.nspname = 'public' AND c.relkind = 'r' AND NOT c.relrowsecurity LOOP
    EXECUTE 'ALTER TABLE public.' || quote_ident(t.relname) || ' ENABLE ROW LEVEL SECURITY';
  END LOOP;
END $$;
"""


run_migrations_online()
