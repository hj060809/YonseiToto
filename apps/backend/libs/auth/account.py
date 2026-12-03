"""계정 만들기와 로그인. 입력 검사는 모두 여기서 한다 (화면 검사는 믿지 않는다).

메일 인증은 아직 없다. Supabase Auth 를 붙이면 sign_up, log_in 은 메일 링크를 누른 뒤에
세션을 시작하도록 바꾼다. 그 전까지는 이메일만 알면 그 계정으로 로그인할 수 있다.
"""

import re
from dataclasses import dataclass, field
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from libs.catalog.budget import find_budget
from libs.db.models import Department, Profile, ProfileMajor, User
from libs.exceptions import BusinessException

DOMAIN = "yonsei.ac.kr"
LOCAL_PART = re.compile(r"^[a-z0-9._-]{1,64}$")
FIRST_ADMISSION_YEAR = 2000
MAX_GRADE = 5
MAX_EXTRA_MAJORS = 3
BUDGET_RANGE = (1, 100)


@dataclass
class SignUp:
    email_id: str
    department_id: str
    admission_year: int
    grade: int
    mileage_budget: int
    double_major_ids: list[str] = field(default_factory=list)
    minor_ids: list[str] = field(default_factory=list)


def normalize_email(email_id: str) -> str:
    """이메일 앞부분만 받는다. 뒤에 @yonsei.ac.kr 을 붙여 소문자로 돌려준다."""
    local = email_id.strip().lower()
    if local.endswith("@" + DOMAIN):
        local = local[: -len(DOMAIN) - 1]
    if not LOCAL_PART.match(local):
        raise BusinessException(
            "아이디에는 영문, 숫자, 점(.), 밑줄(_), 하이픈(-)만 쓸 수 있어요.", "INVALID_EMAIL"
        )
    return f"{local}@{DOMAIN}"


async def _check_profile(db: AsyncSession, data: SignUp) -> bool:
    """내 정보를 검사한다. 돌려주는 값: 마일리지 총량을 수강편람 기준과 다르게 적었는가."""
    this_year = datetime.now(UTC).year
    if not FIRST_ADMISSION_YEAR <= data.admission_year <= this_year + 1:
        raise BusinessException("학번을 다시 골라 주세요.", "INVALID_ADMISSION_YEAR")
    if not 1 <= data.grade <= MAX_GRADE:
        raise BusinessException("학년을 다시 골라 주세요.", "INVALID_GRADE")
    if not BUDGET_RANGE[0] <= data.mileage_budget <= BUDGET_RANGE[1]:
        raise BusinessException(
            f"마일리지 총량은 {BUDGET_RANGE[0]}에서 {BUDGET_RANGE[1]} 사이로 적어 주세요.",
            "INVALID_BUDGET",
        )

    extra = data.double_major_ids + data.minor_ids
    if len(data.double_major_ids) > MAX_EXTRA_MAJORS or len(data.minor_ids) > MAX_EXTRA_MAJORS:
        raise BusinessException(
            f"이중전공과 부전공은 각각 {MAX_EXTRA_MAJORS}개까지 고를 수 있어요.", "TOO_MANY_MAJORS"
        )
    if len(set(extra)) != len(extra) or data.department_id in extra:
        raise BusinessException("같은 학과를 두 번 고를 수 없어요.", "DUPLICATE_MAJOR")
    ids = {data.department_id, *extra}
    found = await db.scalar(
        select(func.count()).select_from(Department).where(Department.id.in_(ids))
    )
    if found != len(ids):
        raise BusinessException("학과를 다시 골라 주세요.", "UNKNOWN_DEPARTMENT")

    rule = await find_budget(db, data.department_id, data.admission_year, data.grade)
    return rule is None or rule.budget != data.mileage_budget


async def sign_up(db: AsyncSession, data: SignUp) -> User:
    email = normalize_email(data.email_id)
    edited = await _check_profile(db, data)
    if await db.scalar(select(User.id).where(User.email == email)):
        raise BusinessException("이미 가입한 이메일이에요. 로그인해 주세요.", "EMAIL_TAKEN")

    user = User(email=email)
    user.profile = Profile(
        department_id=data.department_id,
        admission_year=data.admission_year,
        grade=data.grade,
        mileage_budget=data.mileage_budget,
        mileage_budget_edited=edited,
        majors=[
            *(
                ProfileMajor(department_id=d, kind="double", sort=i)
                for i, d in enumerate(data.double_major_ids)
            ),
            *(
                ProfileMajor(department_id=d, kind="minor", sort=i)
                for i, d in enumerate(data.minor_ids)
            ),
        ],
    )
    db.add(user)
    try:
        await db.flush()
    except IntegrityError as e:
        # 같은 이메일로 동시에 두 번 가입한 경우
        await db.rollback()
        raise BusinessException("이미 가입한 이메일이에요. 로그인해 주세요.", "EMAIL_TAKEN") from e
    return user


async def find_user(db: AsyncSession, email_id: str) -> User:
    email = normalize_email(email_id)
    user = await db.scalar(select(User).where(User.email == email))
    if user is None:
        raise BusinessException("가입하지 않은 이메일이에요. 처음이면 가입해 주세요.", "NO_ACCOUNT")
    return user
