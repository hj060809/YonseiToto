from ...constants import MAX_PER_COURSE
from ...distributor import Allocator
from ._common import as_arrays, spend_leftover, with_zero

import numpy as np


class ShadowPrice(Allocator):
    """A7: '마일리지 1점의 가치' λ 를 정하고, 과목마다 따로 (중요도 × 합격 확률 − λ × 마일리지) 가 최대인 마일리지를 고른다.

    합이 총 마일리지에 맞도록 λ 를 이분 탐색한다 (라그랑주 쌍대).
    근거: Balseiro & Gur (2019) 예산 페이싱, Kovenock & Roberson 의 블로토 게임 분석.
    """
    name = "A7 그림자가격(라그랑주)"

    def __init__(self, iters: int = 40):
        self.iters = iters

    def allocate(self, curves, weights, caps, budget):
        weights, caps = as_arrays(weights, caps)
        p = with_zero(curves)
        ms = np.arange(p.shape[1])

        def pick(lam):
            b = np.zeros(len(weights), dtype=int)
            for i in range(len(weights)):
                c = int(caps[i]) + 1
                b[i] = int(np.argmax(weights[i] * p[i, :c] - lam * ms[:c]))
            if (b == MAX_PER_COURSE).sum() > 1:          # 36 이 둘 이상이면 중요도 낮은 쪽을 35로
                idx = np.where(b == MAX_PER_COURSE)[0]
                keep = idx[np.argmax(weights[idx])]
                b[idx[idx != keep]] = MAX_PER_COURSE - 1
            return b

        lo, hi = 0.0, float(weights.max())
        best = pick(hi)
        for _ in range(self.iters):
            mid = (lo + hi) / 2
            b = pick(mid)
            if b.sum() <= budget:
                best, hi = b, mid
            else:
                lo = mid
        return spend_leftover(best, curves, weights, caps, budget).tolist()
