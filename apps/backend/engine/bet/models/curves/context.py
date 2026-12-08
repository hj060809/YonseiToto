"""Context: 분반 맥락을 쓰는 탈락선 분포 + 학습한 동점 승률 q(k) 곡선 모델.

근거 (analysis/results/target, analysis/results/tie)
    1. 동점 승률을 규칙(과거 가장 앞선 탈락자 꼬리와 비교)이 아니라 '탈락선과 같은 점수를 건 신청자가 붙었나'를
       직접 학습하면 Brier 0.229 → 0.188. 같은 꼬리라도 탈락선 값 k, 상한 동점 여부, 정원 구조, 과목 신청자 구성에
       따라 승률이 다르다. 그래서 q 는 학생 하나에 하나가 아니라 점수 k 마다 다르다: q(k).
    2. 분반 번호의 32% 는 교수가 바뀌고, 교수가 바뀌면 탈락선 변화가 크다. 정원이 바뀌면 탈락선이 ±3 점 움직인다.
       이 정보를 탈락선 특성에 더하면 경쟁 여부 AUC 0.786 → 0.812.

구조
    탈락선 분포 G     cut_model.cut_cdf (기본: EmpBayes + ContextOrdinalGBM + Structural 같은 비중)
    동점 승률 q(k)    TieGBM. 입력 = 학생 꼬리·학년·전공 + k + 분반 맥락 + 과목 과거 신청자 구성
    합격 확률          P(m) = P(탈락선 < m) + P(탈락선 = m) × q(m) = G[m−1] + (G[m] − G[m−1]) × q(m)

입출력은 다른 곡선 모델과 같다. predict → (len(student.choices), 36), cut_cdf → (len(student.choices), 37).
Course.professors 가 비어 있으면 교수 특성은 결측으로 다루고 나머지로 예측한다.
"""
from typing import TYPE_CHECKING

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier

from ...distributor import CurveModel
from ._common import (B_COURSE, B_GRADE, B_MAJOR, B_MILEAGE, B_REGISTERED, B_SECTION, B_SEMESTER, C_CAPACITY,
                      C_CLASSIFICATION, C_CREDITS, C_MAJOR_QUOTA, C_MAX_MILEAGE, C_QUOTA_2, C_SECTION, C_SEMESTER,
                      C_TARGET_GRADE, F_CAPACITY, F_COURSE, F_GRADE, F_GRADE_QUOTA, F_MAJOR, F_SECTION, F_SEMESTER,
                      GBM_CATEGORICAL, GBM_COLUMNS, MAX_GRADE, MAX_REQUESTED, MIN_GRADE, P_APPLICANTS, P_COURSE,
                      P_CUT, P_GRADE, P_MAJOR, P_MAX_MILEAGE, P_SECTION, P_SECTION_APPLICANTS, P_SEMESTER, TAIL,
                      THRESHOLDS, _cached, _course_rows, bid_matrix, course_matrix, index_of, past_groups,
                      section_id, training_set, upcoming_table)
from .emp_bayes import EmpBayes
from .ensemble import Ensemble
from .ordinal_gbm import TRAIN_THRESHOLDS, OrdinalGBM, _with_threshold
from .structural import Structural

if TYPE_CHECKING:
    from ...dataset import Course, MileageDataset, Student

MILEAGES = np.arange(1, 37)


# ═══════════════════════════ 분반 맥락 특성 (탈락선용) ═══════════════════════════

