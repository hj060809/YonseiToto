# 시간표 추천 요청 형식 (프론트엔드 → 백엔드)

학생이 화면에서 입력해 백엔드로 보내는 데이터를 정리한다.
백엔드 쪽 형식은 `engine/timetable/input.py` 의 `TimetableRequest` 다.

## 백엔드가 채우는 것 (프론트엔드는 보내지 않는다)

- 이번 학기 개설 분반 목록 (강의 시간, 교수, 강의실·건물, 캠퍼스 포함)
- 앵커(캠퍼스 앞·뒤·왼쪽·오른쪽) 좌표
- 필수 과목 묶음의 이름 (오류 메시지·화면 표시용)
- 영역 이름 → 그 영역의 후보 과목 목록 (묶음 필수용)
- 신청 과목 수 (동점 조건). 만들어진 시간표의 과목 수로 채운다

## 표기 규칙

- 과목(학정 번호), 교수, 학과, 이수구분은 모두 **번호(정수)** 로 보낸다.
  프론트엔드는 백엔드에서 받은 목록(번호 + 이름)으로 검색 화면을 만들고, 학생이 고른 번호를 그대로 보낸다.
- 분반은 정수다. `'01'` 이 아니라 `1`.
- 시간은 `{ "day": 요일, "period": 교시 }` 다. `day` 는 0(월) ~ 5(토), `period` 는 1 부터 센다.
- `CourseRef` = `{ "course_code": 번호, "division": 분반 }`. `division` 을 빼면 그 과목의 모든 분반을 뜻한다.

## 요청 예시

```json
{
  "grade": 3,
  "budget": 72,
  "majorDepartments": [41],
  "retakeCourses": [1203],
  "isGraduate": false,
  "creditCompletionRate": 0.61,
  "earnedBefPerAllowed": 0.95,

  "constraints": {
    "required": [ { "course_code": 1860 }, { "course_code": 1872, "division": 2 } ],
    "excluded": {
      "courses": [1901],
      "professors": [88],
      "times": [ { "day": 4, "period": 1 } ]
    },
    "groups": [ { "area": "교양 A", "count": 2 } ],
    "minCredits": 15,
    "maxCredits": 18
  },

  "preferences": {
    "wanted": [ { "course": { "course_code": 1755 }, "weight": 4 } ],
    "classifications": [7],
    "professors": [102],
    "preferredTimes": [ { "day": 1, "period": 3 } ],
    "avoidTimes": [ { "day": 0, "period": 1 } ],
    "freeDays": [4],
    "keepMealTime": true,
    "maxClassesPerDay": 3,
    "maxConsecutive": 2,
    "anchor": "front",
    "priorities": ["admission", "time", "location", "free_day", "rating"],
    "allocation": "top_first"
  }
}
```

## 필드

### 학생 정보

| 필드 | 필수 여부 | 화면 입력 | 비면 |
| --- | --- | --- | --- |
| `grade` | 필수 | 학년 선택 | — |
| `budget` | 필수 | 총 마일리지 (보통 72, 소속에 따라 76) | — |
| `majorDepartments` | 권장 | 내 학과·복수전공 선택 | 모든 과목을 비전공으로 계산 |
| `retakeCourses` | 선택 | 재수강할 과목 검색 | 모두 초수강 |
| `isGraduate` | 선택 | 졸업·수료 신청 여부 체크박스 (로그인 연동 시 자동) | 기준 학생 값 (신청 안 함) |
| `creditCompletionRate` | 선택 | 총이수학점 ÷ 졸업이수학점 (로그인 연동 시 자동) | 기준 학생 값 (전체 신청자 중앙값) |
| `earnedBefPerAllowed` | 선택 | 직전학기 이수학점 ÷ 학기당 수강가능학점 (로그인 연동 시 자동) | 기준 학생 값 (전체 신청자 중앙값) |

`isGraduate`, `creditCompletionRate`, `earnedBefPerAllowed` 는 동점 조건이다. 같은 마일리지를 건 사람끼리는
이 값들로 합격 순서가 정해지므로, 정확히 넣을수록 합격 확률이 정확해진다.

### 보장할 것 (`constraints`)

어기는 시간표는 후보에서 뺀다.

