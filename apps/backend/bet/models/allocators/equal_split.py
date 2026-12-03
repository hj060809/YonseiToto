from ...distributor import Allocator
from ._common import as_arrays, spend_leftover

import numpy as np


class EqualSplit(Allocator):
    """A0: 총 마일리지를 과목 수로 똑같이 나눈다. 합격 확률을 쓰지 않는 기준선.

    과목 상한에 막혀 남은 마일리지는 중요도 큰 과목부터 1점씩 더한다.
    """
    name = "A0 균등"

    def allocate(self, curves, weights, caps, budget):
        weights, caps = as_arrays(weights, caps)
        bids = np.minimum(np.full(len(weights), budget // len(weights)), caps).astype(int)
        return spend_leftover(bids, np.ones_like(curves), weights, caps, budget).tolist()
