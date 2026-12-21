FROM python@sha256:4d84f2ac464feeb211ba2fdc3e8766446938404b01ab71b16171404119d20b85
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 TESSDATA_PREFIX=/usr/share/tesseract-ocr/5/tessdata
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr-eng && rm -rf /var/lib/apt/lists/*
WORKDIR /srv/nexora
COPY runtime.lock .
RUN pip install --no-cache-dir --only-binary=:all: -r runtime.lock && pip check
COPY app app
COPY alembic alembic
COPY alembic.ini .
USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=5s --start-period=30s CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8000/api/v1/ready',timeout=4)"
CMD ["uvicorn","app.main:app","--host","0.0.0.0","--no-access-log","--no-proxy-headers","--limit-concurrency","128","--timeout-graceful-shutdown","70"]
