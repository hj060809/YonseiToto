"""이번 학기 정보: 어느 학기인지 정하고, 학생이 적은 값을 검사해 저장한다."""

from dataclasses import dataclass
from datetime import date

from sqlalchemy.ext.asyncio import AsyncSession

from libs.database.models.account import User
from libs.database.models.semester import SemesterStatus
from libs.graphql import BusinessException

MAX_EARNED = 300
MAX_SEMESTER_CREDITS = 40
MAX_CREDITS_LIMIT = 22  # 연세대 학기당 신청 상한 (18·19학점 + 평점 3.75 이상 3학점)
DEFAULT_MAX_CREDITS = 18  # 이번 학기 최대 학점을 정하지 않았을 때 (엔진 요청 maxCredits 기본값)


def target_semester(today: date | None = None) -> tuple[int, int]:
    """다음에 수강신청할 학기 (연도, 학기).

    1~2월은 그해 1학기, 3~8월은 그해 2학기, 9~12월은 다음 해 1학기.
    """
    today = today or date.today()
    if today.month <= 2:
        return today.year, 1
    if today.month <= 8:
        return today.year, 2
    return today.year + 1, 1


def semester_number(year: int, term: int) -> int:
    """engine 과 같은 학기 번호. 2024-1 은 4047."""
    return year * 2 - 1 if term == 1 else year * 2


@dataclass
class StatusInput:
    earned_credits: int | None
    prev_earned_credits: int | None
    prev_allowed_credits: int | None
    # 이번 학기 최대 학점. None 이면 저장한 값을 그대로 둔다
    max_credits: int | None = None


def _check(data: StatusInput) -> None:
    if data.earned_credits is not None and not 0 <= data.earned_credits <= MAX_EARNED:
        raise BusinessException(
            f"지금까지 딴 학점은 0에서 {MAX_EARNED} 사이로 적어 주세요.", "INVALID_CREDITS"
        )
    for value, label in (
        (data.prev_earned_credits, "직전 학기에 딴 학점"),
        (data.prev_allowed_credits, "직전 학기 최대 수강 학점"),
    ):
        if value is not None and not 0 <= value <= MAX_SEMESTER_CREDITS:
            raise BusinessException(
                f"{label}은 0에서 {MAX_SEMESTER_CREDITS} 사이로 적어 주세요.", "INVALID_CREDITS"
            )
    if data.max_credits is not None and not 1 <= data.max_credits <= MAX_CREDITS_LIMIT:
        raise BusinessException("이번 학기 최대 학점을 다시 골라 주세요.", "INVALID_CREDITS")
    if data.prev_allowed_credits == 0:
        raise BusinessException("직전 학기 최대 수강 학점을 다시 골라 주세요.", "INVALID_CREDITS")
    if (
        data.prev_earned_credits is not None
        and data.prev_allowed_credits is not None
        and data.prev_earned_credits > data.prev_allowed_credits
    ):
        raise BusinessException(
            "직전 학기에 딴 학점이 최대 수강 학점보다 많아요. 다시 확인해 주세요.",
            "INVALID_CREDITS",
        )


async def save_status(db: AsyncSession, user: User, data: StatusInput) -> SemesterStatus:
    """학점 정보를 저장한다. 학년과 졸업·수료 신청은 내 정보(프로필)에만 있다."""
    _check(data)
    semester = semester_number(*target_semester())
    status = await db.get(SemesterStatus, (user.id, semester))
    if status is None:
        status = SemesterStatus(user_id=user.id, semester=semester)
        db.add(status)
    status.earned_credits = data.earned_credits
    status.prev_earned_credits = data.prev_earned_credits
    status.prev_allowed_credits = data.prev_allowed_credits
    if data.max_credits is not None:
        status.max_credits = data.max_credits
    await db.flush()
    return status


def ratio(numerator: int | None, denominator: int | None) -> float | None:
    """비율. 둘 중 하나라도 없으면 None. 1 을 넘으면 1 (엔진 동점 기준이 최대 1.00)."""
    if numerator is None or not denominator:
        return None
    return min(numerator / denominator, 1.0)
