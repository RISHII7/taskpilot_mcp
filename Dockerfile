# syntax=docker/dockerfile:1.7

# ---------------------------------------------------------------------------
# Stage 1: build a self-contained virtualenv with uv (locked, no dev deps)
# ---------------------------------------------------------------------------
FROM python:3.12-slim-bookworm AS builder

COPY --from=ghcr.io/astral-sh/uv:0.13.7 /uv /uvx /usr/local/bin/

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_NO_DEV=1

WORKDIR /app

# Dependencies first: this layer is cached until the lockfile changes.
RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=uv.lock,target=uv.lock \
    --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
    uv sync --locked --no-install-project

# Then the project itself, installed non-editable so the final image needs no source tree.
COPY pyproject.toml uv.lock README.md LICENSE NOTICE ./
COPY src ./src
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-editable

# ---------------------------------------------------------------------------
# Stage 2: minimal runtime image, non-root
# ---------------------------------------------------------------------------
FROM python:3.12-slim-bookworm AS runtime

ARG VERSION=0.0.0-dev
ARG REVISION=unknown
ARG CREATED=unknown

LABEL org.opencontainers.image.title="taskpilot-mcp" \
      org.opencontainers.image.description="TaskPilot MCP server" \
      org.opencontainers.image.source="https://github.com/RISHII7/taskpilot_mcp" \
      org.opencontainers.image.url="https://github.com/RISHII7/taskpilot_mcp" \
      org.opencontainers.image.documentation="https://github.com/RISHII7/taskpilot_mcp#readme" \
      org.opencontainers.image.licenses="Apache-2.0" \
      org.opencontainers.image.version="${VERSION}" \
      org.opencontainers.image.revision="${REVISION}" \
      org.opencontainers.image.created="${CREATED}"

RUN groupadd --system --gid 10001 app \
 && useradd  --system --uid 10001 --gid app --home-dir /app --shell /usr/sbin/nologin app

COPY --from=builder --chown=app:app /app/.venv /app/.venv

# Persistent task storage. The package is installed inside the virtualenv, so the database must
# not live next to the code: it goes in /data, owned by the non-root user and declared a volume.
# The chown comes before VOLUME so that a new volume inherits it. Mount a named volume (or a host
# directory) on /data to keep tasks across container restarts.
RUN mkdir /data && chown app:app /data
VOLUME ["/data"]

ENV PATH="/app/.venv/bin:${PATH}" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    TASKPILOT_DATA_DIR=/data

WORKDIR /app
USER 10001:10001

# The server listens on 8000. Inside a container it must bind to all interfaces to be reachable
# through a published port; publish it with -p 127.0.0.1:8000:8000 to keep it on your machine only
# (the server has no authentication).
EXPOSE 8000

# The image runs the server by default. Pass another command to use the rest of the CLI, for
# example `docker run --rm taskpilot-mcp --version`.
ENTRYPOINT ["taskpilot-mcp"]
CMD ["serve", "--host", "0.0.0.0"]
