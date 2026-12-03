"""저장한 Distributor 하나를 이름으로 불러와 한 학기에 대해 성능 지표를 낸다.

실행 (저장소 최상위에서)
    python -m bet.run_test <모델 이름 일부> [--semester 4051] [--refit] [--baskets 500] [--seed 0]

    모델 이름 일부   bet/pretrained 의 .joblib 파일 이름 중 이 글자를 포함하는 것 하나. 예: ChanceConstrainedDP
    --semester      시험 학기 번호. 기본은 DB 의 마지막 학기. 그보다 앞선 학기가 과거 기록(history)이 된다
    --refit         불러온 모델을 시험 학기보다 앞선 학기로만 다시 학습한 뒤 평가한다 (파일은 그대로 둔다).
                    시험 학기가 학습에 들어간 모델은 성능이 부풀려지므로, 그때는 이 옵션을 써야 공정하다
    --baskets       의사결정 지표에 쓸 가상 장바구니 수
    --seed          가상 장바구니를 뽑는 난수 시드

정답
    시험 학기 집단(분반 × 학년 × 전공 여부)의 탈락선과 가장 앞선 탈락자의 동점 조건 (models/curves/_common.py).
    신청자가 있었고 시험 학기 과목 정보에 있는 집단만 쓴다.

지표
    곡선 품질 (낮을수록 좋음, AUC 만 높을수록 좋음)
        격자 Brier      기준 학생(Student.standard)으로 집단마다 m = 1..36 에서
                        (예측 합격 확률 − 실제로 그 점수면 합격했는지)² 의 평균
        입찰자 Brier    실제 신청 기록마다, 그 사람의 동점 조건으로 그 사람이 건 마일리지에서의
                        (예측 합격 확률 − 실제 합격 여부)² 의 평균
        입찰자 LogLoss  같은 예측의 로그 손실
        입찰자 AUC      예측 확률이 합격자와 탈락자를 얼마나 잘 가르는지
        입찰자 ECE      예측 확률을 10 구간으로 나눠 |구간 평균 예측 − 구간 실제 합격률| 을 인원 비중으로 평균

    의사결정 품질 (가상 장바구니, 학생은 기준 학생)
        장바구니 하나 = 학년 하나 + 그 학년 집단 6개 (분반이 겹치지 않게, 신청자 수에 비례해 뽑음).
        중요도는 고른 순서대로 6, 5, 4, 3, 2, 1. 총 마일리지 72.
        효용 = Σ 중요도 × 1[그 점수로 실제 합격].
        효용 ÷ 사후 최적   모든 장바구니의 효용 합 ÷ 탈락선을 미리 알았을 때의 최대 효용 합
        상위1 합격         중요도 1순위 과목에 합격한 비율
        상위2 모두 합격     1·2순위 과목에 모두 합격한 비율
        사용 마일리지       장바구니당 평균
    이전 백테스트(0.911 등)와 장바구니 뽑는 방식이 같지 않으므로 숫자를 직접 비교하지 않는다.

계산 방법
    모델의 탈락선 분포(cut_cdf)를 집단마다 한 번 예측하고, 입찰자·기준 학생마다 자기 동점 승률 q 로
    (1 − q) × P(탈락선 ≤ m − 1) + q × P(탈락선 ≤ m) 을 계산한다. 모델을 입찰자마다 따로 부르지 않기 위해서다.
    모델에 calibrate(합격 확률) 가 있으면(Calibrated) 그 결과에 씌운다. 모델의 predict 와 같은 계산이다.
"""
import argparse
import sys
from pathlib import Path

import numpy as np
from sklearn.metrics import roc_auc_score

from .data.loader import load
from .dataset import STANDARD_COMPLETION_RATE, STANDARD_EARNED_RATE, STANDARD_REQUESTED
from .distributor import ALLOCATABLE_RANGE, Distributor
from .models.allocators import ExpectedDPSpend
from .models.curves._common import (GRADES, P_APPLICANTS, P_BEST_TAIL, P_CUT, P_GRADE, P_MAJOR, P_MAX_MILEAGE,
                                    P_SECTION, bidder_win, group_cut_cdf, semester_groups, tie_win_rates,
                                    win_curves)

