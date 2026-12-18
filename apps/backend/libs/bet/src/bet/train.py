"""곡선 모델 하나를 학습해 상위 5개 배분기와 하나씩 묶어 pretrained/ 에 저장한다 (apps/cli 의 bet-train).

곡선 모델 (CURVES)
    ensemble              같은 비중 Ensemble(EmpBayes + OrdinalGBM + Structural)
    calibrated            ensemble + 신청자 기준 확률 보정, 계단 함수 (몇 배 느림)
    calibrated-logistic   ensemble + 신청자 기준 로지스틱 보정 (몇 배 느림)
    learned               비중을 학습한 Ensemble (보정 없음)
    demand-bid            수요·입찰 분포 모델 (DemandBid) 하나
    context               Context: 맥락 특성 Ensemble + 학습한 동점 승률 q(k)

상위 5개 배분기 (이전 백테스트: 2025-2·2026-1, 학기당 가상 장바구니 500개, 효용 ÷ 사후 최적.
동점 조건 반영 전 모델 기준)
    A6 분산페널티 DP 0.911, A5 확률제약 DP(상위2, 95%) 0.911, A2 기대효용 DP 0.910,
    A3 DP+남김없이 0.910, A7 그림자가격(라그랑주) 0.908

곡선 모델은 한 번만 학습하고 배분기만 바꿔 저장한다. 파일마다 학습한 곡선 모델을 통째로 담아 서로 독립적이다.
같은 이름의 파일은 덮어쓴다. 불러오기: Distributor.load(pretrained/<파일 이름>.joblib)
"""
from pathlib import Path

from .dataset import MileageDataset
from .distributor import CurveModel, Distributor
from .models.allocators import ChanceConstrainedDP, ExpectedDP, ExpectedDPSpend, ShadowPrice, VariancePenaltyDP
from .models.curves import Calibrated, Context, DemandBid, EmpBayes, Ensemble, OrdinalGBM, Structural

PRETRAINED_DIR = Path(__file__).parent / "pretrained"

TOP_ALLOCATORS = [VariancePenaltyDP(), ChanceConstrainedDP(), ExpectedDP(), ExpectedDPSpend(), ShadowPrice()]


def _ensemble(**kwargs) -> Ensemble:
    return Ensemble([EmpBayes(), OrdinalGBM(), Structural()], **kwargs)


CURVES = {
    "ensemble": lambda: _ensemble(name="Ensemble(EmpBayes+OrdinalGBM+Structural)"),
    "calibrated": lambda: Calibrated(_ensemble(name="Ensemble(EmpBayes+OrdinalGBM+Structural)")),
    "calibrated-logistic": lambda: Calibrated(_ensemble(name="Ensemble(EmpBayes+OrdinalGBM+Structural)"),
                                              method="logistic"),
    "learned": lambda: _ensemble(weights="learn", name="Ensemble(EmpBayes+OrdinalGBM+Structural, learned)"),
    "demand-bid": DemandBid,
    "context": Context,
}


def train(history: list[MileageDataset], curve: str = "ensemble",
          directory: Path = PRETRAINED_DIR) -> tuple[CurveModel, list[Path]]:
    """(학습한 곡선 모델, 저장한 파일들)."""
    curve_model = CURVES[curve]()
    first = Distributor(curve_model, TOP_ALLOCATORS[0]).fit(history)       # 곡선 모델 학습은 여기서 한 번
    paths = []
    for allocator in TOP_ALLOCATORS:
        distributor = first if allocator is TOP_ALLOCATORS[0] else Distributor(curve_model, allocator)
        distributor.trained_semesters = first.trained_semesters
        paths.append(distributor.save(directory))
    return curve_model, paths
