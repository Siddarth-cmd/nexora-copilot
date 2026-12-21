FROM python@sha256:f184ac0582d6fbb935f7398493e0e2dc0a378afb0ee0ce9fe9cf42529e419f76
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 TESSDATA_PREFIX=/usr/share/tesseract-ocr/5/tessdata
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr-eng && rm -rf /var/lib/apt/lists/*
WORKDIR /srv/nexora
COPY runtime.lock .
RUN pip install --no-cache-dir --only-binary=:all: -r runtime.lock && pip check && python -m pip uninstall -y pip
COPY app app
COPY alembic alembic
COPY alembic.ini .
USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=5s --start-period=30s CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8000/api/v1/ready',timeout=4)"
CMD ["uvicorn","app.main:app","--host","0.0.0.0","--no-access-log","--no-proxy-headers","--limit-concurrency","128","--timeout-graceful-shutdown","70"]
