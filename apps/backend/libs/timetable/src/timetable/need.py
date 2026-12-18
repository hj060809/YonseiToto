"""필요도: 이 학생에게 이번 학기에 이 과목이 얼마나 필요한가 (0~1). 학점을 채울 과목을 고르는 데 쓴다.

수강 이력을 받지 않으므로 현 학년보다 아래 학년만 대상인 과목은 들은 것으로 친다 (taken).
4학년보다 위 학년(초과 학기)은 4학년으로 본다. 대상 학년에 5·6학년이 있는 과목(약학 등)은 그 학년 그대로 본다.

필요도 = 0.35 × 학년 적합 + 0.25 × 과목 종류 + 0.25 × 또래 + 0.15 × 이번 학기에만 열림
    학년 적합   0.7 × 대상 학년 + 0.3 × 학정번호 단위
                대상 학년: 내 학년이 들어 있으면 1, 전학년이면 0.6, 위 학년 과목이면 0.3
                학정번호 단위 (KOR3301 의 3): 내 학년(4 이상은 4)과 한 단계 다를 때마다 0.3 씩 뺀다. 모르면 0.5
    과목 종류   필수(전필·전기 등) 1, 그 밖의 내 전공 0.6, 교양 0.5, 그 밖 0.2
    또래        지난 신청자 중 내 학년 비율. 내 전공 과목은 내 학년 전공자 비율 (0~1)
    이번 학기에만 열림   지난 기록에서 이번 학기와 같은 학기(1학기·2학기)에만 열렸으면 1
비중은 첫 버전의 정한 값이다. 과거 학기로 맞혀 보고 고친다.
"""
from dataclasses import dataclass

KINDS = {"required": 1.0, "major": 0.6, "general": 0.5, "other": 0.2}


@dataclass(frozen=True)
class CourseFacts:
    """과목 하나에 대해 서비스가 DB 에서 모은 사실."""
    target_grades: frozenset[int]   # 대상 학년. 0 = 전학년
    level: int                      # 학정번호 단위 1~4. 모르면 0
    kind: str                       # KINDS 의 키
    peer: float                     # 지난 신청자 중 내 학년 (내 전공 과목이면 내 학년 전공자) 비율
    once_a_year: bool               # 이번 학기와 같은 학기에만 열렸다


def _grade(facts: CourseFacts, grade: int) -> int:
    return grade if grade in facts.target_grades else min(grade, 4)


def taken(facts: CourseFacts, grade: int) -> bool:
    """현 학년보다 아래 학년만 대상인 과목. 들은 것으로 친다."""
    grades = facts.target_grades - {0}
    return bool(grades) and 0 not in facts.target_grades and max(grades) < _grade(facts, grade)


def need(facts: CourseFacts, grade: int) -> float:
    if taken(facts, grade):
        return 0.0
    grade, grades = _grade(facts, grade), facts.target_grades - {0}
    if grade in grades:
        target = 1.0
    elif not grades:
        target = 0.6
    else:
        target = 0.3
    level = max(0.0, 1 - 0.3 * abs(facts.level - min(grade, 4))) if facts.level else 0.5
    fit = 0.7 * target + 0.3 * level
    return 0.35 * fit + 0.25 * KINDS[facts.kind] + 0.25 * facts.peer + 0.15 * facts.once_a_year


def major_share(grade: int) -> tuple[float, float]:
    """한 학기 학점 중 내 전공 학점 비율의 범위. 전공만 몰아 듣거나 교양만 듣지 않게 한다.

    2학년 이상은 30~70% (6과목이면 전공 2~4과목). 1학년은 전공기초가 적어 0~50%. 첫 버전의 정한 값이다.
    """
    return (0.0, 0.5) if grade <= 1 else (0.3, 0.7)
