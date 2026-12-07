# syntax=docker/dockerfile:1
FROM python:3.11-slim

ARG TORCH_INDEX_URL=https://download.pytorch.org/whl/cpu
ARG APP_UID=1000
ARG APP_GID=1000

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    TZ=Asia/Kolkata \
    APP_KIND=Franchise \
    APP_DATA_DIR=/data \
    PERSIST_DIR=/data \
    HF_HOME=/hf_cache \
    HF_HUB_CACHE=/hf_cache/hub \
    MPLCONFIGDIR=/tmp/matplotlib \
    AI_MODE=auto \
    PORT=8000

RUN apt-get update && apt-get install -y --no-install-recommends \
        curl \
        libgomp1 \
        ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Install PyTorch first from CPU or CUDA index so full GPU wheels are not pulled unnecessarily on CPU builds
RUN pip install --no-cache-dir --index-url "${TORCH_INDEX_URL}" "torch>=2.10.0,<2.11"

COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir --extra-index-url "${TORCH_INDEX_URL}" -r /tmp/requirements.txt \
    && rm -f /tmp/requirements.txt

RUN groupadd -r -g "${APP_GID}" appuser \
    && useradd -r -u "${APP_UID}" -g "${APP_GID}" -m -d /home/appuser appuser

WORKDIR /app

# Copy application code & validated static dataset without local DBs, secrets, or model weights
COPY app/ /app/
COPY tests/results/validated_taught_questions.csv /app/validated_taught_questions.csv
COPY entrypoint.sh /entrypoint.sh

RUN sed -i 's/\r$//' /entrypoint.sh \
    && chmod 755 /entrypoint.sh \
    && mkdir -p /data /data/inbox /hf_cache /hf_cache/hub /tmp/matplotlib /app/runtime_data \
    && chown -R appuser:appuser /app /data /hf_cache /tmp/matplotlib

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=5)" || exit 1

ENTRYPOINT ["/entrypoint.sh"]
