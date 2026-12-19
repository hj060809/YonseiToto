"""계정 만들기와 로그인. 입력 검사는 모두 여기서 한다 (화면 검사는 믿지 않는다).

메일 인증은 처음 한 번만 한다 (연세 메일로 받은 6자리 코드, libs/auth/email_code.py).
    가입        코드를 맞혀야 계정을 만든다
    로그인      인증을 마친 계정은 이메일만으로 로그인한다.
                메일 인증을 붙이기 전에 만든 계정 (email_verified_at 이 빔) 만
                처음 한 번 코드를 맞힌다
중요한 정보가 없어서 정한 것이다: 남의 연세 아이디를 알면 그 계정으로 로그인할 수 있다.
세션은 부르는 쪽이 시작한다.

가입한 뒤에는 이메일 말고 내 정보 (학과, 학번, 학년, 마일리지 총량, 이중전공, 부전공) 를
update_profile 로 고칠 수 있다. delete_account 는 계정과 그 계정의 모든 기록을 지운다.
"""

import re
from dataclasses import dataclass, field
from datetime import UTC, datetime

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from apps.client.catalog.budget import find_budget
from apps.client.semester.service import semester_number, target_semester
from libs.auth import email_code
from libs.database.models.account import AuthSession, EmailCode, Profile, ProfileMajor, User
from libs.database.models.catalog import Department
from libs.database.models.planning import SemesterArea, SemesterCourse, SemesterPreference
from libs.database.models.semester import SemesterStatus
from libs.database.models.timetable import SemesterTimetable
from libs.graphql import BusinessException

DOMAIN = "yonsei.ac.kr"
LOCAL_PART = re.compile(r"^[a-z0-9._-]{1,64}$")
FIRST_ADMISSION_YEAR = 2000
MAX_GRADE = 5
MAX_EXTRA_MAJORS = 3
BUDGET_RANGE = (1, 100)


@dataclass
class ProfileInput:
    department_id: str
    admission_year: int
    grade: int
    mileage_budget: int
    double_major_ids: list[str] = field(default_factory=list)
    minor_ids: list[str] = field(default_factory=list)


@dataclass
class SignUp(ProfileInput):
    email_id: str = ""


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


async def _check_profile(db: AsyncSession, data: ProfileInput) -> bool:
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


async def _ensure_new(db: AsyncSession, email: str) -> None:
    if await db.scalar(select(User.id).where(User.email == email)):
        raise BusinessException("이미 가입한 이메일이에요. 로그인해 주세요.", "EMAIL_TAKEN")


async def request_code(db: AsyncSession, email_id: str, purpose: str) -> None:
    """가입 (sign_up) 또는 로그인 (log_in) 인증 코드를 보낸다."""
    email = normalize_email(email_id)
    if purpose == "sign_up":
        await _ensure_new(db, email)
    elif purpose == "log_in":
        user = await find_user(db, email_id)
        if user.email_verified_at is not None:
            raise BusinessException(
                "이미 인증한 계정이에요. 바로 로그인해 주세요.", "ALREADY_VERIFIED"
            )
    await email_code.request_code(db, email, purpose)


async def code_bounced(db: AsyncSession, email_id: str) -> bool:
    """방금 보낸 인증 코드 메일이 '없는 주소' 로 되돌아왔는가 (이메일 오타 알림용)."""
    return await email_code.bounced(db, normalize_email(email_id))


async def sign_up(db: AsyncSession, data: SignUp, code: str) -> User:
    email = normalize_email(data.email_id)
    edited = await _check_profile(db, data)
    await _ensure_new(db, email)
    await email_code.verify_code(db, email, "sign_up", code)

    user = User(email=email, email_verified_at=datetime.now(UTC))
    user.profile = Profile(
        department_id=data.department_id,
        admission_year=data.admission_year,
        grade=data.grade,
        mileage_budget=data.mileage_budget,
        mileage_budget_edited=edited,
        majors=_majors(data),
    )
    db.add(user)
    try:
        await db.flush()
    except IntegrityError as e:
        # 같은 이메일로 동시에 두 번 가입한 경우
        await db.rollback()
        raise BusinessException("이미 가입한 이메일이에요. 로그인해 주세요.", "EMAIL_TAKEN") from e
    return user


