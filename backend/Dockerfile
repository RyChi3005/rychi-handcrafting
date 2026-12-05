# RyChi backend: one image, two roles (see docker-entrypoint.sh).
#   api     run migrations, then serve the REST API on :8000 (internal network only)
#   worker  mirror the Immich album, cut out photos, ask AI for names
# Build context: backend/ (docker compose does this for you).
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    MEDIA_DIR=/data/media \
    MODELS_DIR=/data/models \
    NUMBA_CACHE_DIR=/tmp/numba-cache
# NUMBA_CACHE_DIR: rembg imports pymatting, whose numba functions cache compiled code; the
# non-root user can't write into site-packages, so the cache goes to /tmp.

# libgomp1: OpenMP runtime that onnxruntime (BiRefNet) and numba can load.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Dependencies first, so editing the code doesn't reinstall them. A stub package lets pip read
# pyproject.toml; it is uninstalled again so the real code in /app/app is what gets imported.
COPY pyproject.toml ./
RUN mkdir app && touch app/__init__.py \
    && pip install . \
    && pip uninstall -y rychi-backend \
    && rm -rf app build ./*.egg-info

COPY alembic.ini ./
COPY alembic ./alembic
COPY app ./app
COPY seed ./seed
COPY scripts ./scripts
COPY docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh

# Non-root user (compose overrides the UID with RYCHI_UID so bind-mounted data folders stay yours).
RUN useradd --create-home --uid 1000 rychi \
    && mkdir -p /data/media /data/models \
    && chown -R rychi:rychi /data \
    && chmod +x /usr/local/bin/docker-entrypoint.sh
USER rychi

EXPOSE 8000
ENTRYPOINT ["docker-entrypoint.sh"]
CMD ["api"]
