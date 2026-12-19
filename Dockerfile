FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg ca-certificates && rm -rf /var/lib/apt/lists/* && useradd --create-home --uid 10001 clipit
WORKDIR /app
COPY app.py youtube_connection.py twitch_connection.py media_import.py ./
COPY web ./web
USER clipit
ENV CLIPIT_TEST_PREVIEW=1 CLIPIT_DATA_DIR=/tmp/clipit-test-preview CLIPIT_HOST=0.0.0.0 PYTHONUNBUFFERED=1
EXPOSE 3001
CMD ["python3","app.py"]
