"""Calibrated: 다른 곡선 모델이 낸 합격 확률을, 실제 신청자들의 합격률에 맞게 보정하는 곡선 모델.

보정
    base 가 "합격 확률 70%" 라고 한 신청자들이 실제로는 60% 만 붙었다면 0.7 을 0.6 으로 고친다.
    1. base 의 학기 순 교차 예측을 신청자 단위로 만든다 (_common.rolling_bidder_win).
       각 학기를 그보다 앞선 학기로만 학습한 base 로, 그 학기 실제 신청자 각자의 (그 사람이 건 점수,
       그 사람의 동점 조건) 에서의 합격 확률을 예측하고 실제 합격 여부와 짝짓는다.
    2. (예측 합격 확률, 실제 합격 여부) 쌍으로 단조 증가 함수를 배운다. 방법은 method 로 고른다.
       "isotonic"  계단 모양 단조 함수 (sklearn IsotonicRegression). 어떤 모양의 치우침도 펴지만, 여러 확률을
                   한 값으로 묶어 곡선에 평평한 구간이 생긴다. 배분기가 점수를 옮길 이유를 못 찾아 배분이 나빠질 수 있다.
       "logistic"  로지스틱 보정 (Platt scaling). 보정 확률 = σ(a × logit(p) + b), 파라미터 a, b 두 개.
                   a > 0 이면 엄격하게 증가하는 매끄러운 함수라 평평한 구간이 생기지 않는다.
                   대신 S자로 펴거나 접는 치우침만 고칠 수 있다.
                   p 가 정확히 0 이나 1 (불가, 확실한 합격) 이면 그대로 둔다.
                   a ≤ 0 으로 학습되면(예측이 거꾸로라는 뜻) 보정하지 않는다.
       어느 쪽이든 단조라서 점수가 오르면 확률도 오르는 성질이 유지된다.
    3. base 를 history 전체로 다시 학습한다.
    교차 예측할 학기가 없으면(history 가 min_past 학기 이하) 보정하지 않는다.
    실제 신청자가 건 점수에서 배우므로, 학생들이 실제로 많이 거는 점수대(탈락선 근처)에서 가장 정확해진다.
    동점 승률이 틀린 부분도 함께 메운다.

입출력
    base 는 cut_cdf 와 predict 를 가진 곡선 모델 (보통 Ensemble).
    predict → (len(student.choices), 36): base.predict 에 보정 함수를 씌운 것.
    cut_cdf → base 의 탈락선 분포 그대로 (보정은 합격 확률에 하므로 탈락선 분포는 바꾸지 않는다).
    calibrate(p) → 합격 확률 배열에 보정 함수를 씌운 것 (bet.evaluate 가 신청자별 확률에 쓴다).
"""
from typing import TYPE_CHECKING

import numpy as np
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression

from ...distributor import CurveModel
from ._common import MIN_PAST, rolling_bidder_win, training_set

if TYPE_CHECKING:
    from ...dataset import Course, MileageDataset, Student

ISOTONIC, LOGISTIC = "isotonic", "logistic"     # 보정 방법
EPS = 1e-6      # 로지스틱 보정에서 logit(0), logit(1) 을 피하는 값. 이보다 0·1 에 가까운 확률은 보정하지 않는다


def _logit(p: np.ndarray) -> np.ndarray:
    p = np.clip(p, EPS, 1 - EPS)
    return np.log(p / (1 - p))


class Calibrated(CurveModel):

    def __init__(self, base: CurveModel, method: str = ISOTONIC, name: str | None = None,
                 min_past: int = MIN_PAST):
        if method not in (ISOTONIC, LOGISTIC):
            raise ValueError(f"method 는 {ISOTONIC!r} 또는 {LOGISTIC!r}: {method!r}")
        self.base = base
        self.method = method
        self.name = name or (f"Calibrated({base.name})" if method == ISOTONIC
                             else f"Calibrated-logistic({base.name})")
        self.min_past = min_past
        # 보정 함수. isotonic 이면 IsotonicRegression, logistic 이면 (a, b). fit 전이거나 보정 안 하면 None
        self.calibrator = None

    def preprocess(self, ds: list[MileageDataset]):
        return training_set(ds)

    def fit(self, ds: list[MileageDataset]) -> Calibrated:
        prob, outcome = rolling_bidder_win(self.base, ds, self.min_past)    # (n,), (n,)
        self.calibrator = None
        if len(outcome) and self.method == ISOTONIC:
            self.calibrator = IsotonicRegression(y_min=0.0, y_max=1.0, out_of_bounds="clip").fit(prob, outcome)
        elif len(outcome):
            inner = (prob > EPS) & (prob < 1 - EPS)                     # 0·1 은 보정하지 않으므로 학습에서도 뺀다
            if len(np.unique(outcome[inner])) == 2:
                fit = LogisticRegression(C=1e6).fit(_logit(prob[inner])[:, None], outcome[inner])
                a, b = float(fit.coef_[0, 0]), float(fit.intercept_[0])
                self.calibrator = (a, b) if a > 0 else None
        self.base.fit(ds)
        return self

    def calibrate(self, prob: np.ndarray) -> np.ndarray:
        """합격 확률 배열(어떤 모양이든)에 보정 함수를 씌운다. 보정 함수가 없으면 그대로."""
        if self.calibrator is None:
            return prob
        p = np.asarray(prob, float)
        if getattr(self, "method", ISOTONIC) == ISOTONIC:
            return self.calibrator.predict(p.ravel()).reshape(p.shape)
        a, b = self.calibrator
        out = 1 / (1 + np.exp(-(a * _logit(p) + b)))
        return np.where((p <= EPS) | (p >= 1 - EPS), p, out)       # 불가(0)·확실(1)은 그대로

    def predict(self, student: Student, upcoming: list[Course],
                history: list[MileageDataset]) -> np.ndarray:
        return self.calibrate(self.base.predict(student, upcoming, history))

    def cut_cdf(self, student: Student, upcoming: list[Course], history: list[MileageDataset]) -> np.ndarray:
        """base 의 탈락선 분포 (과목 수, 37). 보정하지 않은 값이다."""
        return self.base.cut_cdf(student, upcoming, history)
