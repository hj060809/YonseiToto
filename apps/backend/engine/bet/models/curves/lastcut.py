"""LastCut: 직전 탈락선을 그대로 믿는 곡선 모델 (학생들의 관행).

탈락선 분포
    예측 탈락선 c 하나에 확률 1 을 둔다: P(탈락선 ≤ k) = 1 (k ≥ c), 0 (k < c).
    c = 같은 분반·학년·전공 여부의 가장 최근 탈락선
        → 없으면 같은 학정 번호 탈락선 평균의 반올림
        → 없으면 같은 학과 탈락선 평균의 반올림
        → 없으면 0 (탈락자 없음)
    c ≥ 1 (경쟁이 있었음) 이면 margin 점을 더한다.
합격 확률
    m > c 면 1, m = c 면 학생의 동점 승률, m < c 면 0.

입출력
    predict → (len(student.choices), 36). [i, m-1] = i 번째 과목에 m 을 걸 때 합격 확률.
    탈락선·동점 승률·특성의 뜻은 _common.py 참고.
"""
from typing import TYPE_CHECKING

import numpy as np

from ...distributor import CurveModel
from ._common import (F_COURSE_MEAN_CUT, F_DEPT_MEAN_CUT, F_LAST_CUT, THRESHOLDS, query_features,
                      student_tie_win_rates, training_set, win_curves)

if TYPE_CHECKING:
    from ...dataset import Course, MileageDataset, Student


class LastCut(CurveModel):
    """직전 탈락선(+margin)을 그대로 믿는다. 학습할 값이 없다."""

    def __init__(self, margin: int = 0):
        self.margin = margin
        self.name = f"LastCut+{margin}" if margin else "LastCut"

    def preprocess(self, ds: list[MileageDataset]):
        return training_set(ds)

    def fit(self, ds: list[MileageDataset]) -> LastCut:
        return self

    def predict(self, student: Student, upcoming: list[Course],
                history: list[MileageDataset]) -> np.ndarray:
        return win_curves(self.cut_cdf(student, upcoming, history), student_tie_win_rates(student, history))

    def cut_cdf(self, student: Student, upcoming: list[Course], history: list[MileageDataset]) -> np.ndarray:
        """학생이 고른 과목마다 탈락선 분포 (과목 수, 37). 학생의 동점 조건과 무관하다."""
        f = query_features(student, upcoming, history)          # (과목 수, 31)
        cut = f[:, F_LAST_CUT]
        cut = np.where(np.isnan(cut), np.round(f[:, F_COURSE_MEAN_CUT]), cut)
        cut = np.where(np.isnan(cut), np.round(f[:, F_DEPT_MEAN_CUT]), cut)
        cut = np.where(np.isnan(cut), 0.0, cut)
        cut = np.where(cut >= 1, cut + self.margin, cut)
        return (THRESHOLDS[None, :] >= cut[:, None]).astype(float)        # (과목 수, 37) 계단