X_PROF_CHANGED = 0          # 같은 분반 번호의 가장 최근 기록과 교수가 하나도 겹치지 않으면 1 (모르면 NaN)
X_PROF_LAST_CUT = 1         # 같은 학정 번호·같은 교수·학년·전공 여부의 가장 최근 탈락선
X_PROJ_DEMAND = 2           # 같은 분반 가장 최근 신청자 수 ÷ 이번 정원
X_CAP_RATIO = 3             # 이번 정원 ÷ 같은 분반 가장 최근 정원
X_GROUP_PROJ = 4            # 같은 집단 가장 최근 신청자 수 ÷ 이번 자리 수 (학년별 정원, 없으면 정원)
X_COURSE_PROJ = 5           # 학정 번호가 가장 최근 열린 학기의 총 신청자 수 ÷ 이번 학정 번호 총정원
X_COURSE_CAP_RATIO = 6      # 이번 학정 번호 총정원 ÷ 가장 최근 학정 번호 총정원
X_DIVISIONS_RATIO = 7       # 이번 학정 번호 분반 수 ÷ 가장 최근 분반 수
# 강의 시간 (Course.times 가 비어 있으면 NaN)
X_TIME_CHANGED = 8          # 같은 분반 번호의 가장 최근 기록과 강의 시간이 다르면 1
X_TIME_LAST_CUT = 9         # 같은 학정 번호·같은 강의 시간·학년·전공 여부의 가장 최근 탈락선
X_START_PERIOD = 10         # 가장 이른 교시
X_END_PERIOD = 11           # 가장 늦은 교시
X_N_DAYS = 12               # 수업 요일 수
X_DAY_MASK = 13             # 요일 조합 (월=1, 화=2, 수=4, ... 의 합)
N_X = 14
BASE_X = np.arange(0, 8)    # 시간 정보 없이 쓰는 열
TIME_CHANGE_X = np.arange(0, 10)    # 기본 + 시간 변경 여부·같은 시간대 직전 탈락선 (시간대 원값은 뺀다)


def _section_table(history: list["MileageDataset"], upcoming: list["Course"] | None):
    """(학기, 분반) → (학정 번호, 정원, 교수 집합, 강의 시간 집합). 실습 분반이 여럿이면 교수·시간은 합치고 정원은 첫 행."""
    table = {}
    sets = [(d.semester, d.courses) for d in history]
    if upcoming is not None:
        sets.append((max(d.semester for d in history) + 1 if history else 1, upcoming))
    for semester, courses in sets:
        for c in courses:
            key = (semester, section_id(c.course_code, c.division))
            times = frozenset(getattr(c, "times", ()))      # 옛 Course 객체에는 없다
            if key in table:
                code, cap, profs, t = table[key]
                table[key] = (code, cap, profs | frozenset(c.professors), t | times)
            else:
                table[key] = (c.course_code, c.capacity, frozenset(getattr(c, "professors", ())), times)
    return table


