from ...constants import MAX_PER_COURSE
from ...distributor import Allocator
from ._common import as_arrays, min_bid_reaching, spend_leftover

import numpy as np


class SafetyGreedy(Allocator):
    """A1: 중요도 큰 과목부터, 합격 확률이 target 에 닿는 최소 마일리지를 건다.

    '작년 컷 + 여유분' 관행을 확률로 바꾼 것. 남은 마일리지는 합격 확률이 가장 많이 오르는 곳에 더한다.
    """

    def __init__(self, target: float = 0.8):
        self.target = target
        self.name = f"A1 안전선 탐욕({target:.0%})"

    def allocate(self, curves, weights, caps, budget):
        weights, caps = as_arrays(weights, caps)
        bids = np.zeros(len(weights), dtype=int)
        left = budget
        for i in np.argsort(-weights, kind="stable"):
            need = min_bid_reaching(curves[i], self.target, int(caps[i])) or int(caps[i])
            if need == MAX_PER_COURSE and (bids == MAX_PER_COURSE).any():
                need = MAX_PER_COURSE - 1
            if need <= left:
                bids[i], left = need, left - need
            elif left > 0:
                bids[i], left = left, 0
        return spend_leftover(bids, curves, weights, caps, budget).tolist()
