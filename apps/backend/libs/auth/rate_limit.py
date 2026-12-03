"""IP 마다 짧은 시간에 너무 많이 부르는 것을 막는다. 서버 프로세스 하나 안에서만 센다.

서버를 여러 개 띄우면 각자 따로 센다. 그때는 Redis 같은 공용 저장소로 옮긴다.
"""

import time
from collections import defaultdict, deque

from starlette.requests import Request

from libs.exceptions import BusinessException

_hits: dict[str, deque[float]] = defaultdict(deque)


def client_ip(request: Request) -> str:
    # 앞단 프록시(nginx 등)를 두면 uvicorn 에 --proxy-headers --forwarded-allow-ips 를 줘서
    # request.client 가 실제 학생 IP 가 되게 한다
    return request.client.host if request.client else "unknown"


def check(request: Request, action: str, limit: int, window_seconds: int) -> None:
    key = f"{action}:{client_ip(request)}"
    now = time.monotonic()
    hits = _hits[key]
    while hits and hits[0] <= now - window_seconds:
        hits.popleft()
    if len(hits) >= limit:
        raise BusinessException("요청이 너무 많아요. 잠시 뒤 다시 시도해 주세요.", "RATE_LIMITED")
    hits.append(now)
