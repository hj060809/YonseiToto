"""메일 보내기 (SMTP). 설정은 .env 의 SMTP_* 값이다 (libs/config).

send      메일을 보낸다
bounced   보낸 메일이 '없는 주소' 로 되돌아왔는지 본다 (보낸 계정 받은편지함의 반송 메일)
"""

import asyncio
import imaplib
import logging
import smtplib
import ssl
import time
from datetime import UTC, datetime, timedelta
from email.message import EmailMessage

from libs.config import get_settings
from libs.graphql import BusinessException

log = logging.getLogger(__name__)


def _send(message: EmailMessage) -> None:
    settings = get_settings()
    context = ssl.create_default_context()
    if settings.smtp_ssl:
        server = smtplib.SMTP_SSL(
            settings.smtp_host, settings.smtp_port, context=context, timeout=20
        )
    else:
        server = smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20)
    with server:
        if not settings.smtp_ssl:
            server.starttls(context=context)
        if settings.smtp_user:
            server.login(settings.smtp_user, settings.smtp_password)
        server.send_message(message)


async def send(
    to: str,
    subject: str,
    body: str,
    html: str | None = None,
    images: dict[str, bytes] | None = None,
) -> None:
    """body 는 글자 본문. html 을 주면 HTML 본문을 함께 넣는다 (메일 앱이 고른다).
    images 는 HTML 이 cid:<이름> 으로 가리키는 PNG 이미지 (이름 → 내용)."""
    settings = get_settings()
    if not settings.smtp_host:
        if settings.is_development:
            # 로컬 개발: 메일 대신 서버 로그에 남긴다
            log.warning("메일 (SMTP 없음, 보내지 않음) to=%s subject=%s\n%s", to, subject, body)
            return
        raise BusinessException("지금은 인증 메일을 보낼 수 없어요.", "MAIL_UNAVAILABLE")
    message = EmailMessage()
    message["From"] = settings.smtp_from or settings.smtp_user
    message["To"] = to
    message["Subject"] = subject
    message.set_content(body)
    if html:
        message.add_alternative(html, subtype="html")
        html_part = message.get_payload()[-1]
        for cid, data in (images or {}).items():
            html_part.add_related(data, maintype="image", subtype="png", cid=f"<{cid}>")
    try:
        await asyncio.to_thread(_send, message)
    except (OSError, smtplib.SMTPException) as e:
        log.exception("메일 보내기 실패 to=%s", to)
        raise BusinessException(
            "인증 메일을 보내지 못했어요. 잠시 뒤 다시 시도해 주세요.", "MAIL_FAILED"
        ) from e


# SMTP 서버마다 반송 메일을 읽을 IMAP 서버. 없는 곳은 반송을 확인하지 않는다
IMAP_HOSTS = {"smtp.gmail.com": "imap.gmail.com"}
POLL_SECONDS = 1.5


def _find_bounce(to: str, since: datetime, until: datetime) -> bool:
    """until 까지 받은편지함을 다시 보며, since 뒤에 온 to 앞 반송 메일이 있는지 찾는다.
    메일 본문은 읽지 않고 검색 결과와 받은 시각만 본다."""
    settings = get_settings()
    with imaplib.IMAP4_SSL(IMAP_HOSTS[settings.smtp_host], 993, timeout=15) as imap:
        imap.login(settings.smtp_user, settings.smtp_password)
        # SINCE 는 날짜 단위라 하루 넉넉히 잡고, 받은 시각으로 다시 거른다
        day = (since - timedelta(days=1)).strftime("%d-%b-%Y")
        while True:
            imap.select("INBOX", readonly=True)
            _, found = imap.search(None, "SINCE", day, "FROM", '"mailer-daemon"', "TEXT", f'"{to}"')
            for num in found[0].split():
                _, meta = imap.fetch(num, "(INTERNALDATE)")
                received = imaplib.Internaldate2tuple(meta[0])
                if received and time.mktime(received) >= since.timestamp():
                    return True
            if datetime.now(UTC) >= until:
                return False
            time.sleep(POLL_SECONDS)


async def bounced(to: str, since: datetime, until: datetime) -> bool:
    """since 에 to 로 보낸 메일이 '없는 주소' 로 되돌아왔는가. until 까지 기다리며 본다.
    확인할 수 없으면 (IMAP 없음, 접속 실패) 되돌아오지 않은 것으로 본다."""
    settings = get_settings()
    if settings.smtp_host not in IMAP_HOSTS:
        return False
    try:
        return await asyncio.to_thread(_find_bounce, to, since, until)
    except OSError, imaplib.IMAP4.error:
        log.exception("반송 메일 확인 실패 to=%s", to)
        return False
