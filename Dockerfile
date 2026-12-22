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
ENV DESKHAND_DB=/data/deskhand.db PATH="/app/.venv/bin:$PATH"
EXPOSE 8000
CMD ["uvicorn", "deskhand.api:app", "--host", "0.0.0.0", "--port", "8000"]
