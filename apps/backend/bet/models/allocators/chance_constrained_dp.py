from ...constants import MAX_PER_COURSE
from ...distributor import Allocator
from ._common import as_arrays, mckp_dp, min_bid_reaching, spend_leftover, with_zero
from .expected_dp_spend import ExpectedDPSpend

import numpy as np


class ChanceConstrainedDP(Allocator):
    """A5: 중요도 상위 top 과목의 합격 확률을 level 이상으로 먼저 확보하고, 나머지는 A3 처럼 나눈다.

    전공필수·졸업 학기 과목처럼 꼭 들어야 하는 과목용. 확보가 불가능하면(예산 초과, 36 두 개) A3 로 대신한다.
    """

    def __init__(self, top: int = 2, level: float = 0.95):
        self.top, self.level = top, level
        self.name = f"A5 확률제약 DP(상위{top}, {level:.0%})"

    def allocate(self, curves, weights, caps, budget):
        weights, caps = as_arrays(weights, caps)
        floor = np.zeros(len(weights), dtype=int)
        for i in np.argsort(-weights, kind="stable")[: self.top]:
            floor[i] = min_bid_reaching(curves[i], self.level, int(caps[i])) or 0
        if floor.sum() > budget or (floor == MAX_PER_COURSE).sum() > 1:
            return ExpectedDPSpend().allocate(curves, weights, caps, budget)
        value = weights[:, None] * with_zero(curves)
        for i in range(len(weights)):
            value[i, : floor[i]] = -1e9          # 확보한 하한보다 적게 걸지 못하게 막음
        bids = mckp_dp(value, caps, budget)
        return spend_leftover(bids, curves, weights, caps, budget).tolist()
