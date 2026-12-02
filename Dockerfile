# MedQueue KZ — өндірістік образ (ЗС 10: CI-де құрастырылып, Trivy-мен тексеріледі)
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8000 \
    MEDQUEUE_DB=/data/medqueue.db

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py ./
COPY medqueue ./medqueue
COPY templates ./templates
COPY static ./static

# root емес пайдаланушы (STRIDE: Elevation of privilege)
RUN useradd --create-home --uid 10001 medqueue && mkdir -p /data && chown medqueue /data
USER medqueue
VOLUME ["/data"]
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=3s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/healthz').status==200 else 1)"

# SQLite бір жазушыны күтеді — сондықтан 1 worker + бірнеше thread
CMD ["sh", "-c", "gunicorn app:app --workers 1 --threads 4 --bind 0.0.0.0:${PORT} --access-logfile -"]
