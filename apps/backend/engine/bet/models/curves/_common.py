"""곡선 모델 공통 층: Dataset(dataclass) → 숫자 행렬.

모든 곡선 모델은 이 파일의 함수로만 입력을 받는다. 그래서 Dataset 만 올바르게 만들면
어떤 곡선 모델이든 그대로 갈아끼울 수 있다. Dataset 의 식별자(학정 번호, 분반, 학과, 이수구분, 개설대학)는
이미 정수다 (dataset.py). 이 파일을 지나면 숫자 행렬만 남는다.

    section_id(course_code, division)       분반 하나를 정수 하나로
    bid_matrix(ds)                          신청 기록 행렬, 열은 B_*
    course_matrix(ds)                       과목 정보 행렬, 열은 C_*
    past_groups(history)                    과거 집단별 결과 행렬, 열은 P_*   (같은 history 면 다시 계산하지 않음)
    training_set(history)                   학습용 (특성 행렬 F_*, 탈락선, 신청자 수)  (같은 history 면 다시 계산하지 않음)
    upcoming_table(upcoming, history)       대상 학기 전체 특성 표 F_*  (같은 upcoming·history 면 다시 계산하지 않음)
    query_features(student, upcoming, history)   예측용 특성 행렬 F_*, student.choices 순서대로 한 행씩 (upcoming_table 에서 고름)
    ecdf(values, weights)                   탈락선 k = 0..36 마다 'k 이하인 값의 (가중) 비율'
    tie_win_rates(history, grade, major, tails)  동점일 때 이길 확률
    student_tie_win_rates(student, history)      학생이 고른 과목마다 동점일 때 이길 확률
    win_curves(cut_cdf, tie_win)            탈락선 분포 + 동점 승률 → 합격 확률 곡선
    semester_groups(target, history)        한 학기의 평가 대상 집단 (P_* 행)
    group_cut_cdf(model, groups, upcoming, history)   집단마다 예측 탈락선 분포
    bidder_win(cut_cdf, groups, target, history)      그 학기 실제 신청자마다 (예측 합격 확률, 실제 합격 여부)
    semester_cut_cdf(model, target, history)     한 학기 모든 집단의 (예측 탈락선 분포, 실제 탈락선)
    rolling_cut_cdf(model, history)         학기 순 교차 예측 (탈락선 분포)
    rolling_bidder_win(model, history)      학기 순 교차 예측 (신청자 합격 확률)

모든 곡선 모델의 계산 순서
    1. 탈락선의 분포 G 를 예측한다. G[i, k] = P(i 번째 과목의 탈락선 ≤ k), k = 0..36 (37칸).
       이 분포는 학생과 무관하다. 같은 집단이면 누가 신청하든 같다.
    2. 학생의 동점 조건으로 과목마다 동점 승률 q 를 구한다 (student_tie_win_rates).
    3. m 마일리지를 걸 때 합격 확률 = P(탈락선 < m) + P(탈락선 = m) × q
                                   = (1 − q) × G[m − 1] + q × G[m]      (win_curves)
    그래서 모든 곡선 모델은 cut_cdf(student, upcoming, history) → (과목 수, 37) 로 1 을 내고,
    predict 는 win_curves(cut_cdf, student_tie_win_rates) 로 2·3 을 한다.

용어
    집단        한 학기 × 분반 × 학년(2·3·4) × 전공 여부. 1학년은 2학년, 5학년 이상은 4학년으로 묶는다.
                같은 집단 안에서 마일리지와 동점 순서로 합격자를 가른다.
    동점 순서   같은 마일리지면 전공자 → 신청 과목 수(6 까지) → 졸업·수료 신청 → 초수강 → 총이수 비율
                → 직전학기 이수 비율 순으로 앞선 사람이 합격한다. 공개 결과의 공식 순위와 95.95% 일치했다.
                집단 안에서는 전공자 여부가 모두 같으므로 나머지 다섯 항목(꼬리, tail)만 비교한다.
    탈락선      그 집단 탈락자 중 동점 순서상 가장 앞선 사람의 마일리지 (cut).
                이 점수보다 많이 걸면 합격, 같으면 동점 순서에서 그 사람을 이겨야 합격, 적으면 탈락이다.
                탈락자가 없으면 0 (1점만 걸어도 합격). 합격자가 없거나 탈락선이 상한을 넘으면
                (과목 마일리지 상한 + 1) = 몇 점을 걸어도 불가. 신청자가 없으면 NaN (알 수 없음).
    동점 승률   탈락선과 같은 점수를 걸었을 때 동점 순서에서 그 탈락자를 이길 확률.
                과거 같은 학년·전공 여부 집단들의 '가장 앞선 탈락자 꼬리' 중 학생 꼬리보다 뒤인 것의 비율.
    결측        행렬 안의 NaN. 값이 없거나 알 수 없다는 뜻이다.
"""
import copy
from typing import TYPE_CHECKING

import numpy as np

from ...constants import MAX_PER_COURSE
from ...dataset import Choice, MileageDataset, Student

if TYPE_CHECKING:
    from ...dataset import Course


# ═══════════════════════════ 분반 번호 ═══════════════════════════

DIVISIONS_PER_COURSE = 1000     # 한 학정 번호의 분반 번호(division)는 이 값보다 작아야 한다


def section_id(course_code: int, division: int) -> int:
    """분반 하나를 정수 하나로: 학정 번호 × 1000 + 분반. 예: (12, 3) → 12003."""
    return course_code * DIVISIONS_PER_COURSE + division


