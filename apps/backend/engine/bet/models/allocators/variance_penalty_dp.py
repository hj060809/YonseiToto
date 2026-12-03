from ...distributor import Allocator
from ._common import as_arrays, mckp_dp, spend_leftover, with_zero


class VariancePenaltyDP(Allocator):
    """A6: Σ [중요도 × 합격 확률 − lam × 중요도² × 합격 확률 × (1 − 합격 확률) ÷ 최대 중요도] 를 최대화.

    뒤의 항은 결과가 운에 따라 들쭉날쭉한 정도(분산)에 대한 벌점이다. 과목 결과가 서로 독립이면
    전체 분산이 과목별 합으로 나뉘어 A3 와 같은 방식으로 풀린다.
    """

    def __init__(self, lam: float = 0.5):
        self.lam = lam
        self.name = "A6 분산페널티 DP"

    def allocate(self, curves, weights, caps, budget):
        weights, caps = as_arrays(weights, caps)
        p = with_zero(curves)
        w = weights[:, None]
        value = w * p - self.lam * w ** 2 * p * (1 - p) / max(weights.max(), 1)
        bids = mckp_dp(value, caps, budget)
        return spend_leftover(bids, curves, weights, caps, budget).tolist()
