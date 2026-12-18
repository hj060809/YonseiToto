# 연픽 (Yonpick)

연세대 마일리지 수강신청 도우미

취향에 맞는 시간표 여러 안과 안별 마일리지 베팅액을 추천하는 웹서비스·웹앱. 대상은 연세대 전체 학과.

## 핵심 흐름

1. 입력: 학과·학년, 필수과목, 이수 내역, 선호 과목, 생활 패턴, 점심·공강 선호
2. 생성: 조건을 만족하는 시간표 후보를 만들고 종합 평가 (에타 강의평·경쟁률 없이 동작)
3. 베팅: 안별 과목마다 마일리지 배분과 합격 확률 계산, 정보가 없는 과목 강조와 직접 입력 유도
4. 선택: 학생이 안을 고르고 포털에 직접 입력

## 주요 기능

- 시간표 평가: 시간 겹침, 필수 조건, 점심시간, 공강, 강의실 동선, 과목 종류, 강의평(있을 때만)
- 여러 안 비교와 대체안 제시
- 합격 확률과 불확실성 표시 (신규 과목은 따로 표시)

## 마일리지 규칙 (2026-1 수강편람)

- 총 72 또는 76 (소속·학번·학년별)
- 과목당 최대 36, 36은 한 과목에만
- 동점 순서: 특수교육대상자, 전공자, 신청 과목 수(최대 6), 졸업 신청자, 초수강자, 총이수 비율, 직전학기 이수 비율, 난수

