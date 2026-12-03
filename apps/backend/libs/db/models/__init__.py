"""SQLAlchemy 모델. Alembic이 읽도록 여기서 import한다."""

from libs.db.models.account import (
    AuthSession,
    Profile,
    ProfileMajor,
    SemesterArea,
    SemesterCourse,
    SemesterPreference,
    SemesterStatus,
    SemesterTimetable,
    User,
)
from libs.db.models.catalog import BudgetRule, College, Department, GraduationRule
from libs.db.models.mileage import (
    Bid,
    Classification,
    Course,
    CourseCode,
    CourseGradeQuota,
    CourseInfo,
    CourseTargetGrade,
    OfferingCollege,
    OfferingDepartment,
    Semester,
)

__all__ = [
    "AuthSession",
    "Profile",
    "ProfileMajor",
    "User",
    "Bid",
    "BudgetRule",
    "Classification",
    "College",
    "Course",
    "CourseCode",
    "CourseGradeQuota",
    "CourseInfo",
    "CourseTargetGrade",
    "Department",
    "GraduationRule",
    "OfferingCollege",
    "OfferingDepartment",
    "Semester",
    "SemesterArea",
    "SemesterCourse",
    "SemesterPreference",
    "SemesterStatus",
    "SemesterTimetable",
]
