FROM python:3.12-slim
ARG TARGET=client
ENV TARGET=${TARGET}
COPY --from=ghcr.io/astral-sh/uv:0.5.11 /uv /bin/uv
WORKDIR /app
COPY apps/backend/pyproject.toml ./
RUN uv sync --no-dev --no-install-project
COPY apps/backend/ ./
RUN chmod +x entrypoint.sh
ENTRYPOINT ["./entrypoint.sh"]
