"""메일 본문. 메일 앱은 CSS 를 잘 못 읽어서 표(table)와 인라인 스타일로 그린다.

색은 프론트와 같다 (apps/frontend/app/globals.css): navy, ink, muted, line, sky.
로고는 메일에 첨부 이미지로 넣고 cid 로 가리킨다 (외부 주소를 쓰면 메일 앱이 막는 경우가 많다).
로고 파일은 apps/frontend/public/logo_mark.png 를 복사한 것이다
(backend 이미지에는 프론트 파일이 없다).
"""

from html import escape
from pathlib import Path

LOGO_CID = "yonpick-logo"
LOGO = (Path(__file__).parent / "assets" / "logo_mark.png").read_bytes()

NAVY = "#003876"
INK = "#1c2433"
MUTED = "#5b6475"
LINE = "#e5e9f0"
SKY = "#dce8f7"
# 학교 메일로 가므로 학교가 보낸 메일로 오해하지 않게 적는다
DISCLAIMER = "연픽은 학생이 만든 서비스로, 연세대학교 공식 서비스가 아니에요."
FONT = (
    "'Pretendard Variable',Pretendard,-apple-system,BlinkMacSystemFont,"
    "'Apple SD Gothic Neo','Malgun Gothic','Segoe UI',sans-serif"
)


def code_text(action: str, code: str, minutes: int) -> str:
    """HTML 을 못 여는 메일 앱용 글자 본문."""
    return (
        f"연픽 {action} 인증 코드\n\n"
        f"    {code}\n\n"
        f"{minutes}분 안에 연픽 화면에 입력해 주세요.\n"
        "요청하지 않았다면 이 메일은 무시해도 돼요. 코드는 다른 사람에게 알려 주지 마세요.\n\n"
        f"연픽 · 연세대 수강신청·마일리지 도우미\n{DISCLAIMER}"
    )


def code_html(action: str, code: str, minutes: int) -> str:
    action, code = escape(action), escape(code)
    digits = "".join(
        f'<td style="padding:0 3px;"><div style="width:40px;height:52px;line-height:52px;'
        f"border-radius:10px;background:{SKY};color:{NAVY};font-size:26px;font-weight:700;"
        f'text-align:center;font-family:{FONT};">{d}</div></td>'
        for d in code
    )
    return f"""<!DOCTYPE html>
<html lang="ko">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>연픽 {action} 인증 코드</title></head>
<body style="margin:0;padding:0;background:#f5f7fa;">
<div style="display:none;max-height:0;overflow:hidden;">
인증 코드 {code} · {minutes}분 안에 입력해 주세요</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#f5f7fa;">
<tr><td align="center" style="padding:40px 16px;">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0"
         style="max-width:440px;background:#ffffff;border:1px solid {LINE};border-radius:20px;">
    <tr><td style="padding:28px 32px 0;font-family:{FONT};">
      <table role="presentation" cellpadding="0" cellspacing="0"><tr>
        <td style="vertical-align:middle;"><img src="cid:{LOGO_CID}" width="41" height="24" alt=""
            style="display:block;border:0;"></td>
        <td style="vertical-align:middle;padding-left:8px;color:{NAVY};font-size:19px;
                   font-weight:700;letter-spacing:-0.01em;font-family:{FONT};">연픽</td>
      </tr></table>
    </td></tr>
    <tr><td style="padding:20px 32px 0;font-family:{FONT};">
      <h1 style="margin:0;color:{INK};font-size:22px;font-weight:700;letter-spacing:-0.02em;">
        {action} 인증 코드예요</h1>
      <p style="margin:8px 0 0;color:{MUTED};font-size:15px;line-height:1.6;">
        아래 6자리 숫자를 연픽 화면에 입력해 주세요.</p>
    </td></tr>
    <tr><td align="center" style="padding:28px 32px 8px;">
      <table role="presentation" cellpadding="0" cellspacing="0"><tr>{digits}</tr></table>
    </td></tr>
    <tr><td align="center" style="padding:0 32px 28px;font-family:{FONT};">
      <p style="margin:12px 0 0;color:{MUTED};font-size:13px;">
        <strong style="color:{NAVY};">{minutes}분</strong> 동안 쓸 수 있어요</p>
    </td></tr>
    <tr><td style="padding:20px 32px 28px;border-top:1px solid {LINE};font-family:{FONT};">
      <p style="margin:0;color:{MUTED};font-size:13px;line-height:1.7;">
        요청하지 않았다면 이 메일은 무시해도 돼요.<br>코드는 다른 사람에게 알려 주지 마세요.</p>
    </td></tr>
  </table>
  <p style="margin:16px 0 0;color:#a0a8b6;font-size:12px;line-height:1.7;font-family:{FONT};">
    연픽 · 연세대 수강신청·마일리지 도우미<br>{DISCLAIMER}</p>
</td></tr>
</table>
</body>
</html>"""
