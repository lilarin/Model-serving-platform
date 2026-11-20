FROM python:3.12-slim
WORKDIR /app/backend/billing
COPY --from=ghcr.io/astral-sh/uv:0.12.9 /uv /uvx /bin/
COPY backend/common /app/backend/common
COPY backend/billing/ /app/backend/billing/
RUN uv sync --locked --no-dev
ENV PATH="/app/backend/billing/.venv/bin:$PATH" PYTHONPATH=/app/backend
CMD ["python", "main.py"]