def context_features(f: np.ndarray, history: list["MileageDataset"],
                     upcoming: list["Course"] | None = None) -> np.ndarray:
    """특성 행렬 F_* 의 각 행에 분반 맥락 특성 (n, N_X) 을 만든다. 행의 학기보다 앞선 기록만 쓴다.

    f 의 행 학기가 history 안의 학기면 그 학기 과목 정보는 history 에서, 대상 학기면 upcoming 에서 찾는다.
    """
    out = np.full((len(f), N_X), np.nan)
    if len(f) == 0:
        return out
    sections = _section_table(history, upcoming)
    past = past_groups(history)
    # 분반 단위 과거 기록: (학기, 분반) → 신청자 수. 신청이 없던 분반은 0
    sec_applicants = {}
    once = past[(past[:, P_GRADE] == MIN_GRADE) & (past[:, P_MAJOR] == 0)]
    for s, sec, n in once[:, [P_SEMESTER, P_SECTION, P_SECTION_APPLICANTS]]:
        sec_applicants[(int(s), int(sec))] = n

    # 학정 번호 단위: (학기, 학정 번호) → (총정원, 분반 수, 총 신청자 수)
    course_sum = {}
    for (s, sec), (code, cap, _, _) in sections.items():
        total, divs, apps = course_sum.get((s, code), (0, 0, 0))
        course_sum[(s, code)] = (total + cap, divs + 1, apps + sec_applicants.get((s, sec), 0))

    # 교수별 탈락선: (학정 번호, 교수, 학년, 전공) → [(학기, 탈락선)]
    prof_cut = {}
    time_cut = {}           # (학정 번호, 강의 시간 집합, 학년, 전공) → [(학기, 탈락선)]
    observed = past[past[:, P_APPLICANTS] > 0]
    for s, sec, code, g, m, cut in observed[:, [P_SEMESTER, P_SECTION, P_COURSE, P_GRADE, P_MAJOR, P_CUT]]:
        info = sections.get((int(s), int(sec)))
        for p in (info[2] if info else ()):
            prof_cut.setdefault((int(code), p, int(g), int(m)), []).append((s, cut))
        if info and info[3]:
            time_cut.setdefault((int(code), info[3], int(g), int(m)), []).append((s, cut))

    # 집단 단위 과거 신청자 수: (분반, 학년, 전공) → [(학기, 신청자 수)]
    group_apps = {}
    for s, sec, g, m, n in past[:, [P_SEMESTER, P_SECTION, P_GRADE, P_MAJOR, P_APPLICANTS]]:
        group_apps.setdefault((int(sec), int(g), int(m)), []).append((s, n))
    sec_semesters = {}
    for (s, sec) in sections:
        sec_semesters.setdefault(sec, []).append(s)
    course_semesters = {}
    for (s, code) in course_sum:
        course_semesters.setdefault(code, []).append(s)

    def latest(pairs, before):
        """[(학기, 값)] 중 before 보다 앞선 가장 최근 값. 없으면 None."""
        best = None
        for s, v in pairs:
            if s < before and (best is None or s > best[0]):
                best = (s, v)
        return best

    for i, (s, code, sec, g, m, cap, quota) in enumerate(
            f[:, [F_SEMESTER, F_COURSE, F_SECTION, F_GRADE, F_MAJOR, F_CAPACITY, F_GRADE_QUOTA]]):
        s, code, sec, g, m = int(s), int(code), int(sec), int(g), int(m)
        now = sections.get((s, sec))
        profs = now[2] if now else frozenset()
        times = now[3] if now else frozenset()
        if times:
            periods = [p for _, p in times]
            days = {d for d, _ in times}
            out[i, X_START_PERIOD], out[i, X_END_PERIOD] = min(periods), max(periods)
            out[i, X_N_DAYS], out[i, X_DAY_MASK] = len(days), sum(1 << d for d in days)
            found_time = latest(time_cut.get((code, times, g, m), ()), s)
            if found_time is not None:
                out[i, X_TIME_LAST_CUT] = found_time[1]
        # 같은 분반 번호의 가장 최근 학기
        prev = [t for t in sec_semesters.get(sec, ()) if t < s]
        if prev:
            t = max(prev)
            _, last_cap, last_profs, last_times = sections[(t, sec)]
            if profs and last_profs:
                out[i, X_PROF_CHANGED] = float(not (profs & last_profs))
            if times and last_times:
                out[i, X_TIME_CHANGED] = float(times != last_times)
            out[i, X_PROJ_DEMAND] = sec_applicants.get((t, sec), 0) / max(cap, 1)
            out[i, X_CAP_RATIO] = cap / max(last_cap, 1)
        found = [latest(prof_cut.get((code, p, g, m), ()), s) for p in profs]
        found = [x for x in found if x is not None]
        if found:
            out[i, X_PROF_LAST_CUT] = max(found)[1]
        last_group = latest(group_apps.get((sec, g, m), ()), s)
        if last_group is not None:
            seats = quota if quota and quota > 0 else cap
            out[i, X_GROUP_PROJ] = last_group[1] / max(seats, 1)
        now_course = course_sum.get((s, code))
        prev = [t for t in course_semesters.get(code, ()) if t < s]
        if now_course and prev:
            t = max(prev)
            total, divs, apps = course_sum[(t, code)]
            out[i, X_COURSE_PROJ] = apps / max(now_course[0], 1)
            out[i, X_COURSE_CAP_RATIO] = now_course[0] / max(total, 1)
            out[i, X_DIVISIONS_RATIO] = now_course[1] / max(divs, 1)
    return out


def _context_training_set(ds: list["MileageDataset"]):
    def build(_):
        features, cut, applicants = training_set(ds)
        return features, context_features(features, ds), cut, applicants
    return _cached("context_training_set", ds, build)


def _context_query(student: "Student", upcoming: list["Course"], history: list["MileageDataset"]):
    """학생이 고른 과목마다 (특성 F_* 행, 맥락 특성 행). query_features 와 같은 행 고르기."""
    def build(_):
        table = upcoming_table(upcoming, history)
        return table, context_features(table, history, upcoming)
    table, extra = _cached("context_upcoming", [*upcoming, *history], build)
    grade = min(max(student.grade, MIN_GRADE), MAX_GRADE)
    chosen = np.array([(section_id(c.course_code, c.division), grade, c.isInMajor) for c in student.choices],
                      dtype=float).reshape(-1, 3)
    found = index_of(table[:, [F_SECTION, F_GRADE, F_MAJOR]], chosen)
    if (found < 0).any():
        raise KeyError("upcoming 에 없는 과목을 골랐다")
    return table[found], extra[found]


