"""DemandBid: 신청자 수(수요)와 한 사람이 거는 점수(입찰 분포)를 따로 예측하고, 탈락선 분포는 식으로 계산하는 곡선 모델.

다른 곡선 모델은 탈락선 숫자 자체를 예측한다. 이 모델은 탈락선이 생기는 원인을 나눠 예측한다.
    신청자 수 N ~ 포아송(λ)                  λ: 수요 모델 (GBM, 포아송 손실)
    한 사람이 건 점수 ~ F (1..36 위 분포)     F: 입찰 모델 (GBM, 'k 점 이하로 걸었나' 분류, k 에 단조 제약)
    자리 수 s                                 s: 자리 모델 (GBM, 포아송 손실)
탈락선 분포 (닫힌 식)
    탈락선 ≤ k  ⇔  k 점보다 높게 건 사람이 모두 합격  ⇔  'k 점보다 높게 건 사람 수' ≤ s
    포아송 분포에서 각 사람을 확률 1 − F(k) 로 고르면 그 수도 포아송이므로
        P(탈락선 ≤ k) = 포아송 누적확률(s; 평균 λ × (1 − F(k))),   k = 0..36
    s = 0 이면 신청자가 한 명이라도 있으면 불가이므로 P(탈락선 ≤ k) = P(N = 0) = e^(−λ).
합격 확률
    탈락선 분포와 학생의 동점 승률로 계산한다 (_common.win_curves).

학습 데이터 (_common.training_set 의 행 = 학기 × 분반 × 학년 × 전공 여부, 그 학기보다 앞선 학기로 만든 특성)
    수요 모델   정답 = 그 집단 신청자 수
    자리 모델   정답 = 그 집단 합격자 수. 탈락자가 있던 집단만 쓴다 (자리가 다 찬 집단이라 합격자 수 = 자리 수).
    입찰 모델   신청 기록 하나 = 한 행, 그 신청자 집단의 특성 + 점수 k 열, 정답 = 1[건 점수 ≤ k].
                신청 기록이 많아 max_bids 건만 무작위로 뽑고, 점수 k 마다 행을 복제한다.

알려진 한계
    - 수요 모델은 신청자가 1명 이상인 집단으로만 학습한다 (training_set 이 그렇다). 그래서 신청자가 거의 없는
      집단의 λ 를 조금 크게 잡는다.
    - 자리 모델은 자리가 다 찬 집단으로만 학습하므로, 늘 미달이던 분반의 자리 수는 정원·학년별 정원 특성으로 추정한다.
    - 같은 집단 사람들의 점수가 서로 독립이라고 가정한다 (실제로는 12점·36점에 함께 쏠린다).

입출력
    predict → (len(student.choices), 36). 탈락선·동점 승률·특성의 뜻은 _common.py 참고.
"""
from typing import TYPE_CHECKING

import numpy as np
from scipy.stats import poisson
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor

from ...distributor import CurveModel
from ._common import (B_GRADE, B_MAJOR, B_MILEAGE, B_SECTION, B_SEMESTER, F_GRADE, F_MAJOR, F_SECTION,
                      F_SEMESTER, GBM_CATEGORICAL, GBM_COLUMNS, P_ACCEPTED, P_GRADE, P_MAJOR, P_SECTION,
                      P_SEMESTER, THRESHOLDS, bid_matrix, index_of, past_groups, query_features,
                      student_tie_win_rates, training_set, win_curves)

if TYPE_CHECKING:
    from ...dataset import Course, MileageDataset, Student

# 입찰 모델 학습 때 행을 복제할 점수. 1~35 전부 대신 일부만 써서 학습 데이터를 제한한다 (36 이하는 항상 참이라 뺀다)
BID_TRAIN_THRESHOLDS = np.array([1, 2, 3, 4, 5, 6, 8, 10, 11, 12, 13, 15, 18, 20, 24, 27, 30, 33, 35])
MAX_BID = THRESHOLDS[-1]        # 36. 상한보다 크게 적힌 기록(데이터 오류)은 36 으로 본다


def _with_threshold(x: np.ndarray, k) -> np.ndarray:
    """x 의 오른쪽에 점수 열을 붙인다. k 는 숫자 하나 또는 행마다 다른 값 (len(x),)."""
    return np.column_stack([x, np.broadcast_to(np.asarray(k, float), (len(x),))])


