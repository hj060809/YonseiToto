"""배분기들이 함께 쓰는 계산.

curves: (K, 36) 합격 확률 곡선. curves[i, m-1] = i번째 과목에 m 마일리지를 걸 때 합격 확률.
weights: (K,) 과목별 중요도. caps: (K,) 과목별 최대 마일리지. budget: 총 마일리지.
"""
import numpy as np

from ...constants import MAX_PER_COURSE


def with_zero(curves: np.ndarray) -> np.ndarray:
    """곡선 앞에 '0 마일리지(신청 안 함) = 합격 확률 0' 열을 붙인 (K, 37) 배열. 열 번호 = 마일리지."""
    return np.hstack([np.zeros((curves.shape[0], 1)), curves])


def mckp_dp(value: np.ndarray, caps: np.ndarray, budget: int) -> np.ndarray:
    """과목마다 마일리지 하나씩 골라 가치 합을 최대로 하는 정확해 (다중선택 배낭 문제).

    value[i, m] = i번째 과목에 m 마일리지(0..36)를 걸 때 얻는 가치.
    제약: 합 ≤ budget, 과목별 ≤ caps, 36 은 한 과목에만. 같은 가치면 적게 거는 쪽을 고른다.
    반환: (K,) 과목별 마일리지.
    """
    K = value.shape[0]
    NEG = -1e18
    B = budget + 1
    # dp[i, b, u]: 앞의 i 과목에 정확히 b 를 쓰고, 36 을 이미 썼으면 u=1 일 때 최대 가치
    dp = np.full((K + 1, B, 2), NEG)
    dp[0, 0, 0] = 0.0
    choice = np.zeros((K, B, 2), dtype=int)
    for i in range(K):
        best = np.full((B, 2), NEG)
        arg = np.zeros((B, 2), dtype=int)
        for m in range(0, int(caps[i]) + 1):
            for u in range(2):
                uu = u - (1 if m == MAX_PER_COURSE else 0)
                if uu < 0:
                    continue
                cand = np.full(B, NEG)
                cand[m:] = dp[i, : B - m, uu] + value[i, m]
                better = cand > best[:, u] + 1e-12
                best[better, u] = cand[better]
                arg[better, u] = m
        dp[i + 1], choice[i] = best, arg
    b, u = np.unravel_index(np.argmax(dp[K]), dp[K].shape)
    bids = np.zeros(K, dtype=int)
    for i in range(K - 1, -1, -1):
        m = choice[i, b, u]
        bids[i] = m
        u -= 1 if m == MAX_PER_COURSE else 0
        b -= m
    return bids


def spend_leftover(bids: np.ndarray, curves: np.ndarray, weights: np.ndarray, caps: np.ndarray,
                   budget: int) -> np.ndarray:
    """남은 마일리지를 1점씩, 합격 확률이 가장 많이 오르는 과목에 더한다. 같으면 중요도 큰 과목.

    떨어진 과목에 건 마일리지도, 남긴 마일리지도 돌려받지 못하므로 남김없이 쓰는 것이 손해일 일이 없다.
    """
    bids = bids.copy()
    p = with_zero(curves)
    while bids.sum() < budget:
        gain = np.full(len(bids), -1.0)
        for i in range(len(bids)):
            nxt = bids[i] + 1
            if nxt > caps[i]:
                continue
            if nxt == MAX_PER_COURSE and (bids == MAX_PER_COURSE).sum() >= 1:
                continue
            gain[i] = weights[i] * (p[i, nxt] - p[i, bids[i]]) + 1e-6 * weights[i]
        if gain.max() < 0:
            break
        bids[np.argmax(gain)] += 1
    return bids


def min_bid_reaching(curve: np.ndarray, level: float, cap: int) -> int | None:
    """합격 확률이 level 이상이 되는 최소 마일리지 (cap 을 넘지 않음). 어디서도 못 닿으면 None."""
    ok = np.where(curve >= level)[0]
    return min(int(ok[0] + 1), cap) if len(ok) else None


def as_arrays(weights, caps) -> tuple[np.ndarray, np.ndarray]:
    return np.asarray(weights, float), np.asarray(caps, int)
