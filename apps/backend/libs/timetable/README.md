# timetable: 시간표 엔진

학생의 조건과 이번 학기 개설 분반을 받아 시간표 후보를 만든다.
DB 를 모른다. 분반·좌표·교수 기록은 백엔드(`apps/client/timetable/sections.py`), 학생별 값은
`apps/client/timetable/fit.py` 가 DB 에서 읽어 넘긴다.

## 구조 (`src/timetable/`)

| 파일 | 하는 일 |
| --- | --- |
| `input.py` | 요청 형식(`TimetableRequest`), 분반(`Section`), 학생별 값(`StudentFit`), 분반 단위로 가공(`resolve`) |
| `search.py` | 시간표 후보 찾기 (빔 탐색 + 학점 채우기, 점수 계산) |
| `need.py` | 필요도: 학점을 채울 과목이 이 학생에게 얼마나 필요한가. 아래 학년 과목은 들은 것으로 친다 |
| `rating.py` | 학생 선호도: 지난 마일리지 신청 기록으로 교수별 점수를 추정해 `Section.rating` 을 만든다 |
| `geo.py` | 위도·경도 → 엔진의 격자 좌표 |
| `check.py` | 학생이 직접 고친 시간표의 시간 겹침 검사 |

규칙과 점수는 각 파일 맨 위 설명에 있다. 요청 JSON 은 `REQUEST_FORMAT.md`.

## 흐름

```
백엔드: 1~4단계 저장값 → TimetableRequest, 개설 분반 → Section (rating 포함),
        학생별 값 → StudentFit (필요도, 내 전공 분반, 지난 커트라인), 학점을 채울 분반 (필요도 순)
  → resolve: 필수·제외·영역 묶음을 분반 단위로 바꾼다
  → search: 조건을 지키는 후보를 점수 순으로 top_k 개. 전공·교양 구성과 필요도로 학점을 채운다
    (상위 15개는 rescore 로 받은 bet 합격 확률로 합격 가능성을 바꾸고, 우선순위 비중만큼 점수를 고쳐 다시 줄 세운다.
     rescore 는 apps/client/mileage/service.py 의 admission_chances)
```
