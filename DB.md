# 소속 정보와 학교 시설 (libs/database/models/catalog.py) -----------------------------------------------

## colleges: 단과대학
	- id: Primary Key (예: engineering)
	- name: 이름
	- sort: 화면 순서

## departments: 학과
	- id: Primary Key (예: cas)
	- college_id: 단과대학
	- name: 이름
	- sort: 화면 순서

## budget_rules: 마일리지 총량 규칙
	- id: Primary Key
	- college_id: 단과대학 (학과와 둘 중 하나만)
	- department_id: 학과
	- admission_year_from: 입학 연도 시작
	- grade_from: 학년 시작
	- budget: 총량

## graduation_rules: 졸업 학점 규칙
	- id: Primary Key
	- college_id: 단과대학 (학과와 둘 중 하나만)
	- department_id: 학과
	- admission_year_from: 입학 연도 시작
	- credits: 졸업 학점

## buildings: 건물
	- id: Primary Key (예: sc-212)
	- name: 이름
	- campus: 캠퍼스
	- latitude: 위도
	- longitude: 경도

## classrooms: 강의실
	- id: Primary Key
	- building_id: 건물. 온라인 수업이나 건물 위치를 모르는 곳이면 비어 있다
	- room: 호수 (예: 301, B105). 건물이 비면 원본 표기 (예: 동영상콘텐츠, 골프장)
	- name: 이름 (예: 대우관 301, 실시간온라인)
	- allows_overlap: 이 강의실의 수업 시간은 다른 수업과 겹쳐도 수강신청이 된다 (동영상콘텐츠, 동영상(중복수강가능))

## anchors: 기준 위치 (정문, 동문 등)
	- id: Primary Key
	- campus: 캠퍼스
	- name: 이름
	- latitude: 위도
	- longitude: 경도

# 과목과 마일리지 기록 (과목: libs/database/models/catalog.py, 신청 기록: libs/database/models/mileage.py) -----------------------------------------------

## semesters: 학기
	- semester: 학기 번호 (예: 4051)
	- year: 연도
	- term: 학기 (1, 2)

## classifications: 이수구분
	- id: Primary Key
	- name: 이수구분 (예: 전필)

## areas: 대학교양 세부 영역
	- id: Primary Key
	- name: 영역 (문학과예술, 인간과역사 등)

## offering_units: 개설 단위
	- id: Primary Key
	- college_id: 단과대학 (없으면 비움)
	- department_id: 학과 (없으면 비움)
	- name: 개설 단위 이름

## professors: 교수
	- id: Primary Key
	- name: 이름

## course_codes: 학정 번호 (학기와 상관없는 과목 번호. 예측기, 고른 과목, 시간표가 이 번호를 쓴다)
	- id: Primary Key
	- code: 학정 번호 (예: KOR1001)

## courses: 학기별 과목 ((학기, 학정 번호, 분반, 실습 분반) 하나에 한 줄. 편람의 폐강이 아닌 모든 실습 분반. 폐강 분반은 예전에 넣은 것만 남아 있다)
	- id: Primary Key
	- course_code_id: 학정 번호
	- title: 과목명
	- semester: 학기
	- division: 분반
	- practice_division: 실습 분반 (편람의 학정번호-분반-실습분반 의 마지막 번호. 없으면 0. 예전 레포 데이터에서 온 분반은 0)
	- area_id: 대학교양 세부 영역
	- credits: 학점 (실수. 0.5 학점 과목이 있다)
	- capacity: 정원. 마일리지 결과가 없으면 NULL
	- max_mileage: 마일리지 상한. 마일리지 결과가 없으면 NULL
	- major_quota: 전공자 정원 (명). 마일리지 결과가 없으면 NULL

## course_offerings: 과목의 개설 목록 (교차 개설이면 여러 행. 같은 수업을 여러 개설 단위가 연다)
	- course_id: 교과 아이디
	- offering_unit_id: 개설 단위
	- classification_id: 그 개설 단위에서의 이수구분
	- sort: 순서 (0 이 대표. 예측기가 과목 특징으로 쓰는 값)

