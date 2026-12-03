"""QuantGBM: 탈락선의 분위수 19개를 GBM 회귀로 예측하는 곡선 모델.

탈락선 분포
    분위 0.05, 0.10, ..., 0.95 의 탈락선을 각각 예측하고,
    P(탈락선 ≤ k) = 예측 분위 중 k + 0.5 이하인 것의 비율 (k = 0..36). 누적 최댓값으로 단조를 보장한다.
합격 확률
    탈락선 분포와 학생의 동점 승률로 계산한다 (_common.win_curves).

입출력
    GBM 입력 = 특성 행렬의 GBM_COLUMNS 열 (숫자 열 다음 범주 열 셋: 이수구분, 개설대학, 학과).
    범주 열은 학습 때 본 값만 범주로 알고, 처음 보는 값은 결측으로 다룬다 (sklearn 이 처리).
    predict → (len(student.choices), 36). 탈락선·동점 승률·특성의 뜻은 _common.py 참고.
"""
from typing import TYPE_CHECKING

import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor

from ...distributor import CurveModel
from ._common import (GBM_CATEGORICAL, GBM_COLUMNS, THRESHOLDS, query_features, student_tie_win_rates,
                      training_set, win_curves)

if TYPE_CHECKING:
    from ...dataset import Course, MileageDataset, Student

QUANTILES = np.round(np.arange(0.05, 1.0, 0.05), 2)    # 예측할 분위 19개


class QuantGBM(CurveModel):
    name = "QuantGBM"

    def preprocess(self, ds: list[MileageDataset]):
        return training_set(ds)

    def fit(self, ds: list[MileageDataset]) -> QuantGBM:
        """분위마다 GBM 회귀 모델 하나. 입력 (n, GBM 열 수), 정답 = 탈락선."""
        features, cut, _ = self.preprocess(ds)
        x = features[:, GBM_COLUMNS]
        self.models = [
            HistGradientBoostingRegressor(loss="quantile", quantile=q, max_iter=250, learning_rate=0.05,
                                          max_leaf_nodes=31, categorical_features=GBM_CATEGORICAL,
                                          random_state=0).fit(x, cut)
            for q in QUANTILES]
        return self

    def predict(self, student: Student, upcoming: list[Course],
                history: list[MileageDataset]) -> np.ndarray:
        return win_curves(self.cut_cdf(student, upcoming, history), student_tie_win_rates(student, history))

    def cut_cdf(self, student: Student, upcoming: list[Course], history: list[MileageDataset]) -> np.ndarray:
        """학생이 고른 과목마다 탈락선 분포 (과목 수, 37). 학생의 동점 조건과 무관하다."""
        x = query_features(student, upcoming, history)[:, GBM_COLUMNS]
        q = np.sort(np.column_stack([m.predict(x) for m in self.models]), axis=1)    # (과목 수, 19)
        return np.maximum.accumulate(np.column_stack([(q <= k + 0.5).mean(1) for k in THRESHOLDS]), axis=1)
