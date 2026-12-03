from ...distributor import Allocator
from ._common import as_arrays, mckp_dp, spend_leftover, with_zero


class ExpectedDPSpend(Allocator):
    """A3: A2(기대효용 최대화) 후, 남은 마일리지를 합격 확률이 가장 많이 오르는 곳에 모두 쓴다."""
    name = "A3 DP+남김없이"

    def allocate(self, curves, weights, caps, budget):
        weights, caps = as_arrays(weights, caps)
        bids = mckp_dp(weights[:, None] * with_zero(curves), caps, budget)
        return spend_leftover(bids, curves, weights, caps, budget).tolist()