PRETRAINED_DIR = Path(__file__).with_name("pretrained")
BUDGET = 72
BASKET_SIZE = 6
BASKET_WEIGHTS = np.arange(BASKET_SIZE, 0, -1, dtype=float)    # 6, 5, 4, 3, 2, 1
EPS = 1e-6                                                     # LogLoss 에서 log(0) 을 피하는 값
STANDARD_TAIL = np.array([STANDARD_REQUESTED, 0, 1, STANDARD_COMPLETION_RATE, STANDARD_EARNED_RATE])

def find_model(query: str) -> Path:
    """bet/pretrained 에서 파일 이름에 query 를 포함하는 .joblib 하나. 없거나 여럿이면 목록을 보여 주고 끝낸다."""
    files = sorted(PRETRAINED_DIR.glob("*.joblib"))
    matches = [f for f in files if query in f.name]
    if len(matches) == 1:
        return matches[0]
    print(f"'{query}' 에 맞는 모델이 {len(matches)}개다. 저장된 모델:")
    for f in files:
        print("   ", f.name)
    sys.exit(1)


def beats(tail: np.ndarray, best: np.ndarray) -> np.ndarray:
    """꼬리 tail (5,) 이 각 집단의 가장 앞선 탈락자 꼬리 best (n, 5) 를 동점 순서에서 이기는가 (n,)."""
    differ = best != tail
    first = differ.argmax(axis=1)
    return differ.any(axis=1) & (tail[first] > best[np.arange(len(best)), first])


def curve_metrics(prob: np.ndarray, outcome: np.ndarray, standard: np.ndarray,
                  groups: np.ndarray) -> dict[str, float]:
    """곡선 품질 지표.

    prob, outcome: 실제 신청자마다 예측 합격 확률과 실제 합격 여부 (n,).
    standard: 기준 학생의 집단별 합격 확률 곡선 (집단 수, 36).
    """
    cut = groups[:, P_CUT]
    std_wins_tie = beats(STANDARD_TAIL, groups[:, P_BEST_TAIL])
    m = ALLOCATABLE_RANGE[None, :]
    truth = (m > cut[:, None]) | ((m == cut[:, None]) & std_wins_tie[:, None])
    out = {"격자 Brier": float(((standard - truth) ** 2).mean())}

    p, y = np.clip(prob, EPS, 1 - EPS), outcome
    out["입찰자 Brier"] = float(((p - y) ** 2).mean())
    out["입찰자 LogLoss"] = float(-(y * np.log(p) + (1 - y) * np.log(1 - p)).mean())
    out["입찰자 AUC"] = float(roc_auc_score(y, p))
    bins = np.minimum((p * 10).astype(int), 9)
    out["입찰자 ECE"] = float(sum((bins == b).sum() / len(p) * abs(p[bins == b].mean() - y[bins == b].mean())
                                for b in range(10) if (bins == b).any()))
    out["입찰자 수"] = len(p)
    return out


def decision_metrics(distributor: Distributor, standard: np.ndarray, groups: np.ndarray,
                     baskets: int, seed: int) -> dict[str, float]:
    """의사결정 품질 지표 (기준 학생). standard: 기준 학생의 집단별 곡선 (집단 수, 36)."""
    rng = np.random.default_rng(seed)
    oracle_allocator = ExpectedDPSpend()        # 계단 곡선(결과를 앎)이면 기대효용 최대 = 사후 최적
    # 기준 학생이 실제로 합격하는 최소 점수: 동점에서 이기면 탈락선, 지면 탈락선 + 1 (1 이상)
    need = np.maximum(groups[:, P_CUT] + ~beats(STANDARD_TAIL, groups[:, P_BEST_TAIL]), 1)
    utility = oracle = top1 = top2 = spent = 0.0
    for _ in range(baskets):
        grade = rng.choice(GRADES)
        candidates = np.flatnonzero(groups[:, P_GRADE] == grade)
        order = rng.choice(candidates, size=len(candidates), replace=False,
                           p=groups[candidates, P_APPLICANTS] / groups[candidates, P_APPLICANTS].sum())
        rows, seen = [], set()
        for r in order:                                              # 신청자 수에 비례한 순서에서 분반이 겹치지 않게 6개
            if groups[r, P_SECTION] not in seen:
                seen.add(groups[r, P_SECTION])
                rows.append(r)
            if len(rows) == BASKET_SIZE:
                break
        rows = np.array(rows)
        weights = BASKET_WEIGHTS[:len(rows)]
        caps = groups[rows, P_MAX_MILEAGE].astype(int).tolist()

        bids = np.array(distributor.allocator.allocate(standard[rows], weights.tolist(), caps, BUDGET))
        wins = (bids > 0) & (bids >= need[rows])
        step = Distributor.cap_curves((ALLOCATABLE_RANGE[None, :] >= need[rows][:, None]).astype(float), caps)
        best = np.array(oracle_allocator.allocate(step, weights.tolist(), caps, BUDGET))
        best_wins = (best > 0) & (best >= need[rows])

        utility += (weights * wins).sum()
        oracle += (weights * best_wins).sum()
        top1 += wins[0]
        top2 += wins[:2].all()
        spent += bids.sum()
    return {"효용 ÷ 사후 최적": utility / oracle, "상위1 합격": top1 / baskets,
            "상위2 모두 합격": top2 / baskets, "사용 마일리지": spent / baskets}


