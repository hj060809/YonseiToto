"""마일리지 GraphQL 타입."""

import strawberry

from apps.client.planning.types import TimeSlotType


@strawberry.type
class MileageCourse:
    course_code_id: int
    division: int
    # 실습 분반 (없으면 0)
    practice_division: int
    title: str
    credits: float
    source: str
    times: list[TimeSlotType]
    # 이 과목에 걸 수 있는 최대 마일리지
    cap: int
    weight: float
    is_in_major: bool
    is_first: bool
    # 모델이 추천한 마일리지 (0 이면 신청하지 않음)
    recommended: int
    # 1~36점을 걸 때의 합격 확률. curve[m - 1] 이 m 점의 확률. 예측하지 않은 과목은 빈 목록
    curve: list[float]
    # 저장한 마일리지. 저장한 적이 없으면 null
    saved: int | None
    # predicted (예측함) | no_record (공식 마일리지 기록 없음) | new (새로 개설된 과목)
    # no_record 와 new 는 자동 배분에서 빼고 (0점) 학생이 직접 넣는다
    record: str
    # 예측에 쓴 개설 정보의 학기 (예: "2025-1"). 예측하지 않았으면 null
    based_on: str | None


@strawberry.type
class MileageBid:
    mileage: int
    grade: int
    is_in_major: bool
    # 그 학생이 신청한 과목 수
    requested: int
    is_graduate: bool
    is_first: bool
    # 합격 (수강 확정)
    is_registered: bool
    # 총 이수 학점 / 졸업 학점
    credit_completion_rate: float
    # 직전 학기 이수 학점 / 수강 가능 학점
    earned_bef_per_allowed: float


@strawberry.type
class MileageRecord:
    # 학기 (예: "2025-1")
    semester: str
    # 실습 분반 (없으면 0)
    practice_division: int
    professors: list[str]
    capacity: int
    max_mileage: int
    # 전공자 정원
    major_quota: int | None
    # 신청 기록 전부. 마일리지 높은 순, 같으면 합격이 먼저
    bids: list[MileageBid]


@strawberry.type
class MileagePlan:
    budget: int
    # 이번 학기 (예: "2026-2")
    semester: str
    max_per_course: int
    courses: list[MileageCourse]
    # 모르는 동점 조건을 기준 학생 값으로 채운 항목 (예: 총 이수 비율)
    standard_used: list[str]


@strawberry.input
class MileageInput:
    course_code_id: int
    division: int
    mileage: int
    # 실습 분반 (없으면 0)
    practice_division: int = 0
