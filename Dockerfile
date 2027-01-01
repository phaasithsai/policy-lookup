FROM node:22-bookworm-slim AS frontend
ENV NEXT_TELEMETRY_DISABLED=1
WORKDIR /build
COPY web/package*.json ./
RUN npm ci --no-audit --no-fund
COPY web/app ./app
COPY web/public ./public
COPY web/*.mjs ./
RUN npm run build

FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PORT=3000
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr-eng tesseract-ocr && rm -rf /var/lib/apt/lists/*
WORKDIR /srv
COPY ml/requirements.txt ml/requirements.txt
RUN pip install --no-cache-dir -r ml/requirements.txt
COPY ml/*.py ml/topics.txt ml/intent_terms.json ml/rank_weights.json ml/router.json ml/
COPY ml/tessdata/ ml/tessdata/
COPY browser-tools/ browser-tools/
COPY app/js/document-parser.js app/js/intent-weights.js app/js/
COPY app/lib/jszip.min.js app/lib/
COPY --from=frontend /build/out web/out
USER 10001:10001
EXPOSE 3000
HEALTHCHECK --interval=30s --timeout=5s --start-period=25s CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:'+os.environ['PORT']+'/healthz',timeout=3)"
CMD ["python","ml/desk.py"]