def _majors(data: ProfileInput) -> list[ProfileMajor]:
    return [
        *(
            ProfileMajor(department_id=d, kind="double", sort=i)
            for i, d in enumerate(data.double_major_ids)
        ),
        *(
            ProfileMajor(department_id=d, kind="minor", sort=i)
            for i, d in enumerate(data.minor_ids)
        ),
    ]


async def update_profile(db: AsyncSession, user: User, data: ProfileInput) -> Profile:
    """내 정보를 고친다. 이메일은 고칠 수 없다.
    학년을 바꾸면 이번 학기 정보 (semester_statuses) 의 학년도 맞춘다 (save_status 와 반대 방향)."""
    profile = user.profile
    if profile is None:
        raise BusinessException("내 정보가 없어요. 다시 가입해 주세요.", "NO_PROFILE")
    edited = await _check_profile(db, data)
    profile.department_id = data.department_id
    profile.admission_year = data.admission_year
    profile.grade = data.grade
    profile.mileage_budget = data.mileage_budget
    profile.mileage_budget_edited = edited
    # 같은 학과를 지웠다 다시 넣으면 기본 키가 겹치므로, 먼저 지우고 flush 한 뒤 넣는다
    profile.majors.clear()
    await db.flush()
    profile.majors.extend(_majors(data))
    status = await db.get(SemesterStatus, (user.id, semester_number(*target_semester())))
    if status is not None:
        status.grade = data.grade
    await db.flush()
    return profile


# 계정 (users.id) 에 딸린 표. 지우는 순서대로 (profile_majors 는 profiles 를 가리킨다)
_USER_TABLES = (
    SemesterTimetable,
    SemesterPreference,
    SemesterArea,
    SemesterCourse,
    SemesterStatus,
    ProfileMajor,
    Profile,
    AuthSession,
)


async def delete_account(db: AsyncSession, user: User, email_id: str) -> None:
    """계정과 그 계정의 모든 기록을 지운다. 실수를 막으려고 이메일 아이디를 다시 받는다.

    FK 가 모두 ON DELETE CASCADE 지만, DB 설정 (SQLite 의 foreign_keys) 에 기대지 않고
    표마다 직접 지운다.
    메일 인증 코드 (email_codes) 는 계정이 아니라 이메일에 붙어 있어서 이메일로 지운다.
    """
    if normalize_email(email_id) != user.email:
        raise BusinessException(
            "이메일 아이디가 맞지 않아요. 다시 적어 주세요.", "CONFIRM_MISMATCH"
        )
    user_id, email = user.id, user.email
    for model in _USER_TABLES:
        await db.execute(delete(model).where(model.user_id == user_id))
    await db.execute(delete(EmailCode).where(EmailCode.email == email))
    await db.execute(delete(User).where(User.id == user_id))
    db.expunge(user)


async def reload_user(db: AsyncSession, user_id: str) -> User:
    """프로필·전공까지 DB 에서 다시 읽은 학생 (방금 바꾼 값을 응답에 담는다)."""
    statement = (
        select(User)
        .where(User.id == user_id)
        .options(selectinload(User.profile).selectinload(Profile.majors))
        .execution_options(populate_existing=True)
    )
    return (await db.execute(statement)).scalar_one()


async def find_user(db: AsyncSession, email_id: str) -> User:
    email = normalize_email(email_id)
    user = await db.scalar(select(User).where(User.email == email))
    if user is None:
        raise BusinessException("가입하지 않은 이메일이에요. 처음이면 가입해 주세요.", "NO_ACCOUNT")
    return user


async def log_in(db: AsyncSession, email_id: str, code: str | None) -> User:
    user = await find_user(db, email_id)
    if user.email_verified_at is not None:
        return user
    # 메일 인증을 붙이기 전에 만든 계정: 처음 한 번 코드를 맞힌다
    if not code:
        raise BusinessException(
            "처음 한 번 메일 인증이 필요해요. 메일로 받은 인증 코드를 넣어 주세요.",
            "EMAIL_NOT_VERIFIED",
        )
    await email_code.verify_code(db, user.email, "log_in", code)
    user.email_verified_at = datetime.now(UTC)
    return user