# ═══════════════════════════════ 규칙 상수 ═══════════════════════════════

GRADES = np.array([2, 3, 4])    # 집단을 나누는 학년
MIN_GRADE, MAX_GRADE = 2, 4     # 1학년은 2학년, 5학년 이상은 4학년으로 묶는다
MAX_REQUESTED = 6               # 동점 비교에서 신청 과목 수는 6 까지만 반영한다
THRESHOLDS = np.arange(0, MAX_PER_COURSE + 1)   # 탈락선 분포를 재는 점수 k = 0..36 (37칸)
NO_TIE_DATA_RATE = 0.5          # 비교할 과거 탈락자가 하나도 없을 때의 동점 승률


# ═══════════════════════════ 신청 기록 행렬 B_* ═══════════════════════════
# 한 행 = 신청 기록 하나 (Bid)

B_SEMESTER = 0      # 학기 번호
B_COURSE = 1        # 학정 번호
B_SECTION = 2       # 분반 (section_id)
B_GRADE = 3         # 학년 (2·3·4 로 묶은 값)
B_MAJOR = 4         # 전공자면 1
B_REGISTERED = 5    # 합격이면 1
B_MILEAGE = 6       # 건 마일리지                    ← 여기부터 B_EARNED 까지 동점 순서 (앞 열이 우선)
B_REQUESTED = 7     # 신청 과목 수 (6 초과는 6)       ← 여기부터 B_EARNED 까지가 꼬리 (전공자 여부는 집단 안에서 같아 뺐다)
B_GRADUATE = 8      # 졸업·수료 신청이면 1
B_FIRST = 9         # 초수강이면 1
B_COMPLETION = 10   # 총이수학점 / 졸업이수학점
B_EARNED = 11       # 직전학기 이수학점 / 학기당 수강가능학점
N_B = 12
TIE = slice(B_MILEAGE, B_EARNED + 1)    # 동점 순서 열 묶음 (마일리지 + 꼬리)
TAIL = slice(B_REQUESTED, B_EARNED + 1)  # 꼬리 열 묶음 (5열)


def bid_matrix(ds: list[MileageDataset]) -> np.ndarray:
    """모든 학기의 신청 기록 → (신청 기록 수, 12). 열은 B_*."""
    rows = [(d.semester, b.course_code, section_id(b.course_code, b.division),
             min(max(b.grade, MIN_GRADE), MAX_GRADE), b.isInMajor, b.isRegistered, b.mileage,
             min(b.requested, MAX_REQUESTED), b.isGraduate, b.isFirst,
             b.creditCompletionRate, b.earnedBefPerAllowed)
            for d in ds for b in d.bids]
    return np.array(rows, dtype=float).reshape(-1, N_B)


# ═══════════════════════════ 과목 정보 행렬 C_* ═══════════════════════════
# 한 행 = 한 학기에 열린 분반 하나 (Course)

C_SEMESTER = 0          # 학기 번호
C_COURSE = 1            # 학정 번호
C_SECTION = 2           # 분반 (section_id)
C_DEPARTMENT = 3        # 학과
C_CLASSIFICATION = 4    # 이수구분
C_COLLEGE = 5           # 개설대학
C_CREDITS = 6           # 학점
C_TARGET_GRADE = 7      # 대상 학년이 하나면 그 학년, 여러 학년이면 NaN
C_CAPACITY = 8          # 정원
C_MAX_MILEAGE = 9       # 과목 마일리지 상한
C_MAJOR_QUOTA = 10      # 전공자 정원 비율 (%)
C_QUOTA_2 = 11          # 2학년 정원 (0 = 학년 정원 없음). 3학년은 +1, 4학년은 +2 열
N_C = 14


def _course_rows(semester: int, courses: list[Course]) -> list[tuple]:
    return [(semester, c.course_code, section_id(c.course_code, c.division),
             c.departure, c.classification, c.college, c.credits,
             c.targetGrade[0] if len(c.targetGrade) == 1 else np.nan,
             c.capacity, c.maxMileage, c.majorQuotaPercent,
             *(c.gradeQuotas.get(g, 0) for g in GRADES))
            for c in courses]


def course_matrix(ds: list[MileageDataset]) -> np.ndarray:
    """모든 학기의 과목 정보 → (분반 수, 14). 열은 C_*."""
    rows = [r for d in ds for r in _course_rows(d.semester, d.courses)]
    return np.array(rows, dtype=float).reshape(-1, N_C)


# ═══════════════════════════ 과거 집단 결과 행렬 P_* ═══════════════════════════
# 한 행 = 집단 하나. 신청 기록이 있는 분반마다 6행 (학년 2·3·4 × 전공 여부 0·1)

P_SEMESTER = 0              # 학기 번호
P_COURSE = 1                # 학정 번호
P_SECTION = 2               # 분반
P_GRADE = 3                 # 학년
P_MAJOR = 4                 # 전공자 집단이면 1
P_DEPARTMENT = 5            # 그 학기 개설 학과. 과목 정보가 없으면 NaN
P_APPLICANTS = 6            # 이 집단 신청자 수
P_ACCEPTED = 7              # 이 집단 합격자 수
P_SECTION_APPLICANTS = 8    # 분반 전체 신청자 수 (학년·전공 무관)
P_CAPACITY = 9              # 정원. 과목 정보가 없으면 NaN
P_MAX_MILEAGE = 10          # 마일리지 상한. 과목 정보가 없으면 36
P_CUT = 11                  # 탈락선. 신청자가 없으면 NaN
P_BEST_TAIL = slice(12, 17)  # 가장 앞선 탈락자의 꼬리 (신청 과목 수, 졸업 신청, 초수강, 총이수 비율, 직전학기 비율).
                            # 탈락자가 없으면 NaN