class ContextOrdinalGBM(OrdinalGBM):
    """OrdinalGBM + 분반 맥락 특성(교수 변경, 정원·공급 변화, 강의 시간). '탈락선 ≤ k ?' 를 직접 분류한다.

    use_time: False = 강의 시간 특성을 쓰지 않음 (기본), "change" = 시간 변경 여부와 같은 시간대 직전 탈락선만,
              True = 시간대 원값(교시·요일)까지 전부.
    기본이 False 인 이유: 2025-2·2026-1 평가에서 세 경우의 평균 AUC 가 같았다 (0.7861~0.7862).
    교수가 바뀐 분반의 82% 는 시간도 바뀌어, 시간 신호 대부분을 교수 변경 특성이 이미 잡는다
    (analysis/results/sota/REPORT.md).
    """
    name = "ContextOrdinalGBM"

    def __init__(self, use_time: bool | str = False):
        self.use_time = use_time

    def _columns(self) -> np.ndarray:
        use = getattr(self, "use_time", False)      # 옛 저장 모델은 시간 없음
        return TIME_CHANGE_X if use == "change" else np.arange(N_X) if use else BASE_X

    def fit(self, ds: list["MileageDataset"]) -> "ContextOrdinalGBM":
        features, extra, cut, _ = _context_training_set(ds)
        x = np.column_stack([features[:, GBM_COLUMNS], extra[:, self._columns()]])
        big = np.vstack([_with_threshold(x, k) for k in TRAIN_THRESHOLDS])
        y = np.concatenate([(cut <= k).astype(int) for k in TRAIN_THRESHOLDS])
        monotonic = np.zeros(big.shape[1], dtype=int)
        monotonic[-1] = 1
        self.model = HistGradientBoostingClassifier(
            max_iter=300, learning_rate=0.05, max_leaf_nodes=31, monotonic_cst=monotonic,
            categorical_features=GBM_CATEGORICAL, random_state=0).fit(big, y)
        return self

    def cut_cdf(self, student: "Student", upcoming: list["Course"], history: list["MileageDataset"]) -> np.ndarray:
        rows, extra = _context_query(student, upcoming, history)
        x = np.column_stack([rows[:, GBM_COLUMNS], extra[:, self._columns()]])
        cols = [self.model.predict_proba(_with_threshold(x, k))[:, 1] for k in THRESHOLDS]
        return np.maximum.accumulate(np.column_stack(cols), axis=1)


# ═══════════════════════════ 학습한 동점 승률 q(k) ═══════════════════════════

# 입력 열 순서
T_GRADE, T_MAJOR = 0, 1
T_TAIL = slice(2, 7)        # 신청 과목 수(6 까지), 졸업 신청, 초수강, 총이수 비율, 직전학기 비율
T_K = 7                     # 탈락선 = 건 점수
T_CAP_TIED = 8              # k == 과목 상한
T_COURSE = slice(9, 16)     # 상한, 정원, 학년별 정원 비율, 전공자 정원 비율, 이수구분, 대상 학년, 학점
T_COMPOSITION = slice(16, 22)   # 과목 과거 신청자: 졸업 신청·초수강·6과목 비율, 총이수 비율 평균, 상한을 건 비율, 수
N_T = 22


def _course_context(courses: np.ndarray, grade: np.ndarray) -> np.ndarray:
    """과목 행(C_*) + 학년 → (n, 7): 상한, 정원, 학년별 정원 비율, 전공자 정원 비율, 이수구분, 대상 학년, 학점."""
    cap = np.maximum(courses[:, C_CAPACITY], 1)
    quota = courses[np.arange(len(courses)), C_QUOTA_2 + grade.astype(int) - MIN_GRADE]
    return np.column_stack([courses[:, C_MAX_MILEAGE], courses[:, C_CAPACITY], quota / cap,
                            courses[:, C_MAJOR_QUOTA] / cap, courses[:, C_CLASSIFICATION],
                            courses[:, C_TARGET_GRADE], courses[:, C_CREDITS]])


