FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    ORT_DISABLE_TELEMETRY=1 \
    HF_HOME=/data/huggingface \
    TTS_SIZE=edge

WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libsndfile1 && rm -rf /var/lib/apt/lists/*
COPY speech-service/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY speech-service/main.py ./main.py
COPY speech-service/stt.py ./stt.py
COPY speech-service/qoshiqer_platform.py ./qoshiqer_platform.py
COPY speech-service/dashboard.html ./dashboard.html
RUN mkdir -p /data/huggingface

EXPOSE 7860
CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port ${PORT:-7860} --workers 1"]
