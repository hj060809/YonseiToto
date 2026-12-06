# 2026-2 강의 데이터 수집 방법

학교 공식 수업시간표 화면에서 2026-2의 분반, 교수, 시간, 강의실, 마일리지 결과를 받아 DB에 넣는 순서다. DB의 학기 번호는 4052다.

## 지키는 것

- 수강신청 기간에는 돌리지 않는다.
- 요청 간격 4~6초(`course/crawl.py`의 `DELAY`)를 줄이지 않는다.
- 로그인 없이 열리는 화면만 쓴다. 접속 차단 장치를 우회하지 않는다.
- 신청자 줄의 학번(`stuno`)은 받자마자 버린다. 어디에도 저장하지 않는다.

## 지금 상태 (2026-12-06)

| 항목 | 값 |
| --- | --- |
| 받은 분반 목록 | 3개: 대학교양(2019학번~)/전체, 이과대학/수학전공, 인공지능융합대학/첨단컴퓨팅학부 |
| 받은 분반 | `classes.csv` 257줄. 대학교양 목록은 200줄에서 잘렸다 |
| 마일리지 원본 | `course/raw/2026-2/mileage/` 146개 파일 |
| DB의 2026-2 과목 | 137개. 정원이나 마일리지 상한이 없는 줄은 새로 넣지 않는다 |

## 준비

- Windows의 Edge, `uv`
- `buildings.csv`와 DB의 건물 데이터. 없으면 `buildings/`에서 `uv run crawl.py`를 돌리고, `apps/backend`에서 `uv run python -m libs.catalog.load`를 돌린다.

## 순서

### 1. 분반 목록 (전체 학과)

잘린 대학교양 목록을 먼저 지운다. 목록 파일이 있으면 다시 받지 않기 때문이다.

```powershell
cd crawl/course
Remove-Item "raw/2026-2/대학교양(2019학번~)_전체.json"
uv run crawl.py --list-only 2026 2
```

- 개설학과마다 `raw/2026-2/<대학>_<개설학과>.json`이 하나씩 생긴다.
- 조회 한 번에 200줄까지만 온다. `200줄이라 잘렸을 수 있다`는 경고가 나온 개설학과는 따로 확인한다. 지금 코드는 200줄을 넘는 목록을 나눠 받지 못한다.
- 개설학과가 있는 대학은 하나씩 조회한다. `전체`만 있는 대학은 `전체`로 조회하므로, 200줄을 넘으면 잘린다.
- 이미 받은 다른 목록을 새로 받으려면 그 json 파일을 지우고 다시 돌린다.

### 2. 마일리지 결과

```powershell
uv run crawl.py --mileage-only 2026 2
```

- 분반마다 요청 2번을 보낸다(정원·상한, 신청 순위). 신청을 받지 않는 분반은 1번이다.
- 받은 파일은 건너뛴다. 중간에 멈춰도 같은 명령으로 이어 받는다.
- 200개마다, 그리고 끝날 때 CSV를 다시 만든다.
- 중간에 멈췄으면 `uv run crawl.py --rebuild`로 CSV를 만든다. 요청은 보내지 않는다.

몇 개 학과만 시험하려면 `uv run crawl.py 2026 2 "이과대학/수학전공"`처럼 개설학과를 지정한다. 목록과 마일리지를 같이 받는다.

### 3. 강의실 잇기

```powershell
cd ../buildings
uv run classrooms.py
```

`class_times.csv`의 강의실 문자열을 건물에 이어 `classrooms.csv`를 만든다. 건물을 찾지 못한 문자열은 `unmatched.csv`에 남는다.

### 4. DB에 넣기

운영 DB는 Supabase다 (`apps/backend/.env`의 `DIRECT_URL`). 먼저 로컬 SQLite 복사본에서 시험한다.

```powershell
cd ../../apps/backend
Copy-Item ../../crawl/data/yonpick.db ../../crawl/data/yonpick-test.db
$env:DIRECT_URL = "sqlite:///../../crawl/data/yonpick-test.db"
uv run python -m libs.catalog.classes
Remove-Item Env:DIRECT_URL
Remove-Item ../../crawl/data/yonpick-test.db
```

출력의 새 분반 수, 새 신청 기록 수, 건너뛴 줄 수를 확인한다. 문제가 없으면 Supabase에 넣는다. `.env`의 `DIRECT_URL`을 그대로 쓴다.

```powershell
uv run python -m libs.catalog.classes
```

- 넣기 전에 Supabase 대시보드에서 백업 시점을 확인한다.
- `pnpm db:push`는 쓰지 않는다. 이 명령은 Supabase의 모든 표를 지우고 로컬 SQLite로 덮어쓴다.

## 넣을 때의 규칙

- 새 분반은 정원과 마일리지 상한이 둘 다 있어야 들어간다. 그래서 2단계를 하지 않은 분반은 DB에 없다.
- 이미 있는 분반은 과목명, 대상 학년, 교수, 시간, 강의실을 새 값으로 바꾼다.
- 신청 기록은 그 분반에 하나도 없을 때만 넣는다.
- 여러 번 돌려도 된다.

## 결과가 쓰이는 시점

시간표와 마일리지 화면은 "다음 수강신청 학기와 같은 학기(1학기/2학기) 중 가장 최근" 데이터를 참고한다. 2026-12-06의 대상은 2027-1이라 2026-1을 쓴다. 2026-2 데이터는 대상이 2027-2가 되는 2027년 3월부터 쓰인다.
