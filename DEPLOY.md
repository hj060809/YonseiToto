# 배포

연픽을 Oracle 서버 한 대에 Docker 컨테이너로 올리는 방법.
`<도메인>` 은 연픽 도메인이다. 서버에 이미 도는 다른 서비스와 다른 도메인(또는 서브도메인)이어야 한다.

## 구성

| 무엇 | 형태 | 서버 포트 |
|---|---|---|
| 백엔드 (client) | Docker 컨테이너 | 127.0.0.1:4100 |
| 프론트 (frontend) | Docker 컨테이너 | 127.0.0.1:3100 |
| nginx | 서버에 설치된 프로그램. 연픽용 설정 파일 하나를 더했다 | 80, 443 |

- nginx 가 `<도메인>` 으로 온 요청 중 `/graphql` 은 백엔드로, 나머지는 프론트로 보낸다.
- 두 컨테이너는 127.0.0.1 에만 열려 있어서 nginx 를 거쳐야만 들어올 수 있다.
- 같은 서버의 다른 서비스(nginx 설정 `sites-enabled/pixelterritory`, 컨테이너 포트 3000)는 건드리지 않는다.
- DB 는 Supabase 다. admin 컨테이너는 서버에 띄우지 않는다. admin 은 켤 때마다 운영 DB 에 마이그레이션을 돌리기 때문이다.

## git 에 없어서 따로 두는 것

| 파일 | 서버 위치 | 넣는 방법 |
|---|---|---|
| 백엔드 설정 (`.env`) | `~/YonseiToto/apps/backend/.env` | 로컬에서 `scp` 한 뒤 아래 두 줄만 바꾼다 |
| 마일리지 모델 (`.joblib`) | `~/YonseiToto/apps/backend/libs/bet/src/bet/pretrained/` | 로컬에서 `scp` |
| 서버용 compose (`compose.prod.yml`) | `~/YonseiToto/compose.prod.yml` | 서버에서 직접 만든다 |
| nginx 설정 | `/etc/nginx/sites-available/yonpick` | 서버에서 직접 만든다 |

서버 `.env` 에서 로컬과 다른 값:

```
ENVIRONMENT=production
FRONTEND_URL=https://<도메인>
```

- `ENVIRONMENT=production` 이면 로그인 쿠키에 `Secure` 가 붙는다. 그래서 https 로만 로그인이 유지된다.
- `FRONTEND_URL` 은 주소창의 주소와 정확히 같아야 한다 (`https`, 끝에 `/` 없음). 다르면 CORS 에 막힌다.
- `DATABASE_URL`, `DIRECT_URL`(마일리지 엔진이 씀), `SMTP_*` 는 로컬 `.env` 그대로다. production 에서는 SMTP 가 없으면 인증 메일을 보낼 수 없다.

## 새 기능 배포 (코드만 바뀐 경우)

1. 로컬: 만들고 확인한 뒤 커밋하고 `git push origin main`.
2. 서버:

   ```bash
   cd ~/YonseiToto
   git pull
   docker compose -f compose.prod.yml up -d --build
   docker compose -f compose.prod.yml ps        # client, frontend 둘 다 Up
   ```

- 바뀐 쪽 이미지만 다시 빌드되고, 그 컨테이너만 새로 뜬다.
- 백엔드가 바뀌면 다시 켜지는 동안과 모델을 불러오는 약 10초 동안은 요청이 실패하거나 느릴 수 있다.

## 함께 해야 하는 경우

| 바뀐 것 | 추가로 할 일 |
|---|---|
| DB 표 구조 (alembic 마이그레이션 추가) | 코드 배포 **전에** 로컬에서 `pnpm db:migrate` 로 Supabase 에 적용한다 (로컬 `.env` 가 Supabase 를 가리킨다). 새 코드가 쓰는 표가 없으면 백엔드가 에러를 낸다. `pnpm db:push` 는 쓰지 않는다. |
| `.env` 에 새 설정값 | 서버 `.env` 에도 직접 추가한다. |
| 마일리지 모델 파일 | 새 `.joblib` 을 서버 `pretrained/` 로 `scp` 한다. 파일 이름이 바뀌면 `libs/bet/src/bet/__init__.py` 의 `SOTA_PATH` 도 커밋에 넣는다. |
| 도메인, API 주소 | `compose.prod.yml` 의 `NEXT_PUBLIC_GRAPHQL_ENDPOINT` 를 고친다. 프론트 빌드에 들어가는 값이라 `--build` 가 필요하다. |
| `compose.prod.yml` | 서버에만 있는 파일이라 `git pull` 로 바뀌지 않는다. 서버에서 직접 고친다. |

