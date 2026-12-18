# crawl: 학교 공개 자료 수집

학교 공개 화면·문서에서 소속, 규칙, 건물, 분반, 마일리지 결과를 받아 `csv/` 에 CSV 로 만든다.
DB 에 넣는 일은 백엔드 명령(`python -m apps.cli load-catalog`, `load-classes`)이 한다.

## 지키는 것

- 수강신청 기간에는 돌리지 않는다.
- 요청 간격(`course/crawl.py` 의 `DELAY`)을 줄이지 않는다.
- 로그인 없이 열리는 화면만 쓴다. 접속 차단 장치를 우회하지 않는다.
- 학교 응답에는 학번 항목이 없다. 혹시 `stuno` 가 오면 저장하지 않는다 (`course/crawl.py` 가 지운다).

## 폴더

| 위치 | 내용 |
| --- | --- |
| `csv/` | 결과 CSV. 백엔드 적재 명령이 읽는다 |
| `academic_system/` | 단과대, 학과, 졸업 학점, 마일리지 총량 (홈페이지, 대학요람·수강편람 PDF) |
| `buildings/crawl.py` | 건물, 기준 위치 (캠퍼스맵) |
| `buildings/classrooms.py` | 강의실 문자열 → 건물·호수. 잇지 못한 문자열은 `buildings/unmatched.csv` |
| `course/crawl.py` | 분반 목록, 마일리지 결과 (수업시간표 화면) |
| `course/collect.py` | 학기를 큐로 받아 전체 분반 목록과 빠진 마일리지 결과를 차례로 받는다 |
| `course/skip/` | `crawl.py --mileage-only` 에 넘기는 건너뛸 분반 목록 |
| `course/audit/` | 레포 데이터와 공식 값이 다른 곳을 학기별로 적은 것 |
| `*/raw/` | 받은 원본. 다시 돌리면 받은 파일은 다시 요청하지 않는다 |

각 스크립트의 명령과 결과 형식은 파일 맨 위 설명에 있다.

## 한 학기 분반 넣기

1. 분반 목록과 마일리지 결과를 받는다.

   ```powershell
   cd crawl/course
   uv run collect.py 2026-2        # 또는 crawl.py --list-only / --mileage-only
   uv run crawl.py --rebuild       # 중간에 멈췄으면 raw/ 로 CSV 만 다시 만든다 (요청 없음)
   ```

   조회 한 번에 200줄까지만 온다. `200줄이라 잘렸을 수 있다` 경고가 나온 개설학과는 따로 확인한다.

2. 강의실을 건물에 잇는다: `cd ../buildings; uv run classrooms.py`

3. DB 복사본에서 먼저 넣어 본다. `apps/backend/.env` 는 Supabase(운영 DB)를 가리키므로 두 값을 복사본으로 바꾼다.

   ```powershell
   cd ../../apps/backend
   Copy-Item ../../data/yonpick.db ../../data/yonpick-test.db
   $env:DATABASE_URL = "sqlite+aiosqlite:///../../data/yonpick-test.db"
   $env:DIRECT_URL = "sqlite:///../../data/yonpick-test.db"
   uv run python -m apps.cli load-classes
   ```

   출력의 새 분반 수, 새 신청 기록 수를 확인한다. 끝나면 두 환경 변수와 복사본을 지운다.

4. 문제가 없으면 Supabase 백업 시점을 확인한 뒤 `.env` 그대로 `uv run python -m apps.cli load-classes` 를 돌린다.
   `pnpm db:push` 는 쓰지 않는다 (Supabase 의 모든 표를 지우고 로컬 SQLite 로 덮어쓴다).

넣을 때의 규칙(이미 있는 분반, 정원이 없는 분반, 신청 기록)은 `apps/backend/libs/loader/classes.py` 맨 위 설명에 있다.
여러 번 돌려도 된다.
