# 불변 정보 -----------------------------------------------

## semesters: 학기 O
	- semester: 학기 번호 (예: 4051)
	- year: 연도
	- term: 학기 (1, 2 등)

## colleges: 단과대 O
	- id: 번호
	- name: 이름

## departments: 학과 O
	- id: 번호
	- college_id: 단과대
	- name: 이름

## buildings: 건물 O
	- id: 번호
	- name: 이름
	- campus: 캠퍼스
	- latitude: 위도
	- longitude: 경도

## classrooms: 강의실
	- id: 번호
	- building_id: 건물
	- classroom_id: 강의실
	- name: 이름 (예: 대우관 301)

## anchors: 기준 위치 (정문, 후문 등) O
	- id: 번호
	- name: 이름
	- latitude: 위도
	- longitude: 경도

## graduation_rules: 학과별 졸업 학점 O
	- college_id: 단과대
	- department_id: 학과
	- admission_year_from: 입학 연도 시작
	- credits: 졸업 학점

## budget_rules: 마일리지 예산 규칙 O
	- college_id: 단과대
	- department_id: 학과
	- admission_year_from: 입학 연도 시작
	- grade_from: 학년 시작
	- budget: 예산

# 가변 정보 -----------------------------------------------

## course_info: 학기별 과목 정보
	- id: 번호
	- semester: 학기
	- code: 학정 번호 (예: CAS2101)
	- division: 분반
	- title: 과목명
	- credits: 학점
	- classification: 이수구분 (대교, 전선 등)
	- area: 대학교양 세부 영역 (문학과예술, 인간과역사 등)
	- department_id: 개설 학과
	- professor: 교수명
	- target_grades: 대상 학년
	- capacity: 정원
	- max_mileage: 마일리지 상한
	- major_quota: 전공자 정원 (명)

## course_grade_quotas: 학년별 정원
	- course_id: 과목 번호
	- grade: 학년
	- quota: 정원

## course_times: 분반의 수업 시간과 강의실
	- course_id: 과목 번호
	- day: 요일
	- period: 교시
	- classroom_id: 강의실

## bids: 마일리지 신청 기록
	- course_id: 과목 번호
	- grade: 학년
	- is_in_major: 전공자
	- mileage: 건 마일리지
	- requested: 신청 과목 수
	- is_graduate: 졸업·수료 신청
	- is_first: 초수강
	- is_registered: 합격
	- credit_completion_rate: 총 이수 비율
	- earned_bef_per_allowed: 직전 학기 이수 비율
