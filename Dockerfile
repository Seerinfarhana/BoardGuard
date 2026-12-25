# Optional FULL AI deployment (CPU PyTorch + YOLO). Use a paid RAM tier.
FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    OMP_NUM_THREADS=1 \
    MKL_NUM_THREADS=1 \
    BOARDGUARD_DATA_DIR=/tmp/boardguard-hosted \
    YOLO_CONFIG_DIR=/tmp/boardguard-ultralytics
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 libgomp1 \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 10001 boardguard
WORKDIR /app
COPY requirements.txt requirements-ai.txt ./
RUN python -m pip install --no-cache-dir torch==2.7.1 torchvision==0.22.1 --index-url https://download.pytorch.org/whl/cpu \
    && python -m pip install --no-cache-dir -r requirements-ai.txt
COPY --chown=boardguard:boardguard . .
USER boardguard
EXPOSE 10000
CMD ["sh", "-c", "exec python -m uvicorn deploy:app --host 0.0.0.0 --port \"${PORT:-10000}\" --workers 1"]
