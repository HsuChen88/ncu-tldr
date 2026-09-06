FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim@sha256:e5b65587bce7de595f299855d7385fe7fca39b8a74baa261ba1b7147afa78e58 AS base

RUN groupadd --system --gid 999 nonroot \
    && useradd --system --gid 999 --uid 999 --create-home nonroot

WORKDIR /app/

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=0

EXPOSE 8000


FROM base AS dev

COPY --chown=nonroot:nonroot pyproject.toml uv.lock* ./

RUN --mount=type=cache,target=/root/.cache/uv/ \
    uv sync --no-install-project

COPY --chown=nonroot:nonroot . ./

RUN --mount=type=cache,target=/root/.cache/uv/ \
    uv sync

ENV PATH="/app/.venv/bin/:$PATH"

ENTRYPOINT []

USER nonroot

CMD ["uv", "run", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]


FROM base AS builder

ENV UV_NO_DEV=1

RUN --mount=type=cache,target=/root/.cache/uv/ \
    --mount=type=bind,source=uv.lock,target=uv.lock \
    --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
    uv sync --frozen --no-install-project --no-dev

COPY . ./

RUN --mount=type=cache,target=/root/.cache/uv/ \
    uv sync --frozen --no-dev


FROM python:3.12-slim-bookworm@sha256:0f5b26b9518d002b6173fd61daad821fa340635ebfec5bba471013f9ca114579 AS prod

RUN groupadd --system --gid 999 nonroot \
    && useradd --system --gid 999 --uid 999 --create-home nonroot

WORKDIR /app/

COPY --from=builder --chown=nonroot:nonroot /app/ ./

ENV PATH="/app/.venv/bin/:$PATH"

USER nonroot

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