class DemandBid(CurveModel):
    name = "DemandBid"

    def __init__(self, max_bids: int = 100_000, seed: int = 0):
        self.max_bids = max_bids
        self.seed = seed

    def preprocess(self, ds: list[MileageDataset]):
        return training_set(ds)

    def fit(self, ds: list[MileageDataset]) -> DemandBid:
        features, _, applicants = self.preprocess(ds)               # (n, 31), (n,)
        x = features[:, GBM_COLUMNS]
        keys = features[:, [F_SEMESTER, F_SECTION, F_GRADE, F_MAJOR]]

        # 수요: 신청자 수
        self.demand = HistGradientBoostingRegressor(
            loss="poisson", max_iter=300, learning_rate=0.05, max_leaf_nodes=31,
            categorical_features=GBM_CATEGORICAL, random_state=0).fit(x, applicants)

        # 자리: 탈락자가 있던 집단의 합격자 수
        past = past_groups(ds)
        found = index_of(past[:, [P_SEMESTER, P_SECTION, P_GRADE, P_MAJOR]], keys)
        accepted = past[found, P_ACCEPTED]
        full = accepted < applicants                                # 자리가 다 찬 집단
        self.seats = HistGradientBoostingRegressor(
            loss="poisson", max_iter=300, learning_rate=0.05, max_leaf_nodes=31,
            categorical_features=GBM_CATEGORICAL, random_state=0).fit(x[full], accepted[full])

        # 입찰: 신청 기록마다 그 집단 특성으로 '건 점수 ≤ k' 를 분류
        bids = bid_matrix(ds)
        row = index_of(keys, bids[:, [B_SEMESTER, B_SECTION, B_GRADE, B_MAJOR]])
        bids, row = bids[row >= 0], row[row >= 0]
        rng = np.random.default_rng(self.seed)
        if len(row) > self.max_bids:
            pick = rng.choice(len(row), self.max_bids, replace=False)
            bids, row = bids[pick], row[pick]
        mileage = np.minimum(bids[:, B_MILEAGE], MAX_BID)
        big = np.vstack([_with_threshold(x[row], k) for k in BID_TRAIN_THRESHOLDS])
        y = np.concatenate([(mileage <= k).astype(int) for k in BID_TRAIN_THRESHOLDS])
        monotonic = np.zeros(big.shape[1], dtype=int)
        monotonic[-1] = 1                                           # 점수 열만 단조 증가
        self.bid = HistGradientBoostingClassifier(
            max_iter=300, learning_rate=0.05, max_leaf_nodes=31, monotonic_cst=monotonic,
            categorical_features=GBM_CATEGORICAL, random_state=0).fit(big, y)
        return self

    def predict(self, student: Student, upcoming: list[Course],
                history: list[MileageDataset]) -> np.ndarray:
        return win_curves(self.cut_cdf(student, upcoming, history), student_tie_win_rates(student, history))

    def cut_cdf(self, student: Student, upcoming: list[Course], history: list[MileageDataset]) -> np.ndarray:
        """학생이 고른 과목마다 탈락선 분포 (과목 수, 37). 학생의 동점 조건과 무관하다."""
        x = query_features(student, upcoming, history)[:, GBM_COLUMNS]
        lam, seats, bid_cdf = self.components(x)
        above = lam[:, None] * (1 - bid_cdf)                        # k 점보다 높게 건 사람 수의 평균 (과목 수, 37)
        cdf = poisson.cdf(seats[:, None], above)
        return np.where(seats[:, None] == 0, np.exp(-lam)[:, None], cdf)

    def components(self, x: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """GBM 입력 x (n, 열 수) → (예상 신청자 수 λ (n,), 자리 수 s (n,), 입찰 분포 F (n, 37)).

        F[:, k] = P(한 사람이 건 점수 ≤ k), k = 0..36. 점수는 1 이상이라 F[:, 0] = 0, 36 이하라 F[:, 36] = 1.
        설명용으로도 쓴다 ("신청자 약 40명, 자리 25개" 등).
        """
        lam = np.maximum(self.demand.predict(x), 0)
        seats = np.maximum(np.round(self.seats.predict(x)), 0)
        cols = [self.bid.predict_proba(_with_threshold(x, k))[:, 1] for k in THRESHOLDS[1:-1]]
        bid_cdf = np.column_stack([np.zeros(len(x)), *cols, np.ones(len(x))])
        return lam, seats, np.maximum.accumulate(bid_cdf, axis=1)
