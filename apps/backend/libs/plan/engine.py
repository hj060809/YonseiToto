"""시간표 엔진(engine/timetable) 불러오기.

engine 은 패키지 이름 없이 `timetable`, `bet` 을 최상위로 import 한다
(bet 의 저장된 모델 파일이 bet.* 경로를 기억해서다). 그래서 engine 폴더를 경로에 넣는다.
"""

import sys
from pathlib import Path

ENGINE_DIR = Path(__file__).resolve().parents[2] / "engine"
if str(ENGINE_DIR) not in sys.path:
    sys.path.insert(0, str(ENGINE_DIR))

from timetable import input as timetable  # noqa: E402
from timetable import search  # noqa: E402

__all__ = ["search", "timetable"]
