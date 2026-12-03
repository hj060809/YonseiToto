"""mileage.db 의 표 구조(스키마). 새 DB 를 빈 표로 만든다.

실행 (저장소 최상위에서)
    python -m bet.data.schema [경로]     # 기본 경로 bet/data/mileage.db. 파일이 이미 있으면 만들지 않는다

표 구조 (열 이름은 dataset.py 의 필드 이름과 같다)

    공통 표
    vocabulary          문자열 ↔ 정수 번호표. 모든 식별자 문자열이 여기 한 곳에만 있다
        kind            종류: 'course_code' | 'department' | 'classification' | 'college'
        id              그 종류 안의 번호 (1 부터). 다른 표는 이 번호만 쓴다. 한 번 붙인 번호는 바꾸지 않는다
        name            원래 문자열. (kind, name) 중복 불가
    semesters           학기 번호 ↔ 연도·학기
        semester        학기 번호 = 연도 × 2 − 1 (1학기), 연도 × 2 (2학기). 예: 2024-1 → 4047
        year, term      연도, 학기 (1 | 2)

    과목 표
    course_info         분반의 고정 정보 (학기 구분 없음)
        course_code, division, title, credits, classification, college, departure
    course_target_grades    과목 대상 학년. 한 분반에 여러 행 (Course.targetGrade)
        course_code, division, grade
    courses             학기별 분반 정보. course_info 에 있는 분반만
        semester, course_code, division, capacity, maxMileage, majorQuotaPercent
    course_grade_quotas 학기별 학년 정원 (Course.gradeQuotas). 0 = 학년 정원 없음
        semester, course_code, division, grade (1~4), quota

    신청 표
    bids                신청 기록 하나 (Bid)
        id, semester, course_code, division, grade, isInMajor, mileage, requested,
        isGraduate, isFirst, isRegistered, creditCompletionRate, earnedBefPerAllowed
        참/거짓 열은 0 | 1
"""
import sqlite3
import sys
from pathlib import Path

DB_PATH = Path(__file__).with_name("mileage.db")

SCHEMA = """
CREATE TABLE vocabulary (
    kind TEXT NOT NULL,
    id   INTEGER NOT NULL,
    name TEXT NOT NULL,
    PRIMARY KEY (kind, id),
    UNIQUE (kind, name)
);
CREATE TABLE semesters (
    semester INTEGER PRIMARY KEY,
    year     INTEGER NOT NULL,
    term     INTEGER NOT NULL CHECK (term IN (1, 2))
);
CREATE TABLE course_info (
    course_code    INTEGER NOT NULL,
    division       INTEGER NOT NULL,
    title          TEXT NOT NULL,
    credits        INTEGER NOT NULL,
    classification INTEGER NOT NULL,
    college        INTEGER NOT NULL,
    departure      INTEGER NOT NULL,
    PRIMARY KEY (course_code, division)
);
CREATE TABLE course_target_grades (
    course_code INTEGER NOT NULL,
    division    INTEGER NOT NULL,
    grade       INTEGER NOT NULL,
    PRIMARY KEY (course_code, division, grade),
    FOREIGN KEY (course_code, division) REFERENCES course_info
);
CREATE TABLE courses (
    semester          INTEGER NOT NULL REFERENCES semesters,
    course_code       INTEGER NOT NULL,
    division          INTEGER NOT NULL,
    capacity          INTEGER NOT NULL,
    maxMileage        INTEGER NOT NULL,
    majorQuotaPercent INTEGER NOT NULL,
    PRIMARY KEY (semester, course_code, division),
    FOREIGN KEY (course_code, division) REFERENCES course_info
);
CREATE TABLE course_grade_quotas (
    semester    INTEGER NOT NULL,
    course_code INTEGER NOT NULL,
    division    INTEGER NOT NULL,
    grade       INTEGER NOT NULL,
    quota       INTEGER NOT NULL,
    PRIMARY KEY (semester, course_code, division, grade),
    FOREIGN KEY (semester, course_code, division) REFERENCES courses
);
CREATE TABLE bids (
    id                   INTEGER PRIMARY KEY,
    semester             INTEGER NOT NULL REFERENCES semesters,
    course_code          INTEGER NOT NULL,
    division             INTEGER NOT NULL,
    grade                INTEGER NOT NULL,
    isInMajor            INTEGER NOT NULL,
    mileage              INTEGER NOT NULL,
    requested            INTEGER NOT NULL,
    isGraduate           INTEGER NOT NULL,
    isFirst              INTEGER NOT NULL,
    isRegistered         INTEGER NOT NULL,
    creditCompletionRate REAL NOT NULL,
    earnedBefPerAllowed  REAL NOT NULL
);
CREATE INDEX bids_semester ON bids (semester);
"""


def create(path: Path = DB_PATH) -> None:
    """path 에 빈 표만 있는 새 DB 를 만든다. 파일이 이미 있으면 FileExistsError (덮어쓰지 않는다)."""
    path = Path(path)
    if path.exists():
        raise FileExistsError(f"{path} 가 이미 있다")
    conn = sqlite3.connect(path)
    conn.executescript(SCHEMA)
    conn.close()


if __name__ == "__main__":
    create(Path(sys.argv[1]) if len(sys.argv) > 1 else DB_PATH)