def main() -> None:
    parser = argparse.ArgumentParser(description="저장한 Distributor 의 성능 지표")
    parser.add_argument("model", help="bet/pretrained 의 파일 이름 일부")
    parser.add_argument("--semester", type=int, default=None, help="시험 학기 번호 (기본: 마지막 학기)")
    parser.add_argument("--refit", action="store_true", help="시험 학기보다 앞선 학기로만 다시 학습")
    parser.add_argument("--baskets", type=int, default=500)
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()

    path = find_model(args.model)
    distributor = Distributor.load(path)
    datasets = load()
    semester = args.semester or datasets[-1].semester
    test = next(d for d in datasets if d.semester == semester)
    history = [d for d in datasets if d.semester < semester]
    upcoming = test.courses

    print(f"모델: {path.name}")
    print(f"시험 학기: {semester}, 과거 기록: {[d.semester for d in history]}")
    if args.refit:
        distributor.fit(history)
        print("시험 학기보다 앞선 학기로 다시 학습했다")
    elif semester in getattr(distributor, "trained_semesters", []):
        print("주의: 시험 학기가 학습에 들어간 모델이라 성능이 부풀려진다. 공정하게 보려면 --refit")
    if getattr(distributor.curve_model, "method", None) == "logistic":
        print("로지스틱 보정 (a, b):", distributor.curve_model.calibrator)
    ensemble = getattr(distributor.curve_model, "base", distributor.curve_model)     # Calibrated 면 감싼 모델
    if hasattr(ensemble, "members"):
        print("앙상블 비중:", ", ".join(f"{m.name} {w:.2f}" for m, w in zip(ensemble.members, ensemble.weights)))

    # 정답: 시험 학기 집단 중 신청자가 있고 시험 학기 과목 정보에 있는 것
    groups = semester_groups(test, history)
    print(f"평가 집단: {len(groups)}개")

    model = distributor.curve_model
    calibrate = getattr(model, "calibrate", lambda p: p)             # Calibrated 면 보정 함수, 아니면 그대로
    cut_cdf = group_cut_cdf(model, groups, upcoming, history)        # 집단마다 탈락선 분포 (집단 수, 37)
    caps = groups[:, P_MAX_MILEAGE].astype(int).tolist()
    q_std = tie_win_rates(history, groups[:, P_GRADE], groups[:, P_MAJOR],
                          np.tile(STANDARD_TAIL, (len(groups), 1)))
    standard = Distributor.cap_curves(calibrate(win_curves(cut_cdf, q_std)), caps)     # 기준 학생 곡선
    prob, outcome = bidder_win(cut_cdf, groups, test, history)       # 실제 신청자마다
    prob = calibrate(prob)
    for name, value in {**curve_metrics(prob, outcome, standard, groups),
                        **decision_metrics(distributor, standard, groups, args.baskets, args.seed)}.items():
        print(f"{name:>16}: {value:.4f}" if isinstance(value, float) else f"{name:>16}: {value}")


if __name__ == "__main__":
    main()
