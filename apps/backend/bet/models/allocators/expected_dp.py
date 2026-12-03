from ...distributor import Allocator
from ._common import as_arrays, mckp_dp, with_zero


class ExpectedDP(Allocator):
    """A2: Σ 중요도 × 합격 확률 이 최대가 되는 배분의 정확해.

    같은 값이면 적게 거는 쪽을 골라서 마일리지가 남을 수 있다 (기존 도구와 같은 정책).
    """
    name = "A2 기대효용 DP"

    def allocate(self, curves, weights, caps, budget):
        weights, caps = as_arrays(weights, caps)
        return mckp_dp(weights[:, None] * with_zero(curves), caps, budget).tolist()
