"""메일 인증 코드: 연세 메일로 6자리 코드를 보내고, 가입·로그인할 때 맞는지 본다.

    request_code   코드를 만들어 보낸다. 같은 이메일은 RESEND_SECONDS 안에 다시 보내지 않는다
    verify_code    맞으면 코드를 지운다. 틀리면 횟수를 센다
                   (MAX_ATTEMPTS 번 틀리면 다시 받아야 한다)
    bounced        방금 보낸 코드 메일이 '없는 주소' 로 되돌아왔는지 본다
                   (보낸 뒤 BOUNCE_WAIT 까지 기다린다. 오타 난 이메일을 알려 주려고)

DB 에는 (이메일, 코드) 의 SHA-256 해시만 둔다. 코드는 TTL 동안만 쓸 수 있다.
가입용 코드와 로그인용 코드는 따로다 (purpose).
"""

import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from libs import mail
from libs.database.models.account import EmailCode
from libs.graphql import BusinessException
from libs.mail import templates

TTL = timedelta(minutes=10)
RESEND_SECONDS = 60
MAX_ATTEMPTS = 5
PURPOSES = {"sign_up": "가입", "log_in": "로그인"}
# Gmail 에서 없는 연세 주소로 보내면 보낸 뒤 약 4초 안에 반송 메일이 온다 (2026-12-19 서버에서 잼)
BOUNCE_WAIT = timedelta(seconds=20)


def _hash(email: str, code: str) -> str:
    return hashlib.sha256(f"{email}:{code}".encode()).hexdigest()


def _aware(value: datetime) -> datetime:
    # SQLite 는 시간대 없이 돌려준다. 저장할 때 UTC 로 넣었으므로 UTC 로 본다
    return value if value.tzinfo else value.replace(tzinfo=UTC)


async def request_code(db: AsyncSession, email: str, purpose: str) -> None:
    """email 은 normalize_email 을 거친 값. 가입·로그인 가능 여부는 부르는 쪽이 먼저 본다."""
    if purpose not in PURPOSES:
        raise BusinessException("인증 목적이 올바르지 않아요.", "INVALID_PURPOSE")
    now = datetime.now(UTC)
    row = await db.get(EmailCode, email)
    if row is not None:
        wait = RESEND_SECONDS - int((now - _aware(row.sent_at)).total_seconds())
        if wait > 0:
            raise BusinessException(
                f"인증 코드는 {wait}초 뒤에 다시 받을 수 있어요.", "CODE_TOO_SOON"
            )
    code = f"{secrets.randbelow(10**6):06d}"
    if row is None:
        row = EmailCode(email=email)
        db.add(row)
    row.code_hash = _hash(email, code)
    row.purpose = purpose
    row.attempts = 0
    row.sent_at = now
    row.expires_at = now + TTL
    minutes = int(TTL.total_seconds() // 60)
    action = PURPOSES[purpose]
    await mail.send(
        email,
        f"[연픽] {action} 인증 코드 {code}",
        templates.code_text(action, code, minutes),
        templates.code_html(action, code, minutes),
        {templates.LOGO_CID: templates.LOGO},
    )
    await db.flush()


async def bounced(db: AsyncSession, email: str) -> bool:
    """email 로 방금 보낸 코드 메일이 되돌아왔는가. 보낸 코드가 없거나 오래됐으면 False."""
    row = await db.get(EmailCode, email)
    if row is None:
        return False
    sent_at = _aware(row.sent_at)
    until = sent_at + BOUNCE_WAIT
    if datetime.now(UTC) >= until + BOUNCE_WAIT:
        return False
    # 최대 BOUNCE_WAIT 동안 기다리므로 그동안 DB 연결을 잡고 있지 않게 읽기 트랜잭션을 먼저 끝낸다
    await db.rollback()
    # 메일 서버의 받은 시각이 이 서버 시계와 조금 어긋나도 놓치지 않게 30초 앞에서부터 본다
    return await mail.bounced(email, sent_at - timedelta(seconds=30), until)


async def verify_code(db: AsyncSession, email: str, purpose: str, code: str) -> None:
    """맞으면 코드를 지운다 (부르는 쪽이 commit). 틀리면 BusinessException."""
    row = await db.get(EmailCode, email)
    if row is None or row.purpose != purpose:
        raise BusinessException("인증 코드를 먼저 받아 주세요.", "CODE_REQUIRED")
    if _aware(row.expires_at) < datetime.now(UTC) or row.attempts >= MAX_ATTEMPTS:
        raise BusinessException("인증 코드가 만료됐어요. 코드를 다시 받아 주세요.", "CODE_EXPIRED")
    if not hmac.compare_digest(row.code_hash, _hash(email, code.strip())):
        row.attempts += 1
        # 틀린 횟수는 오류를 내기 전에 저장한다
        await db.commit()
        left = MAX_ATTEMPTS - row.attempts
        if left <= 0:
            raise BusinessException(
                "인증 코드를 여러 번 틀렸어요. 코드를 다시 받아 주세요.", "CODE_EXPIRED"
            )
        raise BusinessException(
            f"인증 코드가 맞지 않아요. {left}번 더 입력할 수 있어요.", "CODE_MISMATCH"
        )
    await db.delete(row)
