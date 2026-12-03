"""Structural: 직전 학기 같은 집단의 신청 기록으로 경쟁을 몬테카를로로 재연하는 곡선 모델.

한 번의 시뮬레이션
    신청자 수 n ~ Poisson(직전 신청자 수 × λ),  λ ~ 학습 기간 신청자 수 변화율의 경험분포
    각 신청자의 마일리지 = 직전 학기 같은 집단의 신청 마일리지에서 복원추출
    자리 수 s = 직전 합격자 수 × (이번 정원 ÷ 직전 정원)
    탈락선 = 0 (n ≤ s, 탈락자 없음), 불가 (s = 0), 높은 순 (s+1) 번째 마일리지 (그 밖, 가장 앞선 탈락자)
탈락선 분포
    P(탈락선 ≤ k) = 시뮬레이션 sims 번 중 탈락선 ≤ k 인 비율 (k = 0..36).
    직전 기록이 없는 과목은 fallback(기본 EmpBayes)의 탈락선 분포를 쓴다.
합격 확률
    탈락선 분포와 학생의 동점 승률로 계산한다 (_common.win_curves).

입출력
    predict → (len(student.choices), 36). 집단·탈락선·동점 승률의 뜻은 _common.py 참고.
"""
from typing import TYPE_CHECKING

import numpy as np

from ...distributor import MAX_ALLOCATABLE, CurveModel
from ._common import (B_GRADE, B_MAJOR, B_MILEAGE, B_SECTION, B_SEMESTER, F_CAPACITY, F_GRADE, F_MAJOR,
                      F_SECTION, F_SEMESTER, P_ACCEPTED, P_APPLICANTS, P_CAPACITY, P_GRADE, P_MAJOR,
                      P_SECTION, P_SEMESTER, bid_matrix, ecdf, index_of, past_groups, query_features,
                      student_tie_win_rates, training_set, win_curves)
from .emp_bayes import EmpBayes

if TYPE_CHECKING:
    from ...dataset import Course, MileageDataset, Student

NO_SEAT = MAX_ALLOCATABLE + 1   # 시뮬레이션에서 '몇 점을 걸어도 불가'를 나타내는 탈락선 (36 보다 큼)