def _composition(bids: np.ndarray, max_mileage: np.ndarray) -> dict[int, np.ndarray]:
    """학정 번호 → 과거 신청자 구성 (6,). bids 는 B_* 행렬, max_mileage 는 각 행의 과목 상한."""
    out = {}
    if len(bids) == 0:
        return out
    codes = bids[:, B_COURSE].astype(int)
    order = np.argsort(codes, kind="stable")
    codes, b, cap = codes[order], bids[order], max_mileage[order]
    starts = np.r_[0, np.flatnonzero(np.diff(codes)) + 1, len(codes)]
    tail = b[:, TAIL]
    for a, z in zip(starts[:-1], starts[1:]):
        t = tail[a:z]
        out[codes[a]] = np.array([t[:, 1].mean(), t[:, 2].mean(), (t[:, 0] >= MAX_REQUESTED).mean(),
                                  t[:, 3].mean(), (b[a:z, B_MILEAGE] >= cap[a:z]).mean(), z - a])
    return out


def _attach_composition(codes: np.ndarray, table: dict[int, np.ndarray]) -> np.ndarray:
    out = np.full((len(codes), 6), np.nan)
    for i, c in enumerate(codes.astype(int)):
        row = table.get(c)
        if row is not None:
            out[i] = row
    return out


class TieGBM:
    """탈락선과 같은 점수 k 를 건 신청자가 합격할 확률 q(k). 학습은 과거 학기의 실제 동점자로 한다."""

    def __init__(self, max_iter=400, learning_rate=0.05, min_samples_leaf=100, seed=0):
        self.params = dict(max_iter=max_iter, learning_rate=learning_rate, max_leaf_nodes=31,
                           min_samples_leaf=min_samples_leaf, l2_regularization=1.0, random_state=seed)

    def fit(self, ds: list["MileageDataset"]) -> "TieGBM":
        bids, groups, courses = bid_matrix(ds), past_groups(ds), course_matrix(ds)
        row = index_of(groups[:, [P_SEMESTER, P_SECTION, P_GRADE, P_MAJOR]],
                       bids[:, [B_SEMESTER, B_SECTION, B_GRADE, B_MAJOR]])
        cut, cap = groups[row, P_CUT], groups[row, P_MAX_MILEAGE]
        at = (cut >= 1) & (cut <= cap) & (bids[:, B_MILEAGE] == cut)
        course_row = index_of(courses[:, [C_SEMESTER, C_SECTION]], bids[:, [B_SEMESTER, B_SECTION]])
        at &= course_row >= 0

        x = np.full((at.sum(), N_T), np.nan)
        b = bids[at]
        x[:, T_GRADE], x[:, T_MAJOR], x[:, T_TAIL] = b[:, B_GRADE], b[:, B_MAJOR], b[:, TAIL]
        x[:, T_K] = cut[at]
        x[:, T_CAP_TIED] = cut[at] == cap[at]
        x[:, T_COURSE] = _course_context(courses[course_row[at]], b[:, B_GRADE])
        # 과목 신청자 구성은 그 학기보다 앞선 학기로만 만든다
        for s in np.unique(b[:, B_SEMESTER]):
            rows = b[:, B_SEMESTER] == s
            before = bids[:, B_SEMESTER] < s
            table = _composition(bids[before], cap[before])
            x[rows, T_COMPOSITION] = _attach_composition(b[rows, B_COURSE], table)
        self.model = HistGradientBoostingClassifier(**self.params).fit(x, b[:, B_REGISTERED])
        return self

    def predict_rows(self, x: np.ndarray) -> np.ndarray:
        """입력 행렬 (n, N_T) → q (n,)."""
        return self.model.predict_proba(x)[:, 1]

    @staticmethod
    def rows(grade, major, tails, k, courses: np.ndarray, composition: np.ndarray) -> np.ndarray:
        """입력 행렬 (n, N_T). 모든 인자는 같은 행 순서. courses 는 C_* 행, composition 은 (n, 6)."""
        n = len(k)
        x = np.full((n, N_T), np.nan)
        x[:, T_GRADE], x[:, T_MAJOR], x[:, T_TAIL] = grade, major, tails
        x[:, T_K] = k
        x[:, T_CAP_TIED] = k == courses[:, C_MAX_MILEAGE]
        x[:, T_COURSE] = _course_context(courses, np.asarray(grade, float))
        x[:, T_COMPOSITION] = composition
        return x

    def composition(self, history: list["MileageDataset"]) -> dict[int, np.ndarray]:
        """history 전체로 만든 과목 신청자 구성. 같은 history 면 다시 계산하지 않는다."""
        def build(_):
            bids, groups = bid_matrix(history), past_groups(history)
            row = index_of(groups[:, [P_SEMESTER, P_SECTION, P_GRADE, P_MAJOR]],
                           bids[:, [B_SEMESTER, B_SECTION, B_GRADE, B_MAJOR]])
            return _composition(bids, groups[row, P_MAX_MILEAGE])
        return _cached("tie_composition", history, build)

    def curves_q(self, grade, major, tails, sections, upcoming: list["Course"],
                 history: list["MileageDataset"]) -> np.ndarray:
        """행마다 k = 1..36 의 q (n, 36). sections 는 upcoming 안의 분반 번호(section_id)."""
        semester = max(d.semester for d in history) + 1 if history else 1
        table = np.array(_course_rows(semester, upcoming), dtype=float)
        found = index_of(table[:, [C_SECTION]], np.asarray(sections, float).reshape(-1, 1))
        if (found < 0).any():
            raise KeyError("upcoming 에 없는 과목")
        courses = table[found]
        comp = _attach_composition(courses[:, 1], self.composition(history))      # 1 = C_COURSE
        n = len(found)
        rep = lambda a: np.repeat(np.asarray(a, float), 36, axis=0)
        x = self.rows(rep(grade), rep(major), np.repeat(np.asarray(tails, float).reshape(n, 5), 36, axis=0),
                      np.tile(MILEAGES, n).astype(float), rep(courses), rep(comp))
        return self.predict_rows(x).reshape(n, 36)

    def student_q(self, student: "Student", upcoming: list["Course"],
                  history: list["MileageDataset"]) -> np.ndarray:
        """student.choices 순서대로 k = 1..36 의 q (과목 수, 36)."""
        grade = min(max(student.grade, MIN_GRADE), MAX_GRADE)
        n = len(student.choices)
        tails = [(min(student.requested, MAX_REQUESTED), student.isGraduate, c.isFirst,
                  student.creditCompletionRate, student.earnedBefPerAllowed) for c in student.choices]
        sections = [section_id(c.course_code, c.division) for c in student.choices]
        major = [float(c.isInMajor) for c in student.choices]
        return self.curves_q(np.full(n, grade), major, tails, sections, upcoming, history)


