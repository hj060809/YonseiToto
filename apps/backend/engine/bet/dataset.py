from dataclasses import dataclass, replace

# 기준 학생(Student.standard)의 동점 조건. 이수 비율 두 가지는 2023-2~2026-1 전체 신청 기록의 중앙값
STANDARD_REQUESTED = 6
STANDARD_COMPLETION_RATE = 0.5794
STANDARD_EARNED_RATE = 0.9211

@dataclass
class Choice:
    course_code: int    # 학정 번호 (번호표 번호)
    division: int       # 분반 (1000 미만)
    isInMajor: bool     # 해당 과목 전공자인가?
    weight: float       # 얼마나 중요한가?
    isFirst: bool       # 이 과목 초수강인가? (재수강이면 False)

@dataclass
class Student:
    grade: int
    budget: int
    choices: list[Choice]
    requested: int              # 이번 학기 신청 과목 수 (6 초과는 6 과 같게 친다)
    isGraduate: bool            # 졸업/수료 신청 여부
    creditCompletionRate: float # 총이수학점/졸업이수학점
    earnedBefPerAllowed: float  # 직전학기이수학점/학기당수강가능학점

    @classmethod
    def standard(cls, grade: int, budget: int, choices: list[Choice]) -> "Student":
        """동점 조건을 기준 학생으로 채운 Student.

        기준 학생 = 6과목 신청, 졸업·수료 신청 아님, 모든 과목 초수강, 이수 비율 두 가지는 전체 신청자 중앙값.
        choices 의 isFirst 는 True 로 바꾼 복사본을 쓴다.
        """
        return cls(grade=grade, budget=budget, choices=[replace(c, isFirst=True) for c in choices],
                   requested=STANDARD_REQUESTED, isGraduate=False,
                   creditCompletionRate=STANDARD_COMPLETION_RATE, earnedBefPerAllowed=STANDARD_EARNED_RATE)

@dataclass
class Bid:
    course_code: int    # 학정 번호 (번호표 번호)
    division: int       # 분반 (1000 미만)
    grade: int          # 학년 (5 이상, 결측치는 4)
    isInMajor: bool     # 해당 과목 전공자인가?
    mileage: int        # 베팅한 마일리지
    requested: int      # 신청 과목 수
    isGraduate: bool    # 졸업/수료 신청 여부
    isFirst: bool       # 초수강 여부
    isRegistered: bool  # 합격 여부
    creditCompletionRate: float # 총이수학점/졸업이수학점
    earnedBefPerAllowed: float  # 직전학기이수학점/학기당수강가능학점

@dataclass
class Course:
    course_code: int    # 학정 번호 (번호표 번호)
    division: int       # 분반 (1000 미만)
    title: str          # 과목명
    credits: int        # 학점
    targetGrade: tuple[int] # 과목 대상 학년
    classification: int # 이수구분 (번호표 번호). 교차 개설이면 대표 개설 학과의 값
    college: int        # 개설대학 (번호표 번호). 대표 개설 학과의 단과대학
    departure: int      # 학과 (번호표 번호). 교차 개설이면 대표 개설 학과
    capacity: int       # 정원
    maxMileage: int     # 이 과목에 걸 수 있는 최대 마일리지
    majorQuota: int             # 전공자 정원 (명)
    gradeQuotas: dict[int, int] # 학년(1~4) → 학년별 정원, 0은 학년 정원 없음
    departures: tuple[int, ...] = ()  # 이 과목을 연 모든 학과 (교차 개설). 학생의 전공자 판정용
    professors: tuple[int, ...] = ()  # 담당 교수 번호. 모르면 빈 튜플 (Context 모델이 교수 변경 판정에 쓴다)
    times: tuple[tuple[int, int], ...] = ()  # 강의 시간 (요일 0=월..6=일, 교시). 모르면 빈 튜플

@dataclass
class MileageDataset:
    semester: int               # 학기 번호
    bids: list[Bid]             # 개별 신청 데이터
    courses: list[Course]       # 수강 과목 데이터

    def lowest_possible_mileage(self, course_code: int, division: int,
                                grade: int, is_in_major: bool) -> int | None:
        """이 학기 해당 분반에서, 주어진 학년·전공 여부의 학생이 합격할 가능성이 있었던 최소 마일리지.

        "가능성"은 동점 조건이 가장 유리한 학생까지 포함한다는 뜻이다. 이 점수를 걸면
        반드시 붙는다는 뜻이 아니다.
        같은 조건의 신청자가 없었거나 아무도 합격하지 못했으면 None.
        """
        group = [b for b in self.bids
                 if b.course_code == course_code and b.division == division
                 and b.grade == grade and b.isInMajor == is_in_major]
        accepted = [b.mileage for b in group if b.isRegistered]
        rejected = [b.mileage for b in group if not b.isRegistered]
        if not accepted:
            return None
        if not rejected:
            return 1                # 탈락자가 없으면 신청만 해도 합격
        # 탈락자 최고점은 동점에서 이기면 합격 가능. 더 낮은 점수의 합격자가 실제로 있으면 그 점수
        return min(max(rejected), min(accepted))
