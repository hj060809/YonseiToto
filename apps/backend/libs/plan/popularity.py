"""교수 선호도: 지난 마일리지 신청 기록으로 학생들이 어느 교수의 분반을 더 원했는지 추정한다.

강의평이 없어서 대신 쓰는 값이다. 강의의 질이 아니라 학생 선호도다
(성적을 후하게 주거나 과제가 적은 수업에도 신청이 몰린다).

신호 (분반마다)
    경쟁률       log((신청자 수 + 1) / (정원 + 1))
    높게 건 비율  마일리지를 상한의 절반 이상 건 신청자 비율
    두 값을 표준화해 평균 낸 것이 그 분반의 인기다.

비교 방법
    1. 같은 학기·같은 과목에서 교수가 2명 이상 갈리는 묶음만 쓴다.
       묶음 평균을 빼서 (묶음 안에서 비교해서) 과목 자체의 인기와 학기 차이를 없앤다.
    2. 교수와 상관없이 몰리는 이유를 같은 방식으로 빼고 선형 회귀로 걷어 낸다:
       정원 (log), 1교시, 점심 교시, 저녁 (9교시~), 금요일, 토요일, 겹쳐도 되는 동영상 칸 비율.
    3. 남은 값 (잔차) 을 교수마다 더해 (분반 수 + SHRINK) 로 나눈다.
       분반이 적은 교수는 0 (보통) 쪽으로 당겨진다. 공동 강의 분반은 교수마다 같은 잔차를 준다.
    4. 0~1 로 바꾼다: 0.5 + 0.5 × tanh(효과 / (SPREAD × 효과의 표준편차)). 데이터가 없는 교수는 0.5.
       SPREAD 가 1 이면 13% 가 0 이나 1 에 몰려서 2 로 둔다.

확인 (2026-12-06): 1학기 기록과 2학기 기록으로 따로 계산한 같은 교수 621명의 점수 상관이 0.51.

계산은 신청 기록이 바뀔 때만 다시 한다 (신청 기록 수와 가장 큰 번호로 알아챈다).
"""

import math
from collections import defaultdict

import numpy as np
from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from libs.db.models import Bid, Classroom, Course, CourseProfessor, CourseTime

# 분반 수가 이만큼일 때 효과가 절반으로 줄어든다
SHRINK = 3.0
# 효과를 0~1 로 바꿀 때의 폭 (표준편차의 몇 배를 tanh 의 1 로 볼까)
SPREAD = 2.0
# 상한의 이 비율 이상 걸면 높게 건 것
HIGH_SHARE = 0.5
NEUTRAL = 0.5
LUNCH = (4, 5)
EVENING = 9

_cache: dict = {"stamp": None, "scores": {}}


async def professor_scores(db: AsyncSession) -> dict[int, float]:
    """교수 번호 → 선호도 (0~1). 비교할 데이터가 없는 교수는 없다 (NEUTRAL 로 본다)."""
    stamp = tuple((await db.execute(select(func.count(Bid.id), func.max(Bid.id)))).one())
    if _cache["stamp"] == stamp:
        return _cache["scores"]
    scores = await _compute(db)
    _cache.update(stamp=stamp, scores=scores)
    return scores


async def _compute(db: AsyncSession) -> dict[int, float]:
    bids = (
        await db.execute(
            select(
                Bid.course_id,
                func.count(Bid.id),
                func.sum(case((Bid.mileage >= Course.max_mileage * HIGH_SHARE, 1), else_=0)),
            )
            .join(Course, Course.id == Bid.course_id)
            .group_by(Bid.course_id)
        )
    ).all()
    applied = {r[0]: (r[1], r[2] or 0) for r in bids}
    courses = (
        await db.execute(
            select(Course.id, Course.semester, Course.course_code_id, Course.capacity).where(
                Course.capacity > 0
            )
        )
    ).all()
    teachers: dict[int, list[int]] = defaultdict(list)
    for course_id, professor_id in (
        await db.execute(select(CourseProfessor.course_id, CourseProfessor.professor_id))
    ).all():
        teachers[course_id].append(professor_id)
    slots: dict[int, list] = defaultdict(list)
    for course_id, day, period, overlap in (
        await db.execute(
            select(
                CourseTime.course_id, CourseTime.day, CourseTime.period, Classroom.allows_overlap
            ).outerjoin(Classroom, Classroom.id == CourseTime.classroom_id)
        )
    ).all():
        slots[course_id].append((day, period, bool(overlap)))

    # 같은 학기·같은 과목에서 교수가 갈리는 묶음
    groups: dict[tuple[int, int], list] = defaultdict(list)
    for c in courses:
        if c.id in applied and teachers.get(c.id):
            groups[(c.semester, c.course_code_id)].append(c)
    rows = []
    for members in groups.values():
        if len({tuple(sorted(teachers[c.id])) for c in members}) < 2:
            continue
        for c in members:
            n, high = applied[c.id]
            times = slots.get(c.id, [])
            fixed = [(d, p) for d, p, o in times if not o]
            rows.append(
                (
                    (c.semester, c.course_code_id),
                    c.id,
                    math.log((n + 1) / (c.capacity + 1)),
                    high / n,
                    [
                        math.log(c.capacity),
                        float(any(p == 1 for _, p in fixed)),
                        float(any(p in LUNCH for _, p in fixed)),
                        float(any(p >= EVENING for _, p in fixed)),
                        float(any(d == 4 for d, _ in fixed)),
                        float(any(d == 5 for d, _ in fixed)),
                        (len(times) - len(fixed)) / len(times) if times else 0.0,
                    ],
                )
            )
    if len(rows) < 10:
        return {}

    comp = np.array([r[2] for r in rows])
    high = np.array([r[3] for r in rows])
    y = (_z(comp) + _z(high)) / 2
    x = np.array([r[4] for r in rows])
    # 묶음 평균을 뺀다 (묶음 안에서 비교)
    index: dict[tuple, list[int]] = defaultdict(list)
    for i, r in enumerate(rows):
        index[r[0]].append(i)
    for members in index.values():
        y[members] -= y[members].mean()
        x[members] -= x[members].mean(axis=0)
    coef, *_ = np.linalg.lstsq(x, y, rcond=None)
    residual = y - x @ coef

    total: dict[int, float] = defaultdict(float)
    count: dict[int, int] = defaultdict(int)
    for r, e in zip(rows, residual, strict=True):
        for p in teachers[r[1]]:
            total[p] += float(e)
            count[p] += 1
    effect = {p: total[p] / (count[p] + SHRINK) for p in total}
    scale = SPREAD * float(np.std(list(effect.values()))) or 1.0
    return {p: NEUTRAL + 0.5 * math.tanh(v / scale) for p, v in effect.items()}


def _z(values: "np.ndarray") -> "np.ndarray":
    std = values.std()
    return (values - values.mean()) / std if std else values * 0.0


def section_score(scores: dict[int, float], professors: list[int]) -> float:
    """분반의 선호도: 그 분반 교수들의 평균. 아무도 모르면 NEUTRAL."""
    known = [scores[p] for p in professors if p in scores]
    return sum(known) / len(known) if known else NEUTRAL
