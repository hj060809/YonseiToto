"""테스트용 가짜 데이터. 진짜 강의 시간·교수·건물 데이터가 모이면 이 파일을 지운다.

지우는 방법
    1. 이 파일을 지운다.
    2. 이 파일을 부르는 곳을 지운다: `grep -rn "FAKE" apps/backend/libs` 로 찾는다 (libs/plan/request.py 의 표시한 블록 하나).

하는 일
    fill_sections   분반에서 비어 있는 것만 채운다 (강의 시간, 교수, 건물). 진짜 값이 있으면 그대로 둔다.
    BUILDING_POINTS 건물 번호 → 좌표 (0~10 격자)
    ANCHOR_POINTS   앵커 → 좌표

같은 (학정 번호, 분반) 이면 언제나 같은 값이 나온다 (실행할 때마다 시간표가 바뀌지 않게).
연세대 시간표를 흉내 냈다: 1교시 9시, 월~금, 3학점은 "2교시 + 1교시" 나 "3교시 연속" 이 흔하다.
실제 시간표와는 다르므로 어떤 과목끼리 겹치는지는 현실과 다르다.
"""
import dataclasses
import random

from timetable.input import Anchor, Section, TimeSlot

WEEKDAYS = 5            # 월~금에만 넣는다
LAST_PERIOD = 9         # 9교시(17시)까지
BUILDINGS = 20

# 건물 번호 → 좌표. 앞(정문)이 y=0, 뒤(후문)가 y=10
BUILDING_POINTS: dict[int, tuple[float, float]] = {
    b: (float((b * 37) % 11), float((b * 53) % 11)) for b in range(1, BUILDINGS + 1)
}
ANCHOR_POINTS: dict[Anchor, tuple[float, float]] = {
    Anchor.FRONT: (5.0, 0.0),
    Anchor.BACK: (5.0, 10.0),
    Anchor.LEFT: (0.0, 5.0),
    Anchor.RIGHT: (10.0, 5.0),
}


def _block(rng: random.Random, day: int, length: int) -> list[TimeSlot]:
    start = rng.randint(1, LAST_PERIOD - length + 1)
    return [TimeSlot(day, start + i) for i in range(length)]


def _times(rng: random.Random, credits: int) -> tuple[TimeSlot, ...]:
    """학점 수만큼 교시를 잡는다. 하루에 한 덩어리씩."""
    hours = max(credits, 1)
    d1 = rng.randrange(WEEKDAYS)
    d2 = (d1 + rng.choice((2, 3))) % WEEKDAYS      # 월·수, 화·목, 수·금 처럼 떨어진 요일
    if hours == 1:
        parts = [(d1, 1)]
    elif hours == 2:
        parts = [(d1, 2)] if rng.random() < 0.6 else [(d1, 1), (d2, 1)]
    elif hours == 3:
        parts = [(d1, 3)] if rng.random() < 0.3 else [(d1, 2), (d2, 1)]
    else:
        first = hours // 2
        parts = [(d1, first), (d2, hours - first)]
    slots: list[TimeSlot] = []
    for day, length in parts:
        slots += _block(rng, day, min(length, LAST_PERIOD))
    return tuple(slots)


def fill_sections(sections: list[Section]) -> tuple[list[Section], set[tuple[int, int]]]:
    """(채운 분반 목록, 가짜 시간을 넣은 분반 키). 진짜 강의 시간이 있는 분반은 그대로 둔다."""
    filled, fake_keys = [], set()
    for s in sections:
        rng = random.Random(s.course_code * 1009 + s.division)
        changes = {}
        if not s.times:
            changes["times"] = _times(rng, s.credits)
            fake_keys.add(s.key)
        if not s.professor:
            changes["professor"] = s.course_code * 100 + rng.randint(1, 3)
        if s.building is None:
            changes["building"] = (s.departure * 7919) % BUILDINGS + 1
        filled.append(dataclasses.replace(s, **changes) if changes else s)
    return filled, fake_keys
