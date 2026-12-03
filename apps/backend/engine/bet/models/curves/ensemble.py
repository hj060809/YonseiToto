"""Ensemble: 여러 곡선 모델의 탈락선 분포를 가중 평균하는 곡선 모델.

탈락선 분포
    G(k) = Σ w_j × G_j(k),  w_j ≥ 0, Σ w_j = 1.
    weights 를 안 주면 모두 같은 비중, 목록으로 주면 그 비중, "learn" 이면 학습한다.
비중 학습 (weights="learn")
    1. 구성 모델마다 학기 순 교차 예측을 만든다 (_common.rolling_cut_cdf). 각 학기를 그보다 앞선 학기로만
       학습한 모델로 예측한 것이라, 처음 보는 학기에 대한 성능을 반영한다.
    2. 비중 후보를 weight_step 간격으로 모두 시험해 교차 예측의 로그 손실이 가장 작은 것을 고른다.
       로그 손실 = 모든 집단·모든 점수 k 에서 '탈락선 ≤ k' 를 G(k) 로 맞힌 손실의 평균.
       구성 모델 3개, 간격 0.05 면 후보 231개다.
    3. 구성 모델을 history 전체로 다시 학습한다.
    교차 예측할 학기가 없으면(history 가 min_past 학기 이하) 같은 비중을 쓴다.
합격 확률
    탈락선 분포와 학생의 동점 승률로 계산한다 (_common.win_curves).
    전처리는 _common.py 가 같은 history 에 대해 한 번만 계산해 두므로, 구성 모델이 여럿이어도 반복하지 않는다.

입출력
    구성 모델은 모두 cut_cdf(student, upcoming, history) → (과목 수, 37) 를 가져야 한다.
    predict → (len(student.choices), 36).
"""
from itertools import combinations
from typing import TYPE_CHECKING

import numpy as np

from ...distributor import CurveModel
from ._common import MIN_PAST, THRESHOLDS, rolling_cut_cdf, student_tie_win_rates, training_set, win_curves

if TYPE_CHECKING:
    from ...dataset import Course, MileageDataset, Student

LEARN = "learn"     # weights 에 이 값을 주면 비중을 학습한다
EPS = 1e-6          # 로그 손실에서 log(0) 을 피하는 값


def simplex_grid(n: int, step: float) -> np.ndarray:
    """합이 1 이고 step 간격인 0 이상 비중 후보 전부 (후보 수, n). 칸막이 조합으로 만든다."""
    units = round(1 / step)
    out = []
    for bars in combinations(range(units + n - 1), n - 1):
        edges = (-1, *bars, units + n - 1)
        out.append([edges[i + 1] - edges[i] - 1 for i in range(n)])
    return np.array(out, dtype=float) / units


def cut_log_loss(cdf: np.ndarray, cut: np.ndarray) -> float:
    """탈락선 분포 cdf (n, 37) 가 실제 탈락선 cut (n,) 을 맞힌 로그 손실. 모든 집단·모든 점수 k 의 평균."""
    y = cut[:, None] <= THRESHOLDS[None, :]
    p = np.clip(cdf, EPS, 1 - EPS)
    return float(-np.where(y, np.log(p), np.log(1 - p)).mean())


class Ensemble(CurveModel):

    def __init__(self, members: list[CurveModel], weights=None, name: str = "Ensemble",
                 weight_step: float = 0.05, min_past: int = MIN_PAST):
        """weights: None(같은 비중) | 비중 목록 | "learn"(학습). weight_step, min_past 는 학습할 때만 쓴다."""
        self.members = members
        self.learn_weights = isinstance(weights, str) and weights == LEARN
        self.weights = (np.ones(len(members)) / len(members) if weights is None or self.learn_weights
                        else np.asarray(weights, float))
        self.name = name
        self.weight_step, self.min_past = weight_step, min_past

    def preprocess(self, ds: list[MileageDataset]):
        return training_set(ds)

    def fit(self, ds: list[MileageDataset]) -> Ensemble:
        if self.learn_weights:
            self.weights = self._learn(ds)
        for member in self.members:
            member.fit(ds)
        return self

    def _learn(self, ds: list[MileageDataset]) -> np.ndarray:
        """교차 예측 로그 손실이 가장 작은 비중 (구성 모델 수,). 교차 예측이 없으면 같은 비중."""
        folds = [rolling_cut_cdf(m, ds, self.min_past) for m in self.members]
        cut = folds[0][1]
        if len(cut) == 0:
            return np.ones(len(self.members)) / len(self.members)
        stacked = np.stack([cdf for cdf, _ in folds])                  # (구성 모델 수, n, 37)
        candidates = simplex_grid(len(self.members), self.weight_step)
        losses = [cut_log_loss(np.tensordot(w, stacked, axes=1), cut) for w in candidates]
        return candidates[int(np.argmin(losses))]

    def predict(self, student: Student, upcoming: list[Course],
                history: list[MileageDataset]) -> np.ndarray:
        return win_curves(self.cut_cdf(student, upcoming, history), student_tie_win_rates(student, history))

    def cut_cdf(self, student: Student, upcoming: list[Course], history: list[MileageDataset]) -> np.ndarray:
        """구성 모델 탈락선 분포의 가중 평균 (과목 수, 37)."""
        return sum(w * m.cut_cdf(student, upcoming, history) for w, m in zip(self.weights, self.members))
