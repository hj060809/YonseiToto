"""EmpBayes: 과거 탈락선 분포를 더 넓은 집단의 분포 쪽으로 당겨 쓰는 경험적 베이즈 곡선.

탈락선 분포
    P(탈락선 ≤ k) = (Σ w_j · 1[과거 탈락선_j ≤ k] + alpha · 사전분포(k)) / (Σ w_j + alpha),  k = 0..36
    w_j = decay^(학기 차 − 1) × (학기 차가 짝수, 즉 같은 계절 학기면 season_bonus)
    사전분포는 넓은 집단부터 차례로 좁혀 간다:
        전체(학년·전공 여부별) 분포
        → 같은 학과·학년·전공 여부 기록 n 개로 당김 (세기 alpha_dept)
        → 같은 학정 번호·학년·전공 여부 기록 n 개로 당김 (세기 alpha_course)
합격 확률
    탈락선 분포와 학생의 동점 승률로 계산한다 (_common.win_curves).

입출력
    predict → (len(student.choices), 36). 탈락선·동점 승률·특성의 뜻은 _common.py 참고.
"""
from typing import TYPE_CHECKING

import numpy as np

from ...distributor import CurveModel
from ._common import (F_COURSE, F_DEPARTMENT, F_GRADE, F_MAJOR, F_SECTION, F_SEMESTER, MAX_GRADE,
                      P_APPLICANTS, P_COURSE, P_CUT, P_DEPARTMENT, P_GRADE, P_MAJOR, P_SECTION, P_SEMESTER,
                      THRESHOLDS, ecdf, past_groups, query_features, student_tie_win_rates, training_set,
                      win_curves)

if TYPE_CHECKING:
    from ...dataset import Course, MileageDataset, Student


class EmpBayes(CurveModel):
    name = "EmpBayes"

    def __init__(self, alpha=1.5, decay=0.7, season_bonus=1.5, alpha_course=2.0, alpha_dept=4.0):
        self.alpha, self.decay, self.season_bonus = alpha, decay, season_bonus
        self.alpha_course, self.alpha_dept = alpha_course, alpha_dept

    def preprocess(self, ds: list[MileageDataset]):
        return training_set(ds)

    def fit(self, ds: list[MileageDataset]) -> EmpBayes:
        """학년·전공 여부별 전체 탈락선 분포를 저장. overall[학년, 전공 여부] = 길이 37 분포."""
        features, cut, _ = self.preprocess(ds)
        self.overall = np.ones((MAX_GRADE + 1, 2, len(THRESHOLDS)))     # 기록이 없으면 탈락선 0 (항상 합격)
        for grade, major in np.unique(features[:, [F_GRADE, F_MAJOR]], axis=0).astype(int):
            rows = (features[:, F_GRADE] == grade) & (features[:, F_MAJOR] == major)
            self.overall[grade, major] = ecdf(cut[rows])
        return self

    def predict(self, student: Student, upcoming: list[Course],
                history: list[MileageDataset]) -> np.ndarray:
        return win_curves(self.cut_cdf(student, upcoming, history), student_tie_win_rates(student, history))

    def cut_cdf(self, student: Student, upcoming: list[Course], history: list[MileageDataset]) -> np.ndarray:
        """학생이 고른 과목마다 탈락선 분포 (과목 수, 37). 학생의 동점 조건과 무관하다.

        Structural 이 대체 분포로도 쓴다.
        """
        f = query_features(student, upcoming, history)              # (과목 수, 31)
        past = past_groups(history)
        observed = past[past[:, P_APPLICANTS] > 0]                  # 탈락선을 아는 과거 집단
        out = np.zeros((len(f), len(THRESHOLDS)))
        for i, q in enumerate(f):
            same_profile = (observed[:, P_GRADE] == q[F_GRADE]) & (observed[:, P_MAJOR] == q[F_MAJOR])
            prior = self.overall[int(q[F_GRADE]), int(q[F_MAJOR])]
            prior = self._shrink(observed[same_profile & (observed[:, P_DEPARTMENT] == q[F_DEPARTMENT]),
                                          P_CUT], prior, self.alpha_dept)
            prior = self._shrink(observed[same_profile & (observed[:, P_COURSE] == q[F_COURSE]),
                                          P_CUT], prior, self.alpha_course)
            same = observed[same_profile & (observed[:, P_SECTION] == q[F_SECTION])]
            if len(same) == 0:
                out[i] = prior
                continue
            age = q[F_SEMESTER] - same[:, P_SEMESTER]               # 몇 학기 전인가
            w = self.decay ** (age - 1) * np.where(age % 2 == 0, self.season_bonus, 1.0)
            out[i] = (w.sum() * ecdf(same[:, P_CUT], w) + self.alpha * prior) / (w.sum() + self.alpha)
        return out

    @staticmethod
    def _shrink(cut: np.ndarray, prior: np.ndarray, strength: float) -> np.ndarray:
        """기록 n 개의 분포와 prior 를 n : strength 비율로 섞는다. 기록이 없으면 prior 그대로."""
        n = len(cut)
        if n == 0:
            return prior
        return (n * ecdf(cut) + strength * prior) / (n + strength)
