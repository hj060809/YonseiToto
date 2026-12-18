FROM python:3.14-slim
ARG TARGET=client
ENV TARGET=${TARGET}
COPY --from=ghcr.io/astral-sh/uv:0.13.12 /uv /bin/uv
WORKDIR /app
# 엔진(libs/bet, libs/timetable)은 workspace 패키지라 소스가 있어야 설치된다
COPY apps/backend/ ./
RUN uv sync --no-dev --frozen && chmod +x entrypoint.sh
ENTRYPOINT ["./entrypoint.sh"]
