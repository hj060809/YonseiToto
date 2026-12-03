"""OrdinalGBM: '탈락선 ≤ k ?' 를 직접 분류하는 곡선 모델.

탈락선 분포
    학습 행을 점수 k 마다 복제하고 점수 열을 붙여 '탈락선 ≤ k' 이면 1 로 분류한다.
    점수 열에 단조 증가 제약을 걸어 k 가 커지면 확률이 줄지 않게 한다.
    P(탈락선 ≤ k) = 분류기의 1 확률 (k = 0..36). 누적 최댓값을 한 번 더 취한다.
합격 확률
    탈락선 분포와 학생의 동점 승률로 계산한다 (_common.win_curves).

입출력
    GBM 입력 = 특성 행렬의 GBM_COLUMNS 열 + 마지막에 점수 열.
    범주 열(이수구분, 개설대학, 학과)은 학습 때 본 값만 범주로 알고, 처음 보는 값은 결측으로 다룬다.
    predict → (len(student.choices), 36). 탈락선·동점 승률·특성의 뜻은 _common.py 참고.
"""
from typing import TYPE_CHECKING

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier

from ...distributor import CurveModel
from ._common import (GBM_CATEGORICAL, GBM_COLUMNS, THRESHOLDS, query_features, student_tie_win_rates,
                      training_set, win_curves)

if TYPE_CHECKING:
    from ...dataset import Course, MileageDataset, Student

# 학습 때 행을 복제할 점수. 0~36 전부 대신 20개만 써서 학습 데이터를 20배로 제한한다
TRAIN_THRESHOLDS = np.array([0, 1, 2, 3, 4, 5, 6, 8, 10, 12, 14, 16, 18, 20, 22, 24, 27, 30, 33, 36])


def _with_threshold(x: np.ndarray, k: float) -> np.ndarray:
    """x 의 오른쪽에 값이 모두 k 인 점수 열을 붙인다."""
    return np.column_stack([x, np.full(len(x), k)])


class OrdinalGBM(CurveModel):
    name = "OrdinalGBM"

    def preprocess(self, ds: list[MileageDataset]):
        return training_set(ds)

    def fit(self, ds: list[MileageDataset]) -> OrdinalGBM:
        features, cut, _ = self.preprocess(ds)
        x = features[:, GBM_COLUMNS]
        big = np.vstack([_with_threshold(x, k) for k in TRAIN_THRESHOLDS])     # (n × 20, 열 수 + 1)
        y = np.concatenate([(cut <= k).astype(int) for k in TRAIN_THRESHOLDS])
        monotonic = np.zeros(big.shape[1], dtype=int)
        monotonic[-1] = 1                                                       # 점수 열만 단조 증가
        self.model = HistGradientBoostingClassifier(
            max_iter=300, learning_rate=0.05, max_leaf_nodes=31, monotonic_cst=monotonic,
            categorical_features=GBM_CATEGORICAL, random_state=0).fit(big, y)
        return self

    def predict(self, student: Student, upcoming: list[Course],
                history: list[MileageDataset]) -> np.ndarray:
        return win_curves(self.cut_cdf(student, upcoming, history), student_tie_win_rates(student, history))

    def cut_cdf(self, student: Student, upcoming: list[Course], history: list[MileageDataset]) -> np.ndarray:
        """학생이 고른 과목마다 탈락선 분포 (과목 수, 37). 학생의 동점 조건과 무관하다."""
        x = query_features(student, upcoming, history)[:, GBM_COLUMNS]
        cols = [self.model.predict_proba(_with_threshold(x, k))[:, 1] for k in THRESHOLDS]
        return np.maximum.accumulate(np.column_stack(cols), axis=1)
