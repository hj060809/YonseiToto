"""로그인 세션: 무작위 토큰을 HttpOnly 쿠키로 주고, DB 에는 토큰의 SHA-256 해시만 둔다."""

import hashlib
import secrets
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from starlette.requests import Request
from starlette.responses import Response

from libs.config import get_settings
from libs.database.models.account import AuthSession, Profile, User

COOKIE_NAME = "yonpick_session"


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _aware(value: datetime) -> datetime:
    # SQLite 는 시간대 없이 돌려준다. 저장할 때 UTC 로 넣었으므로 UTC 로 본다
    return value if value.tzinfo else value.replace(tzinfo=UTC)


async def start_session(db: AsyncSession, user_id: str, response: Response) -> None:
    settings = get_settings()
    now = datetime.now(UTC)
    # 만료된 세션은 로그인할 때마다 같이 지운다
    await db.execute(delete(AuthSession).where(AuthSession.expires_at < now))
    token = secrets.token_urlsafe(32)
    db.add(
        AuthSession(
            token_hash=_hash(token),
            user_id=user_id,
            expires_at=now + timedelta(days=settings.session_days),
        )
    )
    response.set_cookie(
        COOKIE_NAME,
        token,
        max_age=settings.session_days * 24 * 3600,
        httponly=True,
        secure=not settings.is_development,
        samesite="lax",
        path="/",
    )


async def end_session(db: AsyncSession, request: Request, response: Response) -> None:
    token = request.cookies.get(COOKIE_NAME)
    if token:
        await db.execute(delete(AuthSession).where(AuthSession.token_hash == _hash(token)))
    response.delete_cookie(COOKIE_NAME, path="/")


async def current_user(db: AsyncSession, request: Request) -> User | None:
    """쿠키의 세션이 살아 있으면 그 학생 (내 정보와 전공 목록까지 불러 둔다)."""
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        return None
    session = await db.get(AuthSession, _hash(token))
    if session is None or _aware(session.expires_at) < datetime.now(UTC):
        return None
    return (
        await db.execute(
            select(User)
            .where(User.id == session.user_id)
            .options(selectinload(User.profile).selectinload(Profile.majors))
        )
    ).scalar_one_or_none()
