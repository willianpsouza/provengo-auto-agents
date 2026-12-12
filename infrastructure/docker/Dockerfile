# ProvengoAutoAgents app image. Python 3.12 + uv (no host Python needed).
FROM python:3.12-slim AS base

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    UV_SYSTEM_PYTHON=1 \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    PATH="/opt/venv/bin:$PATH"

# uv for fast, reproducible installs (pinned)
COPY --from=ghcr.io/astral-sh/uv:0.5.11 /uv /usr/local/bin/uv

RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential git curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Dependency layer (cached): needs project metadata + source for hatchling build
COPY pyproject.toml README.md ./
COPY uv.lock* ./
COPY src ./src
RUN uv venv /opt/venv && uv pip install --python /opt/venv/bin/python -e ".[dev]"

# Non-root runtime (sandbox principle; §19)
RUN useradd -m -u 1000 provengo && chown -R provengo:provengo /app /opt/venv
USER provengo

EXPOSE 8100
CMD ["uvicorn", "provengo.api.main:app", "--host", "0.0.0.0", "--port", "8100"]