## 문제가 생겼을 때

로그:

```bash
docker compose -f compose.prod.yml logs -f client     # 또는 frontend
```

- 백엔드가 정상으로 켜지면 `Application startup complete` 가 나온다.
- 앱에 로그 설정이 없어서 INFO 메시지는 나오지 않는다.
- 마일리지 모델을 못 불러오면 "bet 모델을 미리 불러오지 못했다" 와 에러가 찍힌다.

동작 확인 (서버 안에서):

```bash
curl -s -X POST 127.0.0.1:4100/graphql -H 'content-type: application/json' -d '{"query":"{ __typename }"}'
# {"data":{"__typename":"Query"}} 이면 백엔드 정상
curl -sI 127.0.0.1:3100 | head -1
# HTTP/1.1 200 OK 이면 프론트 정상
```

되돌리기 (직전 커밋으로):

```bash
git log --oneline -5
git checkout <커밋>
docker compose -f compose.prod.yml up -d --build
git checkout main            # 고친 뒤 다시 배포할 때
```

마이그레이션까지 적용한 배포는 코드만 되돌려도 표 구조가 그대로 남는다. 표 구조를 되돌리는 것은 따로 정한다.

디스크 정리 (빌드할 때마다 옛 이미지가 쌓인다):

```bash
docker image prune -f
```

## 처음 설치 (서버를 새로 만들 때)

이미 한 번 해 두었다. 서버를 새로 만들 때만 다시 한다.

1. DNS 에 A 레코드 `<도메인>` → 서버 공인 IP 를 추가한다.
2. 서버에서 `git clone https://github.com/hj060809/YonseiToto.git` 를 한다.
3. 로컬 (`new_proj` 에서, ssh 설정의 서버 이름 `root-inst`):

   ```bash
   scp apps/backend/.env root-inst:~/YonseiToto/apps/backend/.env
   scp "apps/backend/libs/bet/src/bet/pretrained/Context(EmpBayes+ContextOrdinalGBM+Structural,_TieGBM)__ChanceConstrainedDP__4046-4051.joblib" \
       root-inst:~/YonseiToto/apps/backend/libs/bet/src/bet/pretrained/
   ```

   그 뒤 서버 `.env` 의 두 줄을 위처럼 바꾼다.
4. 서버 `~/YonseiToto/compose.prod.yml`:

   ```yaml
   services:
     client:
       build: { context: ., dockerfile: apps/backend/Dockerfile, args: { TARGET: client } }
       env_file: apps/backend/.env
       environment:
         # nginx 가 넘기는 실제 학생 IP 를 믿는다 (IP 마다 세는 요청 횟수 제한용)
         FORWARDED_ALLOW_IPS: '*'
       ports: ['127.0.0.1:4100:4000']
       restart: unless-stopped
     frontend:
       build:
         context: .
         dockerfile: apps/frontend/Dockerfile
         args: { NEXT_PUBLIC_GRAPHQL_ENDPOINT: https://<도메인>/graphql }
       ports: ['127.0.0.1:3100:3000']
       restart: unless-stopped
   ```

   `FORWARDED_ALLOW_IPS` 가 없으면 백엔드가 모든 요청을 한 IP 로 본다. 그러면 요청 횟수 제한(예: 인증 메일 10분에 5번)이 전체 학생 합계로 걸린다.
5. 띄우기: `docker compose -f compose.prod.yml up -d --build`. 이어서 위의 "동작 확인"을 한다.
6. nginx 설정 `/etc/nginx/sites-available/yonpick`:

   ```nginx
   server {
     listen 80;
     server_name <도메인>;

     location /graphql {
       proxy_pass http://127.0.0.1:4100;
       proxy_set_header Host $host;
       proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
       proxy_set_header X-Forwarded-Proto $scheme;
     }
     location / {
       proxy_pass http://127.0.0.1:3100;
       proxy_set_header Host $host;
       proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
       proxy_set_header X-Forwarded-Proto $scheme;
     }
   }
   ```

   ```bash
   sudo ln -s /etc/nginx/sites-available/yonpick /etc/nginx/sites-enabled/yonpick
   sudo nginx -t                  # 통과할 때만 다음 줄. 실패한 채로 reload 하면 다른 서비스까지 멈출 수 있다
   sudo systemctl reload nginx
   sudo certbot --nginx -d <도메인>   # HTTPS. 이 설정 파일에만 443 을 더한다
   ```

7. 브라우저에서 `https://<도메인>` 에 들어가 가입(인증 메일) → 로그인 → 시간표 → 마일리지 배분을 한 번 해 본다.