class Structural(CurveModel):
    name = "Structural"

    def __init__(self, fallback: EmpBayes | None = None, sims=400, seed=0):
        self.fallback = fallback or EmpBayes()
        self.sims = sims
        self.seed = seed

    def preprocess(self, ds: list[MileageDataset]):
        return training_set(ds)

    def fit(self, ds: list[MileageDataset]) -> Structural:
        """저장하는 것
        log_demand_change   같은 분반·학년·전공 여부에서 학습 행끼리 log(신청자 수 ÷ 직전 신청자 수) 목록
        bid_keys            (학기, 분반, 학년, 전공 여부) 집단 목록 (집단 수, 4)
        bid_mileages        bid_keys 와 같은 순서로, 그 집단 신청자들의 마일리지 배열 목록
        """
        features, _, applicants = self.preprocess(ds)

        # 신청자 수 변화율: 같은 분반·학년·전공 여부끼리 학기 순으로 이웃한 학습 행 비교
        order = np.lexsort((features[:, F_SEMESTER], features[:, F_MAJOR], features[:, F_GRADE],
                            features[:, F_SECTION]))
        keys = features[order][:, [F_SECTION, F_GRADE, F_MAJOR]]
        same_as_previous = (keys[1:] == keys[:-1]).all(axis=1)
        a = applicants[order]
        change = np.log(a[1:] / a[:-1])[same_as_previous]
        self.log_demand_change = change if len(change) else np.zeros(1)

        # 집단별 신청 마일리지 목록
        bids = bid_matrix(ds)
        group_keys = bids[:, [B_SEMESTER, B_SECTION, B_GRADE, B_MAJOR]]
        self.bid_keys, inverse = np.unique(group_keys, axis=0, return_inverse=True)
        order = np.argsort(inverse.ravel(), kind="stable")
        starts = np.searchsorted(inverse.ravel()[order], np.arange(len(self.bid_keys)))
        self.bid_mileages = np.split(bids[order, B_MILEAGE], starts[1:])

        self.fallback.fit(ds)
        return self

    def predict(self, student: Student, upcoming: list[Course],
                history: list[MileageDataset]) -> np.ndarray:
        return win_curves(self.cut_cdf(student, upcoming, history), student_tie_win_rates(student, history))

    def cut_cdf(self, student: Student, upcoming: list[Course], history: list[MileageDataset]) -> np.ndarray:
        """학생이 고른 과목마다 탈락선 분포 (과목 수, 37). 학생의 동점 조건과 무관하다."""
        cut_cdf = self.fallback.cut_cdf(student, upcoming, history)      # (과목 수, 37) 대체 분포
        f = query_features(student, upcoming, history)                  # (과목 수, 31)
        past = past_groups(history)
        observed = past[past[:, P_APPLICANTS] > 0]
        for i, q in enumerate(f):
            same = observed[(observed[:, P_SECTION] == q[F_SECTION]) & (observed[:, P_GRADE] == q[F_GRADE])
                            & (observed[:, P_MAJOR] == q[F_MAJOR])]
            if len(same) == 0:
                continue
            last = same[np.argmax(same[:, P_SEMESTER])]                  # 직전 학기의 같은 집단
            found = index_of(self.bid_keys, last[[P_SEMESTER, P_SECTION, P_GRADE, P_MAJOR]][None, :])[0]
            if found < 0:
                continue
            capacity_last = last[P_CAPACITY] if not np.isnan(last[P_CAPACITY]) else q[F_CAPACITY]
            seats = int(round(last[P_ACCEPTED] * q[F_CAPACITY] / max(capacity_last, 1)))
            # 집단마다 정한 난수로 시뮬레이션한다: 같은 요청이면 언제나 같은 곡선,
            # 다른 과목을 더하거나 빼도 이 과목의 곡선은 그대로 (호출 순서와 무관)
            rng = np.random.default_rng([getattr(self, "seed", 0), int(found), seats])
            cut_cdf[i] = ecdf(self._simulate(self.bid_mileages[found], seats, rng))
        return cut_cdf

    def _simulate(self, mileages: np.ndarray, seats: int, rng: np.random.Generator) -> np.ndarray:
        """sims 번 시뮬레이션한 탈락선 (sims,). 불가는 NO_SEAT.

        시뮬레이션을 반복문 대신 행렬 한 번으로 계산한다:
          점수 행렬 (sims, 가장 많은 신청자 수) 을 한 번에 뽑고, 시뮬레이션마다 신청자 수를 넘는 칸은 −∞ 로 지운 뒤
          각 행에서 (seats+1) 번째로 큰 값을 고른다 (np.partition).
        """
        demand = np.exp(rng.choice(self.log_demand_change, self.sims))
        n = rng.poisson(len(mileages) * demand)                    # 시뮬레이션마다 신청자 수 (sims,)
        cut = np.zeros(self.sims)                                       # 신청자 ≤ 자리 수면 탈락자 없음 → 0
        crowded = n > seats
        if seats == 0:
            cut[crowded] = NO_SEAT
        elif crowded.any():
            width = int(n[crowded].max())
            draws = rng.choice(mileages, (int(crowded.sum()), width)).astype(float)
            draws[np.arange(width)[None, :] >= n[crowded][:, None]] = -np.inf     # 신청자 수를 넘는 칸
            # 큰 순서로 seats 번째(0 부터) = 부호를 바꿔 작은 순서로 seats 번째
            cut[crowded] = -np.partition(-draws, seats, axis=1)[:, seats]
        return np.minimum(cut, NO_SEAT)
