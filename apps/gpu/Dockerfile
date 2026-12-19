FROM pytorch/pytorch:2.6.0-cuda12.4-cudnn9-runtime

RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg curl git \
    && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:0.14 /uv /uvx /bin/

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    PATH="/opt/venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src

WORKDIR /app

COPY pyproject.toml ./
RUN uv sync --no-dev --no-install-project

COPY engines ./engines

# --- ws:C ---
RUN uv venv /venvs/voice --python 3.11 \
    && uv pip install --python /venvs/voice/bin/python \
        --extra-index-url https://download.pytorch.org/whl/cu124 \
        torch==2.6.0 torchaudio==2.6.0 \
    && uv pip install --python /venvs/voice/bin/python \
        --extra-index-url https://download.pytorch.org/whl/cu124 \
        --index-strategy unsafe-best-match \
        -r engines/voice/pyproject.toml
RUN uv venv /venvs/embed --python 3.11 \
    && uv pip install --python /venvs/embed/bin/python \
        --index-url https://download.pytorch.org/whl/cpu \
        --extra-index-url https://pypi.org/simple \
        --index-strategy unsafe-best-match \
        torch==2.6.0 \
    && uv pip install --python /venvs/embed/bin/python \
        --extra-index-url https://download.pytorch.org/whl/cpu \
        --index-strategy unsafe-best-match \
        -r engines/embed/pyproject.toml
# --- end ws:C ---

# --- ws:D ---
# asr and vision venvs install after COPY so engines/*/pyproject.toml exist
# --- end ws:D ---

# --- ws:E ---
# image venv merge from feat/s5-studio
# --- end ws:E ---

COPY . .
RUN uv sync --no-dev

# --- ws:D ---
RUN uv venv /venvs/asr --python 3.11 \
    && uv pip install --python /venvs/asr/bin/python -r engines/asr/pyproject.toml \
        --extra-index-url https://download.pytorch.org/whl/cu124
RUN uv venv /venvs/vision --python 3.11 \
    && uv pip install --python /venvs/vision/bin/python -r engines/vision/pyproject.toml
# --- end ws:D ---

# --- ws:E ---
RUN uv venv /venvs/image --python 3.11 \
    && uv pip install --python /venvs/image/bin/python \
        --extra-index-url https://download.pytorch.org/whl/cu124 \
        torch \
        -r engines/image/pyproject.toml
# --- end ws:E ---

EXPOSE 7000
CMD ["uvicorn", "kural_gpu.app:app", "--host", "0.0.0.0", "--port", "7000"]