## course_target_grades: 과목 대상 학년
	- course_id: 교과 아이디
	- grade: 학년 (0 은 전 학년)

## course_professor: 강의 교수자
	- course_id: 교과 아이디
	- professor_id: 교수 아이디

## course_grade_quotas: 분반의 학년 정원
	- course_id: 교과 아이디
	- grade: 학년
	- quota: 정원 (0 이면 없음)

## course_times: 분반의 수업 시간과 강의실
	- course_id: 교과 아이디
	- day: 요일 (0 = 월)
	- period: 교시
	- classroom_id: 강의실

## bids: 신청 기록
	- id: Primary Key
	- course_id: 교과 아이디
	- grade: 학년
	- is_in_major: 전공자
	- mileage: 건 마일리지
	- requested: 신청 과목 수
	- is_graduate: 졸업·수료 신청
	- is_first: 초수강
	- is_registered: 합격
	- credit_completion_rate: 총 이수 비율
	- earned_bef_per_allowed: 직전 학기 이수 비율

# 계정과 학생 입력 (libs/database/models/ 의 account, semester, planning, timetable) -----------------------------------------------

## users: 학생 계정
	- id: Primary Key (uuid)
	- email: 연세 이메일
	- email_verified_at: 메일 인증 코드를 처음 맞힌 시각
	- created_at: 가입 시각

## profiles: 내 정보
	- user_id: 계정
	- department_id: 학과
	- admission_year: 입학 연도
	- grade: 학년 (5 는 5학년 이상)
	- mileage_budget: 마일리지 총량
	- mileage_budget_edited: 편람 기준과 다르게 고쳤는가
	- updated_at: 고친 시각

## profile_majors: 이중전공·부전공
	- user_id: 계정
	- department_id: 학과
	- kind: double, minor
	- sort: 순서

## auth_sessions: 로그인 세션
	- token_hash: 토큰 해시
	- user_id: 계정
	- created_at: 만든 시각
	- expires_at: 만료 시각

## email_codes: 메일 인증 코드 (이메일 하나에 하나. 맞히면 지운다)
	- email: 연세 이메일
	- code_hash: (이메일, 코드) 의 SHA-256 해시
	- purpose: sign_up(가입), log_in(로그인)
	- attempts: 틀린 횟수
	- sent_at: 보낸 시각
	- expires_at: 만료 시각

## semester_statuses: 이번 학기 정보
	- user_id: 계정
	- semester: 학기
	- grade: 학년
	- is_graduate: 졸업·수료 신청
	- earned_credits: 총 이수 학점
	- prev_earned_credits: 직전 학기 이수 학점
	- prev_allowed_credits: 직전 학기 신청 가능 학점
	- max_credits: 이번 학기 최대 수강 학점
	- updated_at: 고친 시각

## semester_courses: 고른 과목
	- user_id: 계정
	- semester: 학기
	- course_code_id: 학정 번호
	- title: 과목명
	- level: required, wanted, optional, excluded
	- is_retake: 재수강
	- sort: 순서

## semester_areas: 고른 영역
	- user_id: 계정
	- semester: 학기
	- area: 이수구분 약칭 (예: 대교)
	- count: 과목 수
	- sort: 순서

## semester_preferences: 시간 조건과 우선순위
	- user_id: 계정
	- semester: 학기
	- time_slots: 시간 칸 조건 (blocked, avoid, prefer)
	- free_days: 공강 요일
	- keep_meal_time: 식사 시간 비우기
	- max_classes_per_day: 하루 최대 수업 수
	- max_consecutive: 연강 제한
	- priorities: 중요한 순서
	- anchor: 모으고 싶은 캠퍼스 쪽 (front, back)
	- allocation: 마일리지 배분 경향 (top_first, balanced)
	- updated_at: 고친 시각

## semester_timetables: 시간표
	- id: Primary Key
	- user_id: 계정
	- semester: 학기
	- name: 이름 (예: 1안 수정)
	- sections: 분반 목록 (과목, 분반, 출처, 건 마일리지)
	- candidate: 시작한 후보 번호
	- confirmed: 마일리지 배분 단계로 넘겼는가
	- created_at: 만든 시각
	- updated_at: 고친 시각
