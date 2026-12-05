#!/bin/sh
# Entrypoint of the backend image. `exec` hands the process over, so SIGTERM from
# `docker compose stop` reaches uvicorn / the worker directly and they stop cleanly.
set -e

case "$1" in
  api)
    alembic upgrade head
    exec uvicorn app.api.main:app --host 0.0.0.0 --port 8000
    ;;
  worker)
    exec python -m app.worker
    ;;
  *)
    # Anything else runs as given, e.g. `docker compose run --rm backend-api python -m app.seed`.
    exec "$@"
    ;;
esac
