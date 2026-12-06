"""multiple timetables per semester

한 사람이 한 학기에 시간표를 여러 개 만들 수 있게 semester_timetables 를 다시 만든다.
기본 키를 (user_id, semester) 에서 id 로 바꾸고 name, created_at 을 더한다.
있던 행은 그대로 옮긴다. 사람·학기마다 한 줄이었으므로 이름은 "1안".

Postgres 에서는 제약 이름이 겹치면 안 되므로, 옛 행을 읽어 둔 뒤 표를 지우고 새로 만든다.

Revision ID: 5e1c9a7b3d20
Revises: 070dacb59b9e
"""
import json
from datetime import datetime

from alembic import op
import sqlalchemy as sa


revision = '5e1c9a7b3d20'
down_revision = '070dacb59b9e'
branch_labels = None
depends_on = None


def _json(v):
    return json.loads(v) if isinstance(v, str) else v


def _time(v):
    # SQLite 는 날짜를 글자로 돌려준다
    return datetime.fromisoformat(v) if isinstance(v, str) else v


def _name(candidate):
    return "1안"


def upgrade() -> None:
    bind = op.get_bind()
    old = bind.execute(
        sa.text(
            "SELECT user_id, semester, sections, candidate, confirmed, updated_at "
            "FROM semester_timetables"
        )
    ).mappings().all()
    op.drop_table('semester_timetables')
    table = op.create_table('semester_timetables',
    sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('user_id', sa.String(length=36), nullable=False),
    sa.Column('semester', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(length=40), nullable=False),
    sa.Column('sections', sa.JSON(), nullable=False),
    sa.Column('candidate', sa.Integer(), nullable=True),
    sa.Column('confirmed', sa.Boolean(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_semester_timetables_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_semester_timetables'))
    )
    op.create_index('ix_semester_timetables_user_semester', 'semester_timetables', ['user_id', 'semester'])
    if old:
        op.bulk_insert(table, [
            {
                'user_id': r['user_id'],
                'semester': r['semester'],
                'name': _name(r['candidate']),
                'sections': _json(r['sections']),
                'candidate': r['candidate'],
                'confirmed': bool(r['confirmed']),
                'created_at': _time(r['updated_at']),
                'updated_at': _time(r['updated_at']),
            }
            for r in old
        ])


def downgrade() -> None:
    """학기마다 한 개만 남긴다: 마일리지 배분으로 넘긴 것, 그다음 최근에 고친 것."""
    bind = op.get_bind()
    rows = bind.execute(
        sa.text(
            "SELECT user_id, semester, sections, candidate, confirmed, updated_at "
            "FROM semester_timetables ORDER BY confirmed DESC, updated_at DESC, id DESC"
        )
    ).mappings().all()
    kept = {}
    for r in rows:
        kept.setdefault((r['user_id'], r['semester']), r)
    op.drop_index('ix_semester_timetables_user_semester', table_name='semester_timetables')
    op.drop_table('semester_timetables')
    table = op.create_table('semester_timetables',
    sa.Column('user_id', sa.String(length=36), nullable=False),
    sa.Column('semester', sa.Integer(), autoincrement=False, nullable=False),
    sa.Column('sections', sa.JSON(), nullable=False),
    sa.Column('candidate', sa.Integer(), nullable=True),
    sa.Column('confirmed', sa.Boolean(), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_semester_timetables_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('user_id', 'semester', name=op.f('pk_semester_timetables'))
    )
    if kept:
        op.bulk_insert(table, [
            {
                'user_id': r['user_id'],
                'semester': r['semester'],
                'sections': _json(r['sections']),
                'candidate': r['candidate'],
                'confirmed': bool(r['confirmed']),
                'updated_at': _time(r['updated_at']),
            }
            for r in kept.values()
        ])
