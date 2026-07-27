FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_LINK_MODE=copy

WORKDIR /app
RUN pip install --no-cache-dir "uv>=0.5"
COPY pyproject.toml README.md ./
RUN uv sync --no-dev --no-install-project
COPY src ./src
RUN uv sync --no-dev

EXPOSE 8000
CMD ["uv", "run", "uvicorn", "aymon_ai.main:app", "--host", "0.0.0.0", "--port", "8000"]

