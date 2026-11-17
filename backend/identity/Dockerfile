FROM python:3.12-slim
WORKDIR /app/backend/identity
COPY --from=ghcr.io/astral-sh/uv:0.12.9 /uv /uvx /bin/
COPY backend/common /app/backend/common
COPY backend/identity/ /app/backend/identity/
RUN uv sync --locked --no-dev
ENV PATH="/app/backend/identity/.venv/bin:$PATH" PYTHONPATH=/app/backend
CMD ["python", "main.py"]

