FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential \
    && rm -rf /var/lib/apt/lists/*

# Install the package (deps resolved from pyproject). Copy source first so `pip install .` succeeds.
COPY pyproject.toml ./
COPY app ./app
RUN pip install --upgrade pip && pip install .

EXPOSE 8080

# Default command runs the API; worker/beat override `command` in docker-compose.
CMD ["uvicorn", "app.api.main:app", "--host", "0.0.0.0", "--port", "8080"]