def curves_from(cut_cdf: np.ndarray, q: np.ndarray) -> np.ndarray:
    """탈락선 분포 (n, 37) + 점수별 동점 승률 (n, 36) → 합격 확률 곡선 (n, 36)."""
    return cut_cdf[:, :-1] + (cut_cdf[:, 1:] - cut_cdf[:, :-1]) * q


class Context(CurveModel):
    """탈락선 분포(맥락 특성 Ensemble) + 학습한 동점 승률 q(k)."""

    def __init__(self, cut_model: CurveModel | None = None, tie_model: TieGBM | None = None,
                 name: str = "Context(EmpBayes+ContextOrdinalGBM+Structural, TieGBM)"):
        self.cut_model = cut_model or Ensemble([EmpBayes(), ContextOrdinalGBM(), Structural()],
                                               name="Ensemble(EmpBayes+ContextOrdinalGBM+Structural)")
        self.tie_model = tie_model or TieGBM()
        self.name = name

    def preprocess(self, ds: list["MileageDataset"]):
        return training_set(ds)

    def fit(self, ds: list["MileageDataset"]) -> "Context":
        self.cut_model.fit(ds)
        self.tie_model.fit(ds)
        return self

    def cut_cdf(self, student: "Student", upcoming: list["Course"], history: list["MileageDataset"]) -> np.ndarray:
        return self.cut_model.cut_cdf(student, upcoming, history)

    def predict(self, student: "Student", upcoming: list["Course"], history: list["MileageDataset"]) -> np.ndarray:
        return curves_from(self.cut_cdf(student, upcoming, history),
                           self.tie_model.student_q(student, upcoming, history))
