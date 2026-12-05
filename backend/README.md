# RyChi backend

FastAPI + SQLAlchemy + Alembic on Postgres 17 (Python 3.13).

1. `cd backend`, then create the venv: `python3.13 -m venv .venv && source .venv/bin/activate`
2. Install: `pip install -e ".[dev]"`
3. Start Postgres (from the repo root): `docker compose -f docker-compose.dev.yml up -d postgres` (dev only: publishes 127.0.0.1:55432; the production `docker-compose.yml` publishes no database port)
4. Migrate: `alembic upgrade head` (uses `DATABASE_URL`, default `127.0.0.1:55432/rychi`)
5. Test DB (once): `docker compose -f docker-compose.dev.yml exec postgres createdb -U rychi rychi_test`
6. Run tests: `pytest -v` (uses `TEST_DATABASE_URL`, default `.../rychi_test`)
7. Seed the 14 hand-written charms (once, before the worker's first sync): `python -m app.seed`
8. Serve: `uvicorn app.api.main:app --reload`
9. Worker (Immich sync, cutouts, AI naming): `python -m app.worker`

Settings come from environment variables or `backend/.env` (see `app/config.py`). For local runs set at least
`MEDIA_DIR` (e.g. `../data/media`) and `MODELS_DIR` (e.g. `../data/models`); the defaults are the Docker paths `/data/...`.

End-to-end smoke test without Immich or llama-swap: `tests/e2e/fake_immich.py` (an album with 2 photos from `seed/images`;
`POST /_control/add` adds a third) and `tests/e2e/fake_llama.py` (answers with a valid description). Run both, point
`IMMICH_URL`/`IMMICH_API_KEY` and `LLAMA_SWAP_URL` at them, set `IMMICH_POLL_SECONDS=10`, and start the API, worker and client.

Check the AI connector (llama-swap): set `LLAMA_SWAP_URL` (and optionally `LLAMA_SWAP_MODEL`, `LLAMA_SWAP_VISION_MODEL`) in `backend/.env`, then run `python scripts/check_ai.py` from `backend/`.