N_P = 17


def past_groups(history: list[MileageDataset]) -> np.ndarray:
    """과거 학기들 → 집단별 결과 (집단 수, 17). 열은 P_*. 같은 history 면 저장한 결과를 돌려준다."""
    return _cached("past_groups", history, _past_groups)


def _past_groups(history: list[MileageDataset]) -> np.ndarray:
    bids = bid_matrix(history)
    courses = course_matrix(history)

    # 신청 기록이 있는 (학기, 분반) 마다 6개 집단을 만든다
    sections, section_of_bid = _groups(bids[:, [B_SEMESTER, B_SECTION]])
    n = len(sections)
    out = np.full((n * 6, N_P), np.nan)
    out[:, P_SEMESTER] = np.repeat(sections[:, 0], 6)
    out[:, P_SECTION] = np.repeat(sections[:, 1], 6)
    out[:, P_GRADE] = np.tile(np.repeat(GRADES, 2), n)
    out[:, P_MAJOR] = np.tile([0, 1], 3 * n)
    course_of_section = np.zeros(n)
    course_of_section[section_of_bid] = bids[:, B_COURSE]
    out[:, P_COURSE] = np.repeat(course_of_section, 6)

    # 신청 기록마다 속한 집단 번호 = 분반 번호 × 6 + 학년 자리 × 2 + 전공 여부
    group = section_of_bid * 6 + (bids[:, B_GRADE].astype(int) - MIN_GRADE) * 2 + bids[:, B_MAJOR].astype(int)
    out[:, P_APPLICANTS] = np.bincount(group, minlength=n * 6)
    out[:, P_ACCEPTED] = np.bincount(group, weights=bids[:, B_REGISTERED], minlength=n * 6)
    out[:, P_SECTION_APPLICANTS] = np.repeat(np.bincount(section_of_bid, minlength=n), 6)

    # 과목 정보 (없으면 상한 36, 정원·학과 NaN)
    found = index_of(courses[:, [C_SEMESTER, C_SECTION]], out[:, [P_SEMESTER, P_SECTION]])
    has = found >= 0
    out[:, P_MAX_MILEAGE] = MAX_PER_COURSE
    out[has, P_MAX_MILEAGE] = courses[found[has], C_MAX_MILEAGE]
    out[has, P_CAPACITY] = courses[found[has], C_CAPACITY]
    out[has, P_DEPARTMENT] = courses[found[has], C_DEPARTMENT]

    out[:, P_CUT], out[:, P_BEST_TAIL] = _cut(bids, group, out)
    return out


