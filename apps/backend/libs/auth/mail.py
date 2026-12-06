"""메일 보내기 (SMTP). 설정은 .env 의 SMTP_* 값이다 (libs/config)."""

import asyncio
import logging
import smtplib
import ssl
from email.message import EmailMessage

from libs.config import get_settings
from libs.exceptions import BusinessException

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
