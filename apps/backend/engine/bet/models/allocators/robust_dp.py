from ...distributor import Allocator
from ._common import as_arrays, mckp_dp, spend_leftover, with_zero

import numpy as np


class RobustDP(Allocator):
    """A4: 커트라인이 예측보다 shift 점 높게 나와도 버티도록, 곡선을 shift 칸 오른쪽으로 민 비관적 곡선으로 A3."""

    def __init__(self, shift: int = 3):
        self.shift = shift
        self.name = f"A4 강건 DP(+{shift})"

    def allocate(self, curves, weights, caps, budget):
        weights, caps = as_arrays(weights, caps)
        pessimistic = np.hstack([np.zeros((curves.shape[0], self.shift)), curves[:, :-self.shift]])
        bids = mckp_dp(weights[:, None] * with_zero(pessimistic), caps, budget)
        return spend_leftover(bids, pessimistic, weights, caps, budget).tolist()