def _cut(bids: np.ndarray, group: np.ndarray, groups: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """집단마다 (탈락선 (집단 수,), 가장 앞선 탈락자의 꼬리 (집단 수, 5)).

    탈락선 규칙은 파일 맨 위 '탈락선' 참고.
    """
    n = len(groups)
    max_mileage = groups[:, P_MAX_MILEAGE]
    applicants, accepted = groups[:, P_APPLICANTS], groups[:, P_ACCEPTED]

    # 집단마다 동점 순서상 가장 앞선 탈락자. lexsort 는 마지막 키가 가장 우선이다
    rejected = bids[:, B_REGISTERED] == 0
    tie, owner = bids[rejected][:, TIE], group[rejected]
    order = np.lexsort((*tie[:, ::-1].T, owner))
    best = np.full((n, tie.shape[1]), np.nan)
    if len(order):
        sorted_owner = owner[order]
        last = np.r_[np.flatnonzero(np.diff(sorted_owner)), len(order) - 1]
        best[sorted_owner[last]] = tie[order[last]]

    cut = np.minimum(best[:, 0], max_mileage + 1)                     # 상한을 넘는 탈락선은 불가와 같다
    cut = np.where(applicants == accepted, 0.0,                       # 탈락자 없음
                   np.where(accepted == 0, max_mileage + 1, cut))     # 합격자 없음 → 불가
    return np.where(applicants == 0, np.nan, cut), best[:, 1:]


# ═══════════════════════════ 동점 승률 ═══════════════════════════
# 꼬리(tail) = (신청 과목 수(6 까지), 졸업 신청, 초수강, 총이수 비율, 직전학기 비율). 앞 항목이 우선이다.

_TAIL_SCALE = 1000.0    # 정수 세 항목 묶음 × 1000 + 총이수 비율. 총이수 비율이 1000 미만이라 순서가 보존된다
_RANK_SCALE = 100.0     # 순위 × 100 + 직전학기 비율. 직전학기 비율이 0 이상 99.5 미만이라 순서가 보존된다


def _tail_key(tails: np.ndarray) -> np.ndarray:
    """꼬리 앞 네 항목을 순서가 보존되는 실수 하나로: (신청 과목 수 × 4 + 졸업 × 2 + 초수강) × 1000 + 총이수 비율."""
    return (tails[:, 0] * 4 + tails[:, 1] * 2 + tails[:, 2]) * _TAIL_SCALE + tails[:, 3]


def _tie_table(best_tails: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """비교 대상 꼬리들 (n, 5) → 빠른 비교용 정렬표 (앞 네 항목 키의 고유값, 정렬된 결합 키)."""
    key = _tail_key(best_tails)
    unique_keys, rank = np.unique(key, return_inverse=True)
    return unique_keys, np.sort(rank.ravel() * _RANK_SCALE + best_tails[:, 4])


def _count_behind(table: tuple[np.ndarray, np.ndarray], tails: np.ndarray) -> np.ndarray:
    """tails 의 각 꼬리보다 동점 순서상 뒤인(엄격히 작은) 표 안의 꼬리 수 (len(tails),). 완전히 같으면 진다."""
    unique_keys, combined = table
    if len(unique_keys) == 0:
        return np.zeros(len(tails))
    key = _tail_key(tails)
    pos = np.searchsorted(unique_keys, key)
    exact = unique_keys[np.minimum(pos, len(unique_keys) - 1)] == key
    # 앞 네 항목이 같은 표 꼬리가 있으면 그 안에서 직전학기 비율로 가르고, 없으면 앞 네 항목이 더 작은 것만 센다
    query = np.where(exact, pos * _RANK_SCALE + tails[:, 4], pos * _RANK_SCALE - 0.5)
    return np.searchsorted(combined, query, side="left").astype(float)


def _tie_tables(history: list[MileageDataset]) -> dict:
    """학년·전공 여부마다 '가장 앞선 탈락자 꼬리' 정렬표. 키 (학년, 전공 여부) 와 전체(None).

    합격자와 탈락자가 모두 있는 집단만 쓴다 (동점으로 승부가 갈릴 수 있었던 집단).
    """
    past = past_groups(history)
    contested = past[(past[:, P_ACCEPTED] > 0) & (past[:, P_APPLICANTS] > past[:, P_ACCEPTED])]
    tables = {None: _tie_table(contested[:, P_BEST_TAIL])}
    for grade in GRADES:
        for major in (0, 1):
            rows = contested[(contested[:, P_GRADE] == grade) & (contested[:, P_MAJOR] == major)]
            tables[(grade, major)] = _tie_table(rows[:, P_BEST_TAIL])
    return tables


def tie_win_rates(history: list[MileageDataset], grade: np.ndarray, major: np.ndarray,
                  tails: np.ndarray) -> np.ndarray:
    """동점 승률 (n,). grade, major (n,) 와 tails (n, 5) 는 같은 행 순서.

    과거 같은 학년·전공 여부 집단들의 가장 앞선 탈락자 꼬리 중 이 꼬리보다 뒤인 것의 비율.
    그 학년·전공 여부 기록이 없으면 전체로, 전체도 없으면 NO_TIE_DATA_RATE.
    """
    tables = _cached("tie_tables", history, _tie_tables)
    out = np.full(len(tails), np.nan)
    for profile, table in tables.items():
        if profile is None or len(table[1]) == 0:
            continue
        rows = (grade == profile[0]) & (major == profile[1])
        out[rows] = _count_behind(table, tails[rows]) / len(table[1])
    missing = np.isnan(out)                     # 그 학년·전공 여부 기록이 없는 행
    if missing.any():
        everyone = tables[None]
        out[missing] = (_count_behind(everyone, tails[missing]) / len(everyone[1]) if len(everyone[1])
                        else NO_TIE_DATA_RATE)
    return out


def student_tie_win_rates(student: Student, history: list[MileageDataset]) -> np.ndarray:
    """student.choices 순서대로 동점 승률 (과목 수,). 초수강 여부와 전공 여부는 과목마다 다르다."""
    grade = min(max(student.grade, MIN_GRADE), MAX_GRADE)
    tails = np.array([(min(student.requested, MAX_REQUESTED), student.isGraduate, c.isFirst,
                       student.creditCompletionRate, student.earnedBefPerAllowed)
                      for c in student.choices], dtype=float).reshape(-1, 5)
    major = np.array([c.isInMajor for c in student.choices], dtype=float)
    return tie_win_rates(history, np.full(len(major), grade, dtype=float), major, tails)


def win_curves(cut_cdf: np.ndarray, tie_win: np.ndarray) -> np.ndarray:
    """탈락선 분포 (n, 37) + 동점 승률 (n,) → 합격 확률 곡선 (n, 36).

    m 마일리지 합격 확률 = (1 − q) × P(탈락선 ≤ m − 1) + q × P(탈락선 ≤ m),  m = 1..36.
    """
    q = np.asarray(tie_win, float)[:, None]
    return (1 - q) * cut_cdf[:, :-1] + q * cut_cdf[:, 1:]


# ═══════════════════════════ 특성 행렬 F_* ═══════════════════════════
# 한 행 = 대상 학기의 분반 하나 × 학년 × 전공 여부. 대상 학기보다 앞선 학기 정보만 쓴다.

# 식별 열 (Dataset 의 정수 식별자, 분반은 section_id)
F_SEMESTER = 0                  # 대상 학기 번호
F_COURSE = 1                    # 학정 번호
F_SECTION = 2                   # 분반
F_DEPARTMENT = 3                # 학과
F_CLASSIFICATION = 4            # 이수구분
F_COLLEGE = 5                   # 개설대학
# 대상 학기 과목 정보
F_GRADE = 6                     # 학생 학년 (2·3·4)
F_MAJOR = 7                     # 그 과목 전공자면 1
F_SPRING = 8                    # 학기 번호 % 2
F_CAPACITY = 9                  # 정원
F_MAX_MILEAGE = 10              # 과목 마일리지 상한
F_MAJOR_QUOTA = 11              # 전공자 정원 비율 (%)
F_GRADE_QUOTA = 12              # 이 학년의 학년별 정원 (0 = 없음)
F_GRADE_QUOTA_SHARE = 13        # 학년별 정원 ÷ 정원
F_CREDITS = 14                  # 학점
F_TARGET_GRADE = 15             # 대상 학년이 하나면 그 학년, 아니면 NaN
F_DIVISIONS = 16                # 대상 학기에 같은 학정 번호로 열린 분반 수
# 과거: 같은 분반·학년·전공 여부 (기록이 없으면 NaN)
F_PAST_COUNT = 17               # 기록이 있는 학기 수
F_LAST_CUT = 18                 # 가장 최근 탈락선
F_MEAN_CUT = 19                 # 탈락선 평균
F_MAX_CUT = 20                  # 탈락선 최댓값
F_LAST_CUT_SAME_SEASON = 21     # 학기 번호 % 2 가 같은 학기 중 가장 최근 탈락선
F_LAST_APPLICANTS = 22          # 가장 최근 신청자 수
F_NO_SEAT_RATE = 23             # 불가(탈락선 > 상한)였던 학기 비율
# 과거: 같은 분반 전체 (학년·전공 무관)
F_LAST_DEMAND = 24              # 가장 최근 (분반 신청자 수 ÷ 정원)
F_MEAN_DEMAND = 25              # (분반 신청자 수 ÷ 정원) 평균
F_UNDERSUBSCRIBED = 26          # 신청자 수가 정원 이하였던 학기 비율
# 과거: 같은 학정 번호(모든 분반) / 같은 학과, 같은 학년·전공 여부
F_COURSE_MEAN_CUT = 27          # 같은 학정 번호 탈락선 평균
F_COURSE_COUNT = 28             # 같은 학정 번호 기록 수
F_DEPT_MEAN_CUT = 29            # 같은 학과 탈락선 평균
F_DEPT_COMPETITIVE = 30         # 같은 학과에서 탈락자가 있었던(탈락선 ≥ 1) 비율
N_F = 31

# GBM 입력 열: 숫자 열(F_GRADE..F_DEPT_COMPETITIVE) 다음에 범주 열 셋
GBM_COLUMNS = np.r_[F_GRADE:N_F, F_CLASSIFICATION, F_COLLEGE, F_DEPARTMENT]
GBM_CATEGORICAL = np.arange(N_F - F_GRADE, len(GBM_COLUMNS))     # GBM 입력에서 범주 열의 위치


def training_set(history: list[MileageDataset]) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """학습용 (특성 (n, 31), 탈락선 (n,), 신청자 수 (n,)). 같은 history 면 저장한 결과를 돌려준다.

    history 의 각 학기를 대상 학기로 삼고, 그보다 앞선 학기만으로 과거 특성을 만든다.
    신청자가 있었던 행만 남긴다.
    """
    return _cached("training_set", history, _training_set)


def _training_set(history: list[MileageDataset]) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    past = past_groups(history)
    courses = course_matrix(history)
    features, cut, applicants = [np.zeros((0, N_F))], [np.zeros(0)], [np.zeros(0)]
    for semester in np.unique(courses[:, C_SEMESTER]):
        rows, grade, major, divisions = _expand(courses[courses[:, C_SEMESTER] == semester])
        f = _features(semester, rows, grade, major, divisions, past[past[:, P_SEMESTER] < semester])
        # 정답: 대상 학기 같은 집단의 탈락선과 신청자 수
        here = past[past[:, P_SEMESTER] == semester]
        keys, query = here[:, [P_SECTION, P_GRADE, P_MAJOR]], f[:, [F_SECTION, F_GRADE, F_MAJOR]]
        n_applicants = _attach(keys, here[:, P_APPLICANTS], query)
        keep = n_applicants > 0
        features.append(f[keep])
        cut.append(_attach(keys, here[:, P_CUT], query)[keep])
        applicants.append(n_applicants[keep])
    return np.vstack(features), np.concatenate(cut), np.concatenate(applicants)


def query_features(student: Student, upcoming: list[Course], history: list[MileageDataset]) -> np.ndarray:
    """예측용 특성 (len(student.choices), 31). student.choices 순서대로 한 행씩.

    대상 학기 전체 특성 표(upcoming_table)에서 학생이 고른 행만 골라 온다.
    upcoming 에 없는 과목을 고르면 KeyError.
    """
    table = upcoming_table(upcoming, history)
    grade = min(max(student.grade, MIN_GRADE), MAX_GRADE)
    chosen = np.array([(section_id(c.course_code, c.division), grade, c.isInMajor)
                       for c in student.choices], dtype=float).reshape(-1, 3)
    found = index_of(table[:, [F_SECTION, F_GRADE, F_MAJOR]], chosen)
    if (found < 0).any():
        raise KeyError("upcoming 에 없는 과목을 골랐다")
    return table[found]


def upcoming_table(upcoming: list[Course], history: list[MileageDataset]) -> np.ndarray:
    """대상 학기 전체 특성 표 (upcoming 분반 수 × 6, 31). 행 = 분반 × 학년(2·3·4) × 전공 여부(0·1).

    같은 upcoming·history 면 저장한 결과를 돌려준다. 그래서 학생이 여럿이거나 Ensemble 이
    구성 모델마다 predict 를 불러도 표는 한 번만 만든다.
    upcoming 에는 학기 번호가 없으므로 대상 학기 번호 = history 의 가장 최근 학기 번호 + 1 로 둔다.
    """
    def build(_):
        semester = max(d.semester for d in history) + 1 if history else 1
        courses = np.array(_course_rows(semester, upcoming), dtype=float).reshape(-1, N_C)
        rows, grade, major, divisions = _expand(courses)
        return _features(semester, rows, grade, major, divisions, past_groups(history))

    # 저장 키 = upcoming 의 Course 객체들 + history 의 MileageDataset 객체들
    return _cached("upcoming_table", [*upcoming, *history], build)


def _expand(courses: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """과목 행마다 6행(학년 2·3·4 × 전공 여부 0·1)으로 늘린다. (과목 행, 학년, 전공 여부, 분반 수)."""
    n = len(courses)
    _, course_of_row, counts = np.unique(courses[:, C_COURSE], return_inverse=True, return_counts=True)
    return (np.repeat(courses, 6, axis=0), np.tile(np.repeat(GRADES, 2), n).astype(float),
            np.tile([0.0, 1.0], 3 * n), np.repeat(counts[course_of_row.ravel()], 6).astype(float))


def _features(semester, courses, grade, major, divisions, past) -> np.ndarray:
    """대상 학기 과목 행(courses, 학년·전공 여부와 같은 행 순서) + 과거 집단(past) → 특성 행렬."""
    n = len(courses)
    f = np.full((n, N_F), np.nan)
    f[:, F_SEMESTER] = semester
    f[:, [F_COURSE, F_SECTION, F_DEPARTMENT, F_CLASSIFICATION, F_COLLEGE]] = \
        courses[:, [C_COURSE, C_SECTION, C_DEPARTMENT, C_CLASSIFICATION, C_COLLEGE]]
    f[:, F_GRADE], f[:, F_MAJOR], f[:, F_SPRING] = grade, major, semester % 2
    f[:, F_CAPACITY] = courses[:, C_CAPACITY]
    f[:, F_MAX_MILEAGE] = courses[:, C_MAX_MILEAGE]
    f[:, F_MAJOR_QUOTA] = courses[:, C_MAJOR_QUOTA]
    quota = courses[np.arange(n), C_QUOTA_2 + grade.astype(int) - MIN_GRADE]
    f[:, F_GRADE_QUOTA] = quota
    f[:, F_GRADE_QUOTA_SHARE] = quota / np.maximum(courses[:, C_CAPACITY], 1)
    f[:, F_CREDITS] = courses[:, C_CREDITS]
    f[:, F_TARGET_GRADE] = courses[:, C_TARGET_GRADE]
    f[:, F_DIVISIONS] = divisions

    observed = past[past[:, P_APPLICANTS] > 0]      # 신청자가 있어 탈락선을 아는 집단
    cut, semesters = observed[:, P_CUT], observed[:, P_SEMESTER]
    profile = [P_GRADE, P_MAJOR]

    # 같은 분반·학년·전공 여부
    keys = observed[:, [P_SECTION, *profile]]
    query = f[:, [F_SECTION, F_GRADE, F_MAJOR]]
    table, inv = _groups(keys)
    g = len(table)
    max_cut = np.full(g, -np.inf)
    np.maximum.at(max_cut, inv, cut)
    f[:, F_PAST_COUNT] = _attach(table, np.bincount(inv, minlength=g), query)
    f[:, F_LAST_CUT] = _attach(table, _latest(inv, g, semesters, cut), query)
    f[:, F_MEAN_CUT] = _attach(table, _mean(inv, g, cut), query)
    f[:, F_MAX_CUT] = _attach(table, max_cut, query)
    f[:, F_LAST_APPLICANTS] = _attach(table, _latest(inv, g, semesters, observed[:, P_APPLICANTS]), query)
    f[:, F_NO_SEAT_RATE] = _attach(table, _mean(inv, g, cut > observed[:, P_MAX_MILEAGE]), query)

    season = semesters % 2 == semester % 2
    table, inv = _groups(keys[season])
    f[:, F_LAST_CUT_SAME_SEASON] = _attach(
        table, _latest(inv, len(table), semesters[season], cut[season]), query)

    # 같은 분반 전체: (학기, 분반) 마다 한 번씩만 센다 (학년 2·비전공 행이 분반마다 하나씩 있다)
    once = past[(past[:, P_GRADE] == MIN_GRADE) & (past[:, P_MAJOR] == 0)]
    demand = once[:, P_SECTION_APPLICANTS] / np.maximum(once[:, P_CAPACITY], 1)   # 정원이 없으면 NaN
    known = ~np.isnan(demand)
    table, inv = _groups(once[:, [P_SECTION]])
    g = len(table)
    query = f[:, [F_SECTION]]
    f[:, F_LAST_DEMAND] = _attach(table, _latest(inv[known], g, once[known, P_SEMESTER], demand[known]), query)
    f[:, F_MEAN_DEMAND] = _attach(table, _mean(inv[known], g, demand[known]), query)
    f[:, F_UNDERSUBSCRIBED] = _attach(table, _mean(inv, g, demand <= 1), query)

    # 같은 학정 번호 (모든 분반)
    table, inv = _groups(observed[:, [P_COURSE, *profile]])
    query = f[:, [F_COURSE, F_GRADE, F_MAJOR]]
    f[:, F_COURSE_MEAN_CUT] = _attach(table, _mean(inv, len(table), cut), query)
    f[:, F_COURSE_COUNT] = _attach(table, np.bincount(inv, minlength=len(table)), query)

    # 같은 학과 (학과를 모르는 집단은 뺀다)
    has_department = ~np.isnan(observed[:, P_DEPARTMENT])
    table, inv = _groups(observed[has_department][:, [P_DEPARTMENT, *profile]])
    query = f[:, [F_DEPARTMENT, F_GRADE, F_MAJOR]]
    f[:, F_DEPT_MEAN_CUT] = _attach(table, _mean(inv, len(table), cut[has_department]), query)
    f[:, F_DEPT_COMPETITIVE] = _attach(table, _mean(inv, len(table), cut[has_department] >= 1), query)
    return f


# ═══════════════════════════ 학기 순 교차 예측 ═══════════════════════════
# 보정·비중 학습은 모델이 처음 보는 학기의 예측으로 배워야 한다. 학습에 쓴 학기로 배우면
# 모델이 실제보다 잘 맞는 것처럼 보여 보정이 거꾸로 된다.

MIN_PAST = 2            # 교차 예측에서 학습에 쓸 최소 과거 학기 수
_FULL_BUDGET = 72       # 탈락선 분포만 쓰므로 학생 값은 결과와 무관하다. Student 를 만들려고 넣는 값


def semester_groups(target: MileageDataset, history: list[MileageDataset]) -> np.ndarray:
    """target 학기의 평가 대상 집단 (P_* 행). 신청자가 있고 target.courses 에 있는 집단만."""
    groups = past_groups([*history, target])
    groups = groups[(groups[:, P_SEMESTER] == target.semester) & (groups[:, P_APPLICANTS] > 0)]
    offered = np.array([[section_id(c.course_code, c.division)] for c in target.courses], dtype=float)
    return groups[index_of(offered.reshape(-1, 1), groups[:, [P_SECTION]]) >= 0]


def group_cut_cdf(model, groups: np.ndarray, upcoming: list[Course],
                  history: list[MileageDataset]) -> np.ndarray:
    """집단(P_* 행)마다 model 이 예측한 탈락선 분포 (집단 수, 37).

    학년마다 그 학년 집단을 모두 고른 학생 한 명으로 예측한다. 탈락선 분포는 학생과 무관하므로 기준 학생을 쓴다.
    model 은 cut_cdf(student, upcoming, history) 를 가진 학습된 곡선 모델.
    """
    cdf = np.zeros((len(groups), len(THRESHOLDS)))
    for grade in GRADES:
        rows = np.flatnonzero(groups[:, P_GRADE] == grade)
        if len(rows) == 0:
            continue
        sections = groups[rows, P_SECTION].astype(int)
        choices = [Choice(course_code=int(s // DIVISIONS_PER_COURSE), division=int(s % DIVISIONS_PER_COURSE),
                          isInMajor=bool(m), weight=1.0, isFirst=True)
                   for s, m in zip(sections, groups[rows, P_MAJOR])]
        cdf[rows] = model.cut_cdf(Student.standard(int(grade), _FULL_BUDGET, choices), upcoming, history)
    return cdf


def bidder_win(cut_cdf: np.ndarray, groups: np.ndarray, target: MileageDataset,
               history: list[MileageDataset]) -> tuple[np.ndarray, np.ndarray]:
    """target 학기 실제 신청자마다 (예측 합격 확률 (n,), 실제 합격 여부 (n,)). groups 에 없는 집단의 신청자는 뺀다.

    예측 합격 확률 = (1 − q) × P(탈락선 ≤ m − 1) + q × P(탈락선 ≤ m). m 은 그 사람이 건 점수,
    q 는 그 사람의 동점 조건으로 구한 동점 승률 (history 기준). 상한을 넘는 점수는 상한으로 본다
    (Distributor.cap_curves 와 같다).
    """
    bids = bid_matrix([target])
    row = index_of(groups[:, [P_SECTION, P_GRADE, P_MAJOR]], bids[:, [B_SECTION, B_GRADE, B_MAJOR]])
    bids, row = bids[row >= 0], row[row >= 0]
    q = tie_win_rates(history, bids[:, B_GRADE], bids[:, B_MAJOR], bids[:, TAIL])
    m = np.minimum(np.clip(bids[:, B_MILEAGE], 1, MAX_PER_COURSE), groups[row, P_MAX_MILEAGE]).astype(int)
    return (1 - q) * cut_cdf[row, m - 1] + q * cut_cdf[row, m], bids[:, B_REGISTERED]


def semester_cut_cdf(model, target: MileageDataset, history: list[MileageDataset]) -> tuple[np.ndarray, np.ndarray]:
    """target 학기 평가 대상 집단마다 (model 이 history 만 보고 예측한 탈락선 분포 (n, 37), 실제 탈락선 (n,))."""
    groups = semester_groups(target, history)
    return group_cut_cdf(model, groups, target.courses, history), groups[:, P_CUT]


def _folds(model, history: list[MileageDataset], min_past: int):
    """학기 순 교차 예측의 각 단계: (s 보다 앞선 학기로 학습한 model 복사본, 학기 s, s 보다 앞선 학기들)."""
    ordered = sorted(history, key=lambda d: d.semester)
    for i in range(min_past, len(ordered)):
        yield copy.deepcopy(model).fit(ordered[:i]), ordered[i], ordered[:i]


def rolling_cut_cdf(model, history: list[MileageDataset],
                    min_past: int = MIN_PAST) -> tuple[np.ndarray, np.ndarray]:
    """학기 순 교차 예측. (예측 탈락선 분포 (n, 37), 실제 탈락선 (n,)).

    history 를 학기 순으로 놓고, min_past 번째 학기부터 학기 s 마다 model 의 복사본을 s 보다 앞선 학기로 학습해
    s 를 예측한다. model 자체는 학습하지 않는다. 예측할 학기가 없으면 빈 행렬.
    """
    cdfs, cuts = [np.zeros((0, len(THRESHOLDS)))], [np.zeros(0)]
    for fold, target, past in _folds(model, history, min_past):
        cdf, cut = semester_cut_cdf(fold, target, past)
        cdfs.append(cdf)
        cuts.append(cut)
    return np.vstack(cdfs), np.concatenate(cuts)


def rolling_bidder_win(model, history: list[MileageDataset],
                       min_past: int = MIN_PAST) -> tuple[np.ndarray, np.ndarray]:
    """학기 순 교차 예측을 실제 신청자 단위로. (예측 합격 확률 (n,), 실제 합격 여부 (n,)).

    rolling_cut_cdf 와 같은 방식으로 학기 s 를 예측하고, s 의 실제 신청자마다 bidder_win 을 계산해 모은다.
    """
    probs, outcomes = [np.zeros(0)], [np.zeros(0)]
    for fold, target, past in _folds(model, history, min_past):
        groups = semester_groups(target, past)
        p, y = bidder_win(group_cut_cdf(fold, groups, target.courses, past), groups, target, past)
        probs.append(p)
        outcomes.append(y)
    return np.concatenate(probs), np.concatenate(outcomes)


# ═══════════════════════════ 일반 행렬 도구 ═══════════════════════════

def ecdf(values, weights=None) -> np.ndarray:
    """탈락선 k = 0..36 각각에 대해 'values 중 k 이하인 것의 (가중) 비율'. 길이 37."""
    v = np.asarray(values, float)
    w = np.ones_like(v) if weights is None else np.asarray(weights, float)
    return (w[None, :] * (v[None, :] <= THRESHOLDS[:, None])).sum(1) / w.sum()


def index_of(table: np.ndarray, query: np.ndarray) -> np.ndarray:
    """query 의 각 행과 같은 table 행의 번호. 없으면 -1. 두 행렬은 같은 순서의 0 이상 정수 열."""
    if len(table) == 0 or len(query) == 0:
        return np.full(len(query), -1)
    table, query = table.astype(np.int64), query.astype(np.int64)
    dims = np.maximum(table.max(0), query.max(0)) + 1
    t, q = np.ravel_multi_index(table.T, dims), np.ravel_multi_index(query.T, dims)
    order = np.argsort(t, kind="stable")
    pos = np.minimum(np.searchsorted(t, q, sorter=order), len(t) - 1)
    return np.where(t[order[pos]] == q, order[pos], -1)


def _groups(keys: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """keys (n, k) → (서로 다른 키 (g, k), 각 행의 키 번호 (n,))."""
    if len(keys) == 0:
        return keys, np.zeros(0, dtype=int)
    table, inv = np.unique(keys, axis=0, return_inverse=True)
    return table, inv.ravel()


def _attach(table: np.ndarray, values: np.ndarray, query: np.ndarray) -> np.ndarray:
    """query 의 각 행에 table 에서 같은 키의 값을 붙인다. 없으면 NaN."""
    found = index_of(table, query)
    out = np.full(len(query), np.nan)
    out[found >= 0] = np.asarray(values, float)[found[found >= 0]]
    return out


def _mean(inv: np.ndarray, g: int, values) -> np.ndarray:
    """키 번호별 평균 (g,). 값이 하나도 없는 키는 NaN."""
    count = np.bincount(inv, minlength=g)
    total = np.bincount(inv, weights=np.asarray(values, float), minlength=g)
    return np.divide(total, count, out=np.full(g, np.nan), where=count > 0)


def _latest(inv: np.ndarray, g: int, semesters: np.ndarray, values: np.ndarray) -> np.ndarray:
    """키 번호별로 학기가 가장 늦은 행의 값 (g,). 행이 없는 키는 NaN."""
    out = np.full(g, np.nan)
    if len(inv):
        order = np.lexsort((semesters, inv))
        sorted_inv = inv[order]
        last = np.r_[np.flatnonzero(np.diff(sorted_inv)), len(order) - 1]
        out[sorted_inv[last]] = values[order[last]]
    return out


# ═══════════════════════════ 저장 (캐시) ═══════════════════════════
# 같은 입력(같은 MileageDataset·Course 객체들의 같은 순서)이면 다시 계산하지 않는다.
# 조건: MileageDataset, Course 를 만든 뒤 내용을 고치지 않는다.

_CACHE: dict[tuple, tuple[list, object]] = {}
_CACHE_SIZE = 8     # 최근 결과 몇 개까지 저장할지


def _cached(name: str, ds: list[MileageDataset], build):
    key = (name, tuple(id(d) for d in ds))
    hit = _CACHE.get(key)
    if hit is not None and all(a is b for a, b in zip(hit[0], ds)):
        return hit[1]
    result = build(ds)
    _CACHE[key] = (list(ds), result)        # ds 를 같이 붙잡아 두어 id 가 다른 객체에 재사용되지 않게 한다
    if len(_CACHE) > _CACHE_SIZE:
        del _CACHE[next(iter(_CACHE))]      # 가장 오래된 것부터 버린다
    return result