| 필드 | 필수 여부 | 화면 입력 | 비면 |
| --- | --- | --- | --- |
| `required` | 선택 | 꼭 들을 과목 검색. 분반을 고르거나 "아무 분반" | 없음 |
| `excluded.courses` | 선택 | 제외할 과목 검색 | 없음 |
| `excluded.professors` | 선택 | 제외할 교수 검색 | 없음 |
| `excluded.times` | 선택 | 시간표 격자에서 수업 불가 칸 칠하기 | 없음 |
| `groups` | 선택 | 영역 선택 + 그 영역에서 들을 과목 수 | 없음 |
| `minCredits`, `maxCredits` | 선택 | 학점 범위 슬라이더 | 0 ~ 18 |

### 선호하는 것 (`preferences`)

어겨도 후보에서 빼지 않고, 시간표 점수만 낮춘다.

| 필드 | 필수 여부 | 화면 입력 | 비면 |
| --- | --- | --- | --- |
| `wanted` | 사실상 필수 | 듣고 싶은 과목 검색 + 별점(중요도, 클수록 중요) | 필수 과목만으로 시간표를 만든다 |
| `classifications` | 선택 | 선호하는 이수구분 체크박스 | 없음 |
| `professors` | 선택 | 듣고 싶은 교수 검색 | 없음 |
| `preferredTimes` | 선택 | 시간표 격자 칠하기 (선호) | 없음 |
| `avoidTimes` | 선택 | 시간표 격자 칠하기 (회피) | 없음 |
| `freeDays` | 선택 | 공강 요일 토글. 그 요일 전체를 회피 시간대로 본다 | 없음 |
| `keepMealTime` | 선택 | 식사 시간 확보 스위치 | 끔 |
| `maxClassesPerDay` | 선택 | 하루 최대 수업 수 | 제한 없음 |
| `maxConsecutive` | 선택 | 연강 제한 (연속 수업 교시 수) | 제한 없음 |
| `anchor` | 선택 | 캠퍼스 지도에서 수업을 모으고 싶은 쪽: `front`(앞), `back`(뒤), `left`(왼쪽), `right`(오른쪽) | 어디든 |
| `priorities` | 선택 | 다섯 항목을 끌어서 중요한 순서로 정렬 | 아래 기본 순서 |
| `allocation` | 선택 | 마일리지 배분 경향 두 개 중 선택 | `top_first` |

`priorities` 의 항목 (기본 순서대로):

| 값 | 뜻 |
| --- | --- |
| `admission` | 수강 가능성 (합격 확률) |
| `rating` | 학생 선호도 (교수의 지난 마일리지 신청 쏠림으로 추정) |
| `location` | 위치. 순위가 높을수록 강의실이 가까이 모인다. `anchor` 가 있으면 그 쪽으로 모인다 |
| `time` | 선호 시간대 |
| `free_day` | 공강 |

`allocation` 값:

| 값 | 화면 문구 예시 | 뜻 |
| --- | --- | --- |
| `balanced` | 골고루 붙기 | 중요도 × 합격 확률의 합이 가장 크게 배분 |
| `top_first` | 중요한 과목 확실히 | 중요도가 높은 과목의 합격 확률을 먼저 확보 |

## 아직 맞춰야 할 것

- **영역 묶음:** `groups` 는 프론트엔드가 `{ "area": 영역 이름, "count": 개수 }` 로 보낸다.
  그런데 `input.py` 의 `RequiredGroup` 은 지금 후보 과목 목록(`candidates`)을 받게 되어 있다.
  영역 이름을 후보 과목 목록으로 바꾸는 단계와, 영역 → 과목 목록 데이터가 필요하다.
- **영역 이름 표기:** 지금 2단계 화면은 이수구분 약칭(예: `대교`, `전선`)을 영역 이름으로 저장한다
  (`semester_areas` 표). 전공 이수구분(`전필`, `전기`, `전선`, `MR`, `ME`)은 내 전공 학과가 연 과목만 뜻한다.
  대학교양 세부 영역 데이터가 생기면 바꾼다.
- **강의 시간·강의실 데이터:** 시간표 탐색과 위치 점수에 필요한데 아직 수집하지 않았다
  (`engine/bet/DATA_TO_COLLECT.md`).
