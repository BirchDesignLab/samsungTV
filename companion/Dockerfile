# Companion image. Build from the repo root:
#   docker build -f companion/Dockerfile -t tv-companion .
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir websocket-client==1.8.0
WORKDIR /app
COPY companion /app/companion
COPY shell /app/shell
ENV COMPANION_DATA=/data MEDIA_DIR=/media SHELL_DIR=/app/shell PYTHONUNBUFFERED=1
EXPOSE 8787
HEALTHCHECK --interval=60s --timeout=5s --start-period=120s \
  CMD python -c "import os,json,urllib.request as u,sys; sys.exit(0 if json.load(u.urlopen('http://127.0.0.1:%s/healthz' % os.environ.get('PORT','8787'), timeout=4))['ok'] else 1)"
CMD ["python", "-m", "companion"]
