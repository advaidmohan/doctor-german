FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/app

WORKDIR /app

# System deps: audio/STT/TTS stack used by the backend
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ffmpeg \
        espeak-ng \
        libsndfile1 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY data ./data
COPY entrypoint.sh .

RUN mkdir -p cache models/piper \
    && chmod +x entrypoint.sh

EXPOSE 8000

# Provide DOCTOR_GERMAN_* env at runtime (see .env.example). Do not bake secrets into the image.
ENTRYPOINT ["./entrypoint.sh"]
