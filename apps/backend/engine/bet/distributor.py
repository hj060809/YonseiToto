import re
from pathlib import Path

import joblib
import numpy as np
from typing import TYPE_CHECKING
from abc import ABC, abstractmethod

if TYPE_CHECKING:
    from .dataset import MileageDataset, Course, Student

MAX_ALLOCATABLE = 36   # 합격 확률 곡선의 길이 (m = 1..36)
ALLOCATABLE_RANGE = np.arange(1, MAX_ALLOCATABLE + 1)

class CurveModel(ABC):
    """행 → 합격 확률 곡선."""
    name: str = ""

    @abstractmethod
    def preprocess(self, ds: list[MileageDataset]):
        ...

    @abstractmethod
    def fit(self, ds: list[MileageDataset]) -> CurveModel:
        ...

    @abstractmethod
    def predict(self, student: Student, upcoming: list[Course], history: list[MileageDataset]) -> np.ndarray:
        "(student.choices 수, ALLOCATABLE_RANGE 길이) 만큼의 array"
        ...


class Allocator(ABC):
    """곡선 → 마일리지 배분.

    제약: Σ bids ≤ budget, 0 ≤ bids_i ≤ caps_i, 36은 한 과목에만.
    """
    name: str = ""      # 설명용 이름

    @abstractmethod
    def allocate(self, curves: np.ndarray, weights: list[float], caps: list[int], budget: int) -> list[int]:
        ...

class Distributor:
    """CurveModel + Allocator."""
    """모든 사전 예외 처리는 여기서"""

    def __init__(self, curve_model: CurveModel, allocator: Allocator):
        self.curve_model = curve_model
        self.allocator = allocator
        self.name = f"{curve_model.name}:{allocator.name}"

    def fit(self, history: list[MileageDataset]) -> Distributor:
        self.curve_model.fit(history)
        self.trained_semesters = sorted(d.semester for d in history)     # 학습에 쓴 학기 번호
        return self

    @property
    def filename(self) -> str:
        """저장 파일 이름: {곡선 모델 이름}__{배분기 클래스 이름}__{학습 첫 학기}-{마지막 학기}.joblib.

        파일 이름에 쓸 수 없는 글자(공백, : 등)는 '_' 로 바꾼다.
        """
        stem = f"{self.curve_model.name}__{type(self.allocator).__name__}"
        semesters = getattr(self, "trained_semesters", None)
        if semesters:
            stem += f"__{semesters[0]}-{semesters[-1]}"
        return re.sub(r'[<>:"/\\|?*\s]', "_", stem) + ".joblib"

    def save(self, directory: str | Path) -> Path:
        """Distributor 전체(학습한 곡선 모델 + 배분기)를 directory/filename 에 저장하고 그 경로를 돌려준다.

        파일 하나에 모델 하나가 독립적으로 들어간다. 구성 모델(Ensemble 등)도 같은 파일에 들어간다.
        """
        path = Path(directory) / self.filename
        joblib.dump(self, path)
        return path

    @classmethod
    def load(cls, path: str | Path) -> Distributor:
        """save 로 저장한 파일에서 Distributor 를 복원한다.

        조건: 저장할 때와 같은 코드 위치·클래스 이름, 같은 sklearn 버전, 같은 vocabulary 번호의 데이터.
        주의: joblib 파일은 여는 순간 그 안의 코드를 실행할 수 있다. 직접 만든 파일만 연다.
        """
        distributor = joblib.load(path)
        if not isinstance(distributor, cls):
            raise TypeError(f"{path} 는 Distributor 가 아니다: {type(distributor).__name__}")
        return distributor

    def curves(self, student: Student, upcoming: list[Course], history: list[MileageDataset]) -> np.ndarray:
        raw = self.curve_model.predict(student, upcoming, history)
        return self.cap_curves(raw, self._caps(student, upcoming))

    @staticmethod
    def _caps(student: Student, upcoming: list[Course]) -> list[int]:
        max_mileage = {(c.course_code, c.division): c.maxMileage for c in upcoming}
        return [max_mileage[(choice.course_code, choice.division)] for choice in student.choices]

    @staticmethod
    def cap_curves(curves: np.ndarray, caps: list[int]) -> np.ndarray:
        """과목 상한을 넘는 m 은 걸 수 없으므로 상한에서의 값으로 고정."""
        curves = curves.copy()
        for i, c in enumerate(np.asarray(caps).astype(int)):
            curves[i, c:] = curves[i, c - 1]
        return curves
    
    def bet(self, student: Student, upcoming: list[Course],
            history: list[MileageDataset]) -> tuple[list[int], list[float]]:
        """
        student.choices 순서대로 (과목별 걸 마일리지, 그 마일리지에서의 합격 확률).
        마일리지 0 은 신청하지 않음이고, 그때 합격 확률은 0.
        """
        curves = self.curves(student, upcoming, history)
        bids = self.allocator.allocate(
            curves,
            [choice.weight for choice in student.choices],
            self._caps(student, upcoming),
            student.budget,
        )
        probabilities = [float(curves[i, m - 1]) if m > 0 else 0.0 for i, m in enumerate(bids)]
        return bids, probabilities
