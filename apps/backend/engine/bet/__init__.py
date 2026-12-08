from .dataset import Student, Choice, Course
from .distributor import Distributor
from pathlib import Path

SOTA_PATH = Path(__file__).parent / "pretrained" / "Context(EmpBayes+ContextOrdinalGBM+Structural,_TieGBM)__ChanceConstrainedDP__4046-4051.joblib"

_sota_model: Distributor | None = None

def sota_model() -> Distributor:
    """SOTA 모델을 처음 부를 때 한 번만 불러온다.

    import 할 때 바로 불러오면 bet 의 모든 명령(python -m bet.pretrained 포함)이 파일이 없을 때 실패하므로 미룬다.
    """
    global _sota_model
    if _sota_model is None:
        _sota_model = Distributor.load(path=SOTA_PATH)
    return _sota_model
