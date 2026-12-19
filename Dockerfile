FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 10001 clipit \
    && install -d -m 0700 -o clipit -g clipit /var/lib/clipit
WORKDIR /app
COPY requirements-asr.txt ./
RUN python3 -m pip install --no-cache-dir -r requirements-asr.txt \
    && python3 -c "from faster_whisper.utils import download_model; download_model('tiny', cache_dir='/app/.models')"
COPY app.py youtube_connection.py twitch_connection.py ./
COPY web ./web
USER clipit
ENV HF_HUB_OFFLINE=1 CLIPIT_TEST_PREVIEW=1 CLIPIT_DATA_DIR=/tmp/clipit-test-preview CLIPIT_HOST=0.0.0.0 PYTHONUNBUFFERED=1
EXPOSE 3001
CMD ["python3","app.py"]
