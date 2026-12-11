# SyllabusGuard web app and REST API. CPU-only, no build step for the SPA.
#   docker build -t syllabusguard .
#   docker run --rm -p 8000:8000 --env-file .env -v syllabusguard-data:/data syllabusguard
# The /data volume keeps course workspaces and the hint ledger across container restarts.
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    CUDA_VISIBLE_DEVICES="" \
    OMP_NUM_THREADS=2 \
    OPENBLAS_NUM_THREADS=2 \
    PORT=8000 \
    SYLLABUSGUARD_LEDGER_PATH=/data/ledger.sqlite3 \
    SYLLABUSGUARD_DB_PATH=/data/workspaces.sqlite3

# Minimal CPU runtime libraries for Pillow + RapidOCR ONNX photo-to-LaTeX (zero GPU required).
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /build
COPY pyproject.toml README.md LICENSE ./
COPY src ./src
COPY community ./community
COPY schemas ./schemas
COPY web ./web
COPY eval/datasets ./eval/datasets

# Install package + local CPU OCR extra so photo upload -> LaTeX works out of the box in Docker.
RUN pip install ".[ocr]" \
    && useradd --create-home --uid 10001 syllabusguard \
    && mkdir -p /data && chown syllabusguard /data

WORKDIR /home/syllabusguard
RUN rm -rf /build
USER syllabusguard

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import os, urllib.request as u; u.urlopen('http://127.0.0.1:%s/api/health' % os.environ.get('PORT', '8000'), timeout=4)" || exit 1

# Render and Railway inject PORT. Locally it defaults to 8000.
CMD ["sh", "-c", "exec uvicorn syllabusguard.api:app --host 0.0.0.0 --port ${PORT:-8000}"]
