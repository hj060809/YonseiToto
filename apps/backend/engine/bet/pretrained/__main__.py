"""백테스트 상위 5개 Distributor 를 백엔드 DB 의 모든 학기로 학습해 이 폴더(bet/pretrained)에 저장한다.

실행 (저장소 최상위에서)
    python -m bet.pretrained                # 같은 비중 Ensemble
    python -m bet.pretrained --calibrated   # 같은 비중 Ensemble + 신청자 기준 확률 보정, 계단 함수 (몇 배 느림)
    python -m bet.pretrained --calibrated-logistic   # 같은 비중 Ensemble + 신청자 기준 로지스틱 보정 (몇 배 느림)
    python -m bet.pretrained --demand-bid   # 수요·입찰 분포 모델 (DemandBid) 하나
    python -m bet.pretrained --learned      # 비중 학습한 Ensemble (보정 없음). 학습한 비중을 출력한다
    python -m bet.pretrained --context      # Context: 맥락 특성 Ensemble + 학습한 동점 승률 q(k)

상위 5개 (이전 백테스트: 2025-2·2026-1, 학기당 가상 장바구니 500개, 효용 ÷ 사후 최적)
    곡선 모델은 모두 Ensemble(EmpBayes + OrdinalGBM + Structural), 같은 비중
    배분기                          효용/사후 최적
    A6 분산페널티 DP                0.911
    A5 확률제약 DP(상위2, 95%)      0.911
    A2 기대효용 DP                  0.910
    A3 DP+남김없이                  0.910
    A7 그림자가격(라그랑주)         0.908
    (이 순위는 동점 조건 반영 전 모델 기준이다)

다섯 개가 곡선 모델이 같으므로 곡선 모델은 한 번만 학습하고 배분기만 바꿔 저장한다.
저장 파일은 각각 학습한 곡선 모델을 통째로 담아 서로 독립적이다. 같은 이름의 파일은 덮어쓴다.
불러오기: Distributor.load("bet/pretrained/<파일 이름>.joblib")
"""
import argparse
from pathlib import Path

from ..data.loader import load
from ..distributor import Distributor
from ..models.allocators import ChanceConstrainedDP, ExpectedDP, ExpectedDPSpend, ShadowPrice, VariancePenaltyDP
from ..models.curves import Calibrated, Context, DemandBid, EmpBayes, Ensemble, OrdinalGBM, Structural

PRETRAINED_DIR = Path(__file__).parent

TOP_ALLOCATORS = [VariancePenaltyDP(), ChanceConstrainedDP(), ExpectedDP(), ExpectedDPSpend(), ShadowPrice()]


def main() -> None:
    parser = argparse.ArgumentParser(description="상위 5개 Distributor 학습·저장")
    parser.add_argument("--calibrated", action="store_true", help="같은 비중 Ensemble 을 신청자 기준으로 보정")
    parser.add_argument("--demand-bid", action="store_true", help="수요·입찰 분포 모델(DemandBid)로 학습")
    parser.add_argument("--learned", action="store_true", help="비중 학습한 Ensemble 로 학습 (보정 없음)")
    parser.add_argument("--calibrated-logistic", action="store_true",
                        help="같은 비중 Ensemble 을 신청자 기준 로지스틱 보정")
    parser.add_argument("--context", action="store_true",
                        help="Context (맥락 특성 Ensemble + 학습한 동점 승률 q(k))")
    args = parser.parse_args()

    history = load()
    if args.context:
        curve_model = Context()
    elif args.demand_bid:
        curve_model = DemandBid()
    elif args.calibrated_logistic:
        curve_model = Calibrated(Ensemble([EmpBayes(), OrdinalGBM(), Structural()],
                                          name="Ensemble(EmpBayes+OrdinalGBM+Structural)"), method="logistic")
    elif args.learned:
        curve_model = Ensemble([EmpBayes(), OrdinalGBM(), Structural()], weights="learn",
                               name="Ensemble(EmpBayes+OrdinalGBM+Structural, learned)")
    elif args.calibrated:
        curve_model = Calibrated(Ensemble([EmpBayes(), OrdinalGBM(), Structural()],
                                          name="Ensemble(EmpBayes+OrdinalGBM+Structural)"))
    else:
        curve_model = Ensemble([EmpBayes(), OrdinalGBM(), Structural()],
                               name="Ensemble(EmpBayes+OrdinalGBM+Structural)")
    first = Distributor(curve_model, TOP_ALLOCATORS[0]).fit(history)       # 곡선 모델 학습은 여기서 한 번
    if isinstance(curve_model, Calibrated) and curve_model.method == "logistic":
        print("로지스틱 보정 (a, b):", curve_model.calibrator)
    if isinstance(curve_model, Ensemble):
        print("비중:", ", ".join(f"{m.name} {w:.2f}" for m, w in zip(curve_model.members, curve_model.weights)))
    for allocator in TOP_ALLOCATORS:
        distributor = first if allocator is TOP_ALLOCATORS[0] else Distributor(curve_model, allocator)
        distributor.trained_semesters = first.trained_semesters
        print(distributor.save(PRETRAINED_DIR))


if __name__ == "__main__":
    main()
