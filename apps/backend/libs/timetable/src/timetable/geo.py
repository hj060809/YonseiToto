"""위도·경도 → 엔진의 격자 좌표 (건물 좌표, 앵커 좌표. 위치 점수가 쓴다)."""
import math
from collections.abc import Callable

GRID = 10.0                     # 엔진은 좌표를 0~GRID 격자로 본다
METERS_PER_DEGREE = 111_320.0


def projection(frame: list[tuple[float, float]]) -> Callable[[float, float], tuple[float, float]]:
    """(위도, 경도) → 격자 좌표 함수. frame 의 점들이 0~GRID 격자에 들어가게 줄인다.

    frame 밖의 점은 같은 비율로 격자를 벗어난다 (멀리 있는 캠퍼스는 위치 점수가 0 이 된다).
    """
    lat0 = min(p[0] for p in frame)
    lon0 = min(p[1] for p in frame)
    cos = math.cos(math.radians(lat0))

    def meters(lat: float, lon: float) -> tuple[float, float]:
        return (lon - lon0) * METERS_PER_DEGREE * cos, (lat - lat0) * METERS_PER_DEGREE

    extent = max(max(meters(*p)) for p in frame) or 1.0

    def point(lat: float, lon: float) -> tuple[float, float]:
        x, y = meters(lat, lon)
        return x / extent * GRID, y / extent * GRID

    return point
