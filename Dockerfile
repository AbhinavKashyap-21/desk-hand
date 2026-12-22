FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
RUN npm run build

FROM python:3.13-slim
RUN pip install --no-cache-dir uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY deskhand/ deskhand/
COPY policies/ policies/
COPY evals/ evals/
COPY --from=web /web/dist web/dist
RUN useradd --create-home app && mkdir /data && chown app /data
USER app
# An image is usually put online, so the limits for strangers are on unless you turn them off.
ENV DESKHAND_PUBLIC=1 DESKHAND_DB=/data/deskhand.db PATH="/app/.venv/bin:$PATH"
EXPOSE 8000
# Many hosts choose the port and pass it in PORT.
CMD ["sh", "-c", "exec uvicorn deskhand.api:app --host 0.0.0.0 --port ${PORT:-8000}"]