출처: [수강편람](https://www.yonsei.ac.kr/bbs/sc/58/1011710/download.do)

## 예측과 최적화

- 데이터: 과거 마일리지 결과(공개, 필수 기반), 에브리타임·노크 경쟁률(선택, 있으면 정확도 보강)
- 과목별 "m점 베팅 시 합격 확률" 추정 (동점 순서 반영)
- 중요도 × 합격 확률의 합이 최대가 되도록 배분 (배낭 문제, 동적 계획법)
- 평가는 예측 오차가 아닌 실제 합격 결과로 함

## 정보가 없을 때의 처리

원칙: 어떤 선택 정보가 없어도 시간표와 베팅안은 항상 나온다.

시간표 단계

- 필수 입력은 과목의 시간, 학점, 개설 학과뿐 (없으면 후보에서 빼고 사용자에게 알림)
- 강의평·강의실 정보가 없으면 중립값으로 계산 (감점도 가점도 아님)

베팅 단계

- 추정 근거를 순서대로 사용: 같은 과목·같은 교수의 과거 결과, 같은 과목의 다른 교수 결과, 같은 학과·과목 종류의 평균
- 경쟁률이 있으면 위 추정을 보정, 없으면 불확실성 범위를 넓힘

직접 입력 유도

- 경쟁률이 없는 과목은 "정보 부족"으로 강조 표시
- 정확도에 영향이 큰 과목부터 입력 요청
- "경쟁률을 입력하면 더 정확한 베팅 가능" 안내, 입력 즉시 재계산해 전후 변화 표시
- 입력은 선택 사항. 입력값은 형식 검사 후 본인 계산에만 사용 (공유는 별도 동의 필요)

## 유사 서비스

| 서비스 | 기능 |
| --- | --- |
| [Course Registration Helper](https://me.yonsei.ac.kr/en/undergraduate/mileage) | 커트라인 예측, 베팅 배분 |
| [yonsei-timetable](https://github.com/park-gyutae/yonsei-timetable) | 시간표 검색, 예측, 배분 최적화 |
| [Mileage Helper](https://yonsei-mileage-helper.vercel.app/) | 결과 조회 |

차별점: 취향 반영 시간표 여러 안 + 베팅 추천 통합, 전 학과 지원

## 원칙과 리스크

- 자동 수강신청 제외, 포털 비밀번호 수집하지 않음
- 에브리타임·노크 데이터는 약관 확인과 허락 전에는 자동 수집하지 않음. 에브리타임 시간표 무단 수집은 [유죄 판결 사례](https://www.mt.co.kr/society/2022/10/28/2022102815321827845)가 있음. 대안은 제휴 또는 사용자 직접 입력
- 과거 결과의 대량 자동 조회 허용 여부는 학교에 확인
- 개인정보(이수 내역 등) 최소 수집
- 추천은 합격을 보장하지 않음

## 일정 (2027-1 수강신청은 2027년 2월 추정)

- 2026-12: 학생 인터뷰, 데이터 이용 가능 여부 확인
- 2027-01: MVP (데이터 구조는 전 학과, 검증은 일부 학과부터)
- 2027-02: 베타
- 2027-03: 실제 결과로 검증, 확대

## 열린 항목

- 에브리타임·노크 데이터 확보 방법
- 학과별 규칙(상한, 정원) 수집 방법

[조사 보고서](https://claude.ai/artifact/Q6U3YeJA9gLNsLdbJA54tv)

## 프로젝트 구조

```
apps/
  backend/                 FastAPI, Strawberry GraphQL, SQLAlchemy, Alembic (uv workspace)
    apps/                  실행하는 것. 프론트 요청을 받아 DB 를 읽고 쓰는 일만 한다. 서로 import 하지 않는다
      client/              학생용 API (:4000/graphql). main.py, schema.py(도메인 Query·Mutation 합치기)
        catalog/           단과대학, 학과, 마일리지 총량·졸업 학점
        account/           가입, 로그인, 프로필 수정, 탈퇴
        semester/          이번 학기 정보
        planning/          2~4단계: 과목, 시간 조건, 우선순위
        timetable/         시간표 후보와 저장한 시간표 (timetable 엔진 호출)
        mileage/           마일리지 추천·기록 (bet 엔진 호출)
                           도메인마다 types.py(GraphQL 타입), schema.py(API), 로직 파일
      admin/               관리자 API (:4001/graphql). 컨테이너는 시작할 때 마이그레이션을 돌린다
      cli/                 명령: load-catalog, load-classes, push, bet-train, bet-test
    libs/                  apps 가 같이 쓰는 것. apps 를 import 하지 않는다
      config/              설정 (.env)
      database/            Base, 연결, 세션, models/(모든 표), push
      graphql/             Context, 오류 형식
      auth/                세션, 메일 인증 코드, 요청 횟수 제한
      mail/                메일 보내기, 메일 본문
      loader/              crawl/csv/ → DB 적재
      bet_data/            DB → bet 엔진 입력 (과거 신청 기록)
      bet/                 마일리지 배분 엔진. DB 를 모르는 독립 패키지 (README.md)
      timetable/           시간표 엔진. DB 를 모르는 독립 패키지 (README.md)
    alembic/               마이그레이션
    schema.graphql         client 스키마 (프론트 codegen 입력)
  frontend/                Next.js, Apollo Client, GraphQL Codegen
    graphql/client/        쿼리·뮤테이션 정의
    __generated__/         codegen 결과 (git 제외)
crawl/                     학교 공개 자료 수집 → crawl/csv/ (README.md)
data/yonpick.db            로컬 DB (SQLite)
```

## 실행

[uv](https://docs.astral.sh/uv/)와 pnpm이 필요하다. 명령은 저장소 최상위에서 실행한다.

```sh
pnpm install
cp apps/frontend/.env.example apps/frontend/.env.local

# DB: 마이그레이션을 적용하고 단과대학, 학과, 마일리지 총량 기준을 채운다
pnpm db:setup

pnpm dev:backend      # 학생용 API :4000/graphql
pnpm dev:admin        # 관리자 API :4001/graphql
pnpm dev:frontend     # :3000

pnpm gen              # 백엔드 스키마를 내보내고 프론트 타입을 다시 만든다
pnpm lint:backend
```

DB는 기본으로 `data/yonpick.db`(SQLite)를 쓴다.
과거 신청 기록은 이 파일에만 있다. 지우지 않는다.
Supabase로 옮길 때는 `apps/backend/.env`에 `DATABASE_URL`, `DIRECT_URL`을 적고 `pnpm db:migrate`, `pnpm db:push` 순서로 돌린다.
표 구조를 바꾸면 `pnpm db:revision "바꾼 내용"`으로 마이그레이션을 만든다.
