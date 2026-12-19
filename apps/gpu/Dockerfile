FROM pytorch/pytorch:2.6.0-cuda12.4-cudnn9-runtime

RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg curl \
    && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:0.14 /uv /uvx /bin/

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    PATH="/opt/venv/bin:$PATH" \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY pyproject.toml ./
RUN uv sync --no-dev --no-install-project

COPY . .
RUN uv sync --no-dev

# --- ws:D ---
RUN uv venv /venvs/asr --python 3.11 \
    && uv pip install --python /venvs/asr/bin/python -r engines/asr/pyproject.toml \
        --extra-index-url https://download.pytorch.org/whl/cu124
RUN uv venv /venvs/vision --python 3.11 \
    && uv pip install --python /venvs/vision/bin/python -r engines/vision/pyproject.toml
# --- end ws:D ---

EXPOSE 7000
CMD ["uv", "run", "uvicorn", "kural_gpu.app:app", "--host", "0.0.0.0", "--port", "7000"]
