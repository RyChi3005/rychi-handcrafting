# RyChi Library Platform Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Turn the single Next.js site into `client/` + `admin/` + `backend/`, where photos in the owner's Immich "Charms" album are cut out, named by AI in EN/VI, and published automatically, all running in Docker on the home server.

**Architecture:** A Python FastAPI backend, run as two processes from one codebase (`api` and `worker`), owns Postgres, media files, the Immich poller, BiRefNet cutouts, llama-swap calls and the AI email helper. The Next.js client (public, via Cloudflare Tunnel) and the Next.js admin (tailnet only) talk to the backend over the internal Docker network. The client proxies media and `/api/assist` so it is the only public service.

**Tech Stack:** Python 3.13, FastAPI, SQLAlchemy 2 + Alembic, psycopg 3, httpx, rembg[cpu] (birefnet-general), Pillow + pillow-heif, numpy, scipy, pytest. Next.js 16.5 / React 19.3 / Tailwind 4 (both web apps), npm workspaces, Docker Compose, Postgres 17.

**Spec:** `docs/superpowers/specs/2026-12-04-rychi-library-platform-design.md`

## Global Constraints

- **No git commits until all three apps are initially ready** (owner's instruction). Every task ends with a *checkpoint* (all tests green) instead of a commit.
- Next.js code: read the relevant guide in `node_modules/next/dist/docs/` before writing it (AGENTS.md). `cacheComponents: true` stays on. `params` is a Promise. Route-segment `dynamic` is not supported.
- Custom CSS stays inside `@layer components` (otherwise it beats Tailwind utilities).
- Never fabricate prices, availability, stock, promises or materials. Never say a message was "sent".
- Only the client is public. The backend, Postgres and admin are never exposed through cloudflared.
- Text stored twice (EN + VI): name, description, features, alt text, image label. Tags are stored once as ids.
- Vocabularies: form ∈ `clasp | strap | other`; colors ⊂ `lilac, blush, rose, mint, forest, sky, pearl, clear, midnight`; motifs ⊂ `butterfly, flower, star, heart, bow, shell, beads`.
- Provenance per text/tag field is `ai` or `owner`. AI never writes a field whose provenance is `owner`.
- Public URL: `/{lang}/collections/{id}-{slug}`, resolved by `id`. A non-canonical ref redirects (308) to the canonical one.
- Placeholder name when AI is unavailable: EN `RyChi charm #{id}`, VI `Charm RyChi #{id}`.
- Cutout output: transparent PNG, full framing (never cropped), long edge 1800 px. Web variants: WebP widths 480, 960, 1600, plus a blur placeholder.
- Immich poll interval default 900 s (`IMMICH_POLL_SECONDS`). Images only; videos are skipped.
- Contact channel stays `rychi3005@gmail.com` (client `content/contact.ts`).
- Existing client behaviour that must survive: EN/VI routes and the `/vn` redirect, dark/light themes, reduced motion, the custom-request flow, and the MessageReview honesty rules.

## Review Focus

1. **Samsung originals can be HEIC/HEIF and up to 200 MP.** Decoding must work (pillow-heif), and memory must stay bounded: downscale to a 3000 px long edge *before* BiRefNet. Owned by Task 5.
2. **Restart or crash mid-processing, or the same asset listed twice:** no duplicate items or images, and stuck jobs resume. Owned by Tasks 7 and 8.
3. **Immich or llama-swap unreachable, or a wrong API key:** the worker keeps running, the error shows in `/admin/status`, and items still publish with placeholder names. Owned by Tasks 7 and 8.
4. **The AI returns junk** (non-JSON, unknown ids, empty strings, the wrong language for a field): it is sanitized, nothing owner-written is touched, and placeholders stay until valid text arrives. Owned by Task 4.
5. **An old or renamed link,** or a link to a hidden charm: renamed → 308 to the canonical URL; hidden or deleted → localized 404, not a crash. Owned by Tasks 6 and 12.

---

## File Structure

```
package.json                 root: npm workspaces ["client","admin"], scripts dev/test/lint per app
docker-compose.yml           postgres, backend-api, backend-worker, client, admin, cloudflared (profile "tunnel")
.env.example                 every variable listed in Task 14
README.md                    run, configure, Immich/phone/Tailscale setup
client/                      the current app, moved (everything except docs/ and scripts/cutout.py)
  lib/library.ts             backend fetch + cache tags (replaces content/catalog.ts at runtime)
  lib/ref.ts                 parse/format "12-mint-bear"
  app/api/assist/route.ts    proxy → backend /assist
  app/media/[...path]/route.ts  proxy → backend /media
  app/api/revalidate/route.ts   backend → client cache refresh
admin/                       Next.js admin
  proxy.ts                   Tailscale identity check
  lib/backend.ts             server-only backend client with admin token
  app/(library)/page.tsx, app/items/[id]/page.tsx, app/actions.ts
backend/
  pyproject.toml, Dockerfile, alembic.ini, alembic/versions/0001_initial.py
  app/config.py   app/db.py   app/models.py   app/vocab.py   app/schemas.py
  app/ai/llama_swap.py  app/ai/assist.py  app/ai/describe.py
  app/images/cutout.py  app/images/variants.py  app/images/storage.py
  app/immich.py   app/items.py
  app/pipeline/jobs.py  app/pipeline/sync.py  app/pipeline/process.py
  app/api/main.py app/api/public.py app/api/admin.py app/api/assist.py
  app/worker.py   app/seed.py   seed/charms.json  seed/images/*
  tests/…        one test module per app module
```

---

### Task 1: Move the site into `client/` and set up the workspace root

**Files:**
- Move: every current top-level project file into `client/` (`app/ components/ content/ i18n/ lib/ assets/ public/ proxy.ts next.config.ts tsconfig.json eslint.config.mjs package.json package-lock.json AGENTS.md .env.example`), and `.claude/launch.json` stays at the root, updated to run `npm run start -w client -- -p 3210`.
- Move: `scripts/cutout.py` → `backend/app/images/` (input for Task 5); `scripts/check-ai.mjs` → `backend/scripts/check_ai.py` (rewritten in Task 3).
- Create: root `package.json` (`"private": true, "workspaces": ["client","admin"]`, scripts `test`, `lint`, `typecheck` running in each workspace), root `.gitignore` (current rules plus `backend/.venv`, `__pycache__`, `.pytest_cache`, `/data`).
- Modify: `client/package.json` name `@rychi/client`.

- [ ] **Step 1:** Move the files, then run `npm install` at the root.
- [ ] **Step 2:** Run `npm run build -w client && npm test -w client && npm run lint -w client && npm run typecheck -w client`. Expected: 49+ static pages, 9 tests pass, no lint or type errors.
- [ ] **Step 3:** Start the client and check that `curl -s -o /dev/null -w "%{http_code}" localhost:3210/en` returns 200 and `/vn/collections` returns 308 → `/vi/collections`.
- [ ] **Step 4: Checkpoint**

---

### Task 2: Backend skeleton, data model, first migration

**Files:**
- Create: `backend/pyproject.toml`, which pins the deps: fastapi, uvicorn[standard], sqlalchemy>=2, alembic, psycopg[binary]>=3, pydantic-settings, httpx, pillow, pillow-heif, numpy, scipy, rembg[cpu]. Dev deps: pytest, pytest-asyncio, respx.
- Create: `backend/app/config.py`, `backend/app/db.py`, `backend/app/models.py`, `backend/app/vocab.py`, `alembic/…/0001_initial.py`, `backend/app/api/main.py`
- Test: `backend/tests/conftest.py`, `backend/tests/test_models.py`

**Interfaces:**
- Produces:
  - `Settings` (pydantic-settings, env-driven) with fields: `database_url`, `media_dir: Path = /data/media`, `models_dir: Path = /data/models`, `immich_url`, `immich_api_key`, `immich_album = "Charms"`, `immich_poll_seconds = 900`, `llama_swap_url | None`, `llama_swap_model | None`, `llama_swap_vision_model | None`, `llama_swap_api_key | None`, `llama_swap_timeout_ms = 120000`, `admin_token`, `client_revalidate_url | None`, `revalidate_token | None`.
  - `get_settings() -> Settings` (cached).
  - `SessionLocal`, `get_session()` FastAPI dependency.
- `models.py`:
  - `Item`: id, slug, status (`ItemStatus`: new, processing, published, hidden, failed), name_en, name_vi, description_en, description_vi, features_en: list[str], features_vi: list[str], form, colors: list[str], motifs: list[str], provenance: dict[str, "ai"|"owner"], featured: bool, sort_order: int, created_at, published_at, error.
  - `ItemImage`: id, item_id, position, immich_asset_id (unique, nullable), taken_at, source_checksum, original_path, cutout_path, width, height, blur (data URL), alt_en, alt_vi, label_en, label_vi, hidden: bool, status (`ImageStatus`: new, processing, ready, failed), error.
  - `SlugHistory`: item_id, slug.
  - `Job`: id, kind (`process_image`, `describe_item`, `cutout_image`), target_id, status (queued, running, done, failed), attempts, run_after, last_error, locked_at.
  - `SyncState`: singleton row; last_checked_at, last_new_item_at, last_error, sync_requested: bool.
- `vocab.py`: `FORMS`, `COLORS`, `MOTIFS` as tuples, with the exact ids from Global Constraints.
- `GET /health` → `{"ok": true}`.

Tests run against Postgres from `TEST_DATABASE_URL` (start it with `docker compose up -d postgres`). `conftest.py` creates a fresh schema per session and wraps each test in a transaction that it rolls back.

- [ ] **Step 1: Write failing tests**: `test_item_defaults` checks that a new `Item` has status `new`, provenance `{}`, and featured False. `test_immich_asset_id_unique` checks that inserting two `ItemImage` rows with the same `immich_asset_id` raises `IntegrityError`. `test_health` uses a TestClient: `GET /health` returns 200 `{"ok": true}`.
- [ ] **Step 2:** Run `cd backend && pytest tests/test_models.py -v`. Expected: FAIL (modules missing).
- [ ] **Step 3:** Implement config, db, models and vocab. Generate `0001_initial.py` with Alembic autogenerate and review it.
- [ ] **Step 4:** Run `alembic upgrade head` against the test DB, then `pytest -v`. Expected: PASS.
- [ ] **Step 5: Checkpoint**

---

### Task 3: llama-swap client and the AI email helper (ported from TypeScript)

**Files:**
- Create: `backend/app/ai/llama_swap.py`, `backend/app/ai/assist.py`, `backend/app/api/assist.py`, `backend/scripts/check_ai.py`
- Port from: `client/lib/ai/assist.ts`, `client/lib/ai/llama-swap.ts`, `client/app/api/assist/route.ts`
- Test: `backend/tests/test_assist.py`, `backend/tests/test_llama_swap.py`

**Interfaces:**
- Produces:
  - `class AssistError(Exception)` with `code: Literal["not_configured","unreachable","bad_response","timeout"]`.
  - `async def chat(messages: list[dict], *, json: bool = False, max_tokens: int = 600, temperature: float = 0.3, model: str | None = None, images: list[bytes] | None = None) -> str`. `images` are sent as OpenAI `image_url` data-URL parts. Retries once without `response_format` on a 400. Strips `<think>…</think>`. When no model is configured, it auto-picks the first model from `/v1/models`.
  - `assist.py`: `tailor_email_prompt(lang, message) -> list[dict]`, `clean_email(reply) -> str`, `email_keeps_facts(original, tailored) -> bool`. These are the same rules as the TS version.
  - `POST /assist {locale, message}` → `{email}` or `{error}`, with status codes 503 not_configured, 429 rate_limited (8 per 60 s per `X-Forwarded-For` client), 400 invalid_input (empty or longer than 4000 chars), 422 lost_details, 502 unavailable, 504 timeout. It makes one retry before 422.
  - `GET /assist` → `{enabled: bool}`.

- [ ] **Step 1: Write failing tests:** port all four tests from `client/lib/ai/assist.test.ts` exactly, including their assertions. `test_chat_retries_without_json_mode_on_400` uses respx: the first call returns 400, the second returns 200 with `"<think>x</think>Hi"`, and the expected result is `"Hi"`. `test_chat_sends_images_as_data_urls`. `test_assist_endpoint_lost_details` uses a mocked chat that drops "2" from "Quantity: 2", and expects a 422 response with `{"error":"lost_details"}`.
- [ ] **Step 2:** Run `pytest tests/test_assist.py tests/test_llama_swap.py -v`. Expected: FAIL.
- [ ] **Step 3:** Implement. `check_ai.py` is the Python port of `check-ai.mjs`. It also checks the vision model with a 64×64 test PNG.
- [ ] **Step 4:** Run the tests. Expected: PASS.
- [ ] **Step 5: Checkpoint**

---

### Task 4: Vision description and sanitizing

**Files:**
- Create: `backend/app/ai/describe.py`
- Test: `backend/tests/test_describe.py`

**Interfaces:**
- Consumes: `chat()` from Task 3, and `FORMS/COLORS/MOTIFS` from Task 2.
- Produces:
  - `describe_prompt() -> list[dict]`. The system prompt asks for one JSON object `{name_en, name_vi, description_en, description_vi, features_en[], features_vi[], alt_en, alt_vi, form, colors[], motifs[]}`. It requires describing only what is visible, a name of at most 4 words, a description of at most 2 sentences, 2 to 5 features, and allowed ids only. It forbids prices, availability, materials and promises, and requires Vietnamese fields to be in Vietnamese.
  - `Description` dataclass with the same fields.
  - `sanitize_description(raw: object) -> Description | None`. Unknown ids are dropped, duplicates are removed, and strings are trimmed and length-capped (name 60, description 400, feature 80, alt 200). The function returns None if any of name_en, name_vi, description_en or description_vi is empty after cleaning. A missing or invalid `form` becomes `"other"`.
  - `async def describe_image(png: bytes) -> Description | None`, which wraps `chat(..., json=True, model=settings.llama_swap_vision_model, images=[png])` and `parse_json_object`.

- [ ] **Step 1: Write failing tests:**
  - `test_sanitize_drops_unknown_ids`: `{"colors":["mint","gold"],"motifs":["star","dragon"],"form":"necklace", ...valid text}` gives colors `["mint"]`, motifs `["star"]` and form `"other"`.
  - `test_sanitize_rejects_empty_names` returns None.
  - `test_sanitize_caps_lengths`: a 500-char name gives a result of length 60.
  - `test_parse_json_from_fenced_reply`.
  - `test_describe_image_returns_none_on_non_json`: mocked chat returns `"sorry"`, and the result is None.
- [ ] **Step 2:** Run `pytest tests/test_describe.py -v`. Expected: FAIL.
- [ ] **Step 3:** Implement. Put `parse_json_object` here, a port of the TS `parseJsonObject`.
- [ ] **Step 4:** Run the tests. Expected: PASS.
- [ ] **Step 5: Checkpoint**

---

### Task 5: Cutout, web variants and storage

**Files:**
- Create: `backend/app/images/cutout.py` (from the moved `cutout.py`), `backend/app/images/variants.py`, `backend/app/images/storage.py`
- Test: `backend/tests/test_images.py`

**Interfaces:**
- Produces:
  - `load_photo(data: bytes, max_edge: int = 3000) -> PIL.Image` (RGB). It registers pillow-heif, applies `exif_transpose`, and downscales with `Image.draft`/`thumbnail` before converting to RGB.
  - `class Cutter`. Its constructor takes a lazy `rembg.new_session("birefnet-general")` with `U2NET_HOME`/model home set to `settings.models_dir`. `Cutter.cut(img) -> PIL.Image` returns RGBA. The long edge is 1800, framing is full, the background is un-mixed with the plate algorithm from the old script, and RGB is zeroed where alpha is 0. The mask function is injectable so tests can pass a fake.
  - `make_variants(cutout: Image) -> dict[str, bytes]` with keys `w480`, `w960`, `w1600` (WebP, quality 82, alpha kept) and `blur`, a data URL of a 16 px-wide WebP.
  - `storage.image_dir(image_id) -> Path` (`media_dir/{image_id}/`), `save_bytes(image_id, name, data)`, and `media_path(image_id, name) -> Path | None`. The latter rejects names outside {`original.jpg`, `cutout.png`, `w480.webp`, `w960.webp`, `w1600.webp`}.

- [ ] **Step 1: Write failing tests:**
  - `test_load_photo_heic`: write a 4000×3000 HEIC with pillow-heif, load it, and expect size (3000, 2250).
  - `test_load_photo_respects_exif_rotation`: a 400×200 JPEG with orientation 6 gives (200, 400).
  - `test_cut_keeps_framing_and_zeroes_empty_rgb`: use a fake mask with the left half 255 and the right half 0 on a 2400×1200 image. Expect size (1800, 900), right-half alpha 0, and RGB 0 there.
  - `test_variants_widths`: the decoded WebP widths are 480, 960 and 1600, and blur starts with `data:image/webp;base64,`.
  - `test_media_path_rejects_traversal`: `media_path(1, "../x")` returns None.
  - Mark one end-to-end BiRefNet test `@pytest.mark.slow` (skipped unless `RUN_SLOW=1`) that cuts `backend/seed/images/20261022_212425.jpg`.
- [ ] **Step 2:** Run `pytest tests/test_images.py -v`. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run `pytest tests/test_images.py -v`. Expected: PASS. Optionally run `RUN_SLOW=1`.
- [ ] **Step 5: Checkpoint**

---

### Task 6: Item rules: provenance, slugs, merge, split, visibility

**Files:**
- Create: `backend/app/items.py`, `backend/app/schemas.py`
- Test: `backend/tests/test_items.py`

**Interfaces:**
- Produces (all take a `Session`):
  - `slugify(name_en: str) -> str` (ASCII, lowercase, hyphens, ≤ 60 chars, `"charm"` if empty).
  - `apply_ai_description(item, d: Description) -> None` sets only the fields whose provenance is not `owner`, marks them `ai`, re-slugs, and records the old slug in `SlugHistory` when it changes.
  - `apply_placeholder(item) -> None` writes the placeholder names (Global Constraints) and empty descriptions, with provenance `ai`.
  - `owner_edit(item, changes: dict) -> None` validates tags against the vocab, sets the fields, and marks them `owner`. Changing `name_en` re-slugs, with history.
  - `merge(session, main_id: int, other_ids: list[int]) -> Item`. The images of the others move to main, appended in order. The others are deleted, and their slugs are added to main's `SlugHistory`.
  - `split(session, image_id: int) -> Item` moves the image into a new item (status `new`, queued for describe). It refuses if the image is the item's only image.
  - `reorder(session, item_id, image_ids: list[int])`, where position 0 is the main photo.
  - `public_status(item) -> bool`: published, not hidden, and at least one image that is ready and not hidden.
  - `resolve_ref(session, ref: str) -> tuple[Item | None, bool]`: an item and a flag `canonical`. It parses the leading `\d+`.
- `schemas.py`: `Localized{en,vi}`, `ImageOut{id,width,height,alt:Localized,label:Localized|None,blur,src:{w480,w960,w1600,cutout}}`, `ItemOut{id,slug,ref,name,description,features:{en:list,vi:list},form,colors,motifs,featured,images}`, `AdminItemOut(ItemOut)` plus `status, provenance, error, image statuses`.

- [ ] **Step 1: Write failing tests:**
  - `test_ai_does_not_overwrite_owner_fields`: after `owner_edit(name_en="Mint bear")`, applying an AI description leaves name_en as "Mint bear" and updates description_en.
  - `test_rename_keeps_old_slug_redirectable`: `resolve_ref("12-old-name")` returns the item with canonical False.
  - `test_resolve_unknown_or_garbage_ref`: both `"999-x"` and `"abc"` return `(None, False)`.
  - `test_merge_moves_images_and_slugs`.
  - `test_split_refuses_last_image`.
  - `test_owner_edit_rejects_unknown_color` raises `ValueError`.
  - `test_public_status_requires_ready_visible_image`.
- [ ] **Step 2:** Run `pytest tests/test_items.py -v`. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run the tests. Expected: PASS.
- [ ] **Step 5: Checkpoint**

---

### Task 7: Immich client and album sync

**Files:**
- Create: `backend/app/immich.py`, `backend/app/pipeline/sync.py`
- Test: `backend/tests/test_sync.py`

**Interfaces:**
- Produces:
  - `class Immich(base_url, api_key)`. It sends the header `x-api-key`. Read the Immich API docs for the installed version (TrueNAS app) and confirm the endpoint paths before coding. Methods: `find_album(name) -> str | None` (album id), `album_image_assets(album_id) -> list[AssetRef{id, checksum, taken_at, type}]`, and `download_original(asset_id) -> bytes`.
  - `sync_once(session, immich) -> SyncResult{new: int, hidden: int}`. It handles only assets with `type == "IMAGE"`. Each unseen asset id becomes a new `Item` (status `new`) plus an `ItemImage`, and a `process_image` job is enqueued. This must be idempotent: on conflict over `immich_asset_id` it does nothing. Images whose asset left the album are set `hidden`. The function updates `SyncState`. On any error it records `last_error` and returns without raising.

- [ ] **Step 1: Write failing tests** (respx fakes Immich):
  - `test_sync_creates_items_for_new_images_only`: 2 images and 1 video give new == 2.
  - `test_sync_is_idempotent`: running it twice gives 2 items in total.
  - `test_asset_removed_from_album_hides_image`.
  - `test_wrong_api_key_records_error`: a 401 response sets `SyncState.last_error` to a string containing "401", and the function doesn't raise.
  - `test_album_missing_records_error`.
- [ ] **Step 2:** Run `pytest tests/test_sync.py -v`. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run the tests. Expected: PASS.
- [ ] **Step 5: Checkpoint**

---

### Task 8: Job queue and worker pipeline

**Files:**
- Create: `backend/app/pipeline/jobs.py`, `backend/app/pipeline/process.py`, `backend/app/worker.py`
- Test: `backend/tests/test_pipeline.py`

**Interfaces:**
- Consumes: Tasks 4–7.
- Produces:
  - `enqueue(session, kind, target_id, run_after=None)`, deduplicated against an existing queued or running job with the same (kind, target_id).
  - `claim_next(session) -> Job | None` uses `SELECT … FOR UPDATE SKIP LOCKED` on queued jobs with `run_after <= now`. It also reclaims `running` jobs whose `locked_at` is more than 30 min old.
  - `finish(job)` and `fail(job, err)`. A failure retries with backoff 1 min, 5 min, 30 min, 2 h, then marks the job failed after 5 attempts.
  - `process_image(session, image_id, immich, cutter)`: download, `load_photo`, save `original.jpg`, cut, save the cutout and variants, set the image `ready`, then publish the item. If AI is not configured or fails, it calls `apply_placeholder`, enqueues `describe_item` with `run_after` +30 min, and publishes anyway. If the cutout fails, the image and item get `failed` with the error.
  - `describe_item(session, item_id)` calls `describe_image` on the main image's cutout PNG and applies the result with `apply_ai_description`. It also sets each image's alt text when that alt's provenance isn't owner.
  - After any publish or change visible to the public, it POSTs to `client_revalidate_url` with header `x-revalidate-token`. Errors are ignored but logged.
  - `worker.py main()` loops forever: it runs `sync_once` every `immich_poll_seconds` (and immediately when `SyncState.sync_requested` is true, then clears it), otherwise it claims and runs a job, then sleeps 2 s when idle. It processes one job at a time.

- [ ] **Step 1: Write failing tests** (with fake Immich, fake cutter and mocked describe):
  - `test_process_publishes_with_ai_text`.
  - `test_process_publishes_placeholder_when_ai_down`: the name is `"RyChi charm #<id>"` / `"Charm RyChi #<id>"`, and a describe job is queued.
  - `test_cutout_failure_marks_failed_and_retries`: attempts goes 1 → 2, and `run_after` is about +5 min.
  - `test_stale_running_job_is_reclaimed`.
  - `test_enqueue_dedupes`.
  - `test_revalidate_called_on_publish`.
- [ ] **Step 2:** Run `pytest tests/test_pipeline.py -v`. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run the tests. Expected: PASS.
- [ ] **Step 5: Checkpoint**

---

### Task 9: Public API and media

**Files:**
- Create: `backend/app/api/public.py`. Modify `backend/app/api/main.py` to include the public, assist and admin routers.
- Test: `backend/tests/test_public_api.py`

**Interfaces:**
- Produces:
  - `GET /public/items?form=&color=&motif=` → `list[ItemOut]`, containing only `public_status` items. Order: featured first, then sort_order, then published_at descending. Repeated `color`/`motif` params use AND semantics.
  - `GET /public/items/{ref}` → `{item: ItemOut, canonical_ref: str}`, or 404 if the item is missing or not public.
  - `GET /media/{image_id}/{name}` serves the file via `media_path`, with `Cache-Control: public, max-age=31536000, immutable`. It returns 404 for hidden images, images of non-public items, and unknown names.

- [ ] **Step 1: Write failing tests:**
  - `test_list_excludes_hidden_failed_unpublished`.
  - `test_filters_and`: `color=mint&color=pearl` returns only items with both.
  - `test_item_by_old_ref_reports_canonical`.
  - `test_media_404_for_hidden_item`.
  - `test_media_cache_header`.
- [ ] **Step 2:** Run `pytest tests/test_public_api.py -v`. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run the tests. Expected: PASS.
- [ ] **Step 5: Checkpoint**

---

### Task 10: Admin API

**Files:**
- Create: `backend/app/api/admin.py`
- Test: `backend/tests/test_admin_api.py`

**Interfaces:**
- Every `/admin/*` route requires the header `x-admin-token == settings.admin_token` (otherwise 401) and the header `x-admin-user` (the login, which is logged with each change).
- Routes:
  - `GET /admin/items?status=&q=` → `list[AdminItemOut]`
  - `GET /admin/items/{id}`
  - `PATCH /admin/items/{id}` (body: any of the text/tag fields, `featured`, `sort_order`) → `owner_edit`
  - `POST /admin/items/{id}/hide` and `/unhide`
  - `DELETE /admin/items/{id}` (deletes the item and its media files; the Immich asset id is kept in a `deleted_assets` set so sync won't re-import it). This adds `DeletedAsset(immich_asset_id)` to the models with migration `0002`.
  - `POST /admin/items/merge {main_id, other_ids}`
  - `POST /admin/images/{id}/split`
  - `PUT /admin/items/{id}/order {image_ids}`
  - `PATCH /admin/images/{id} {alt_en?, alt_vi?, label_en?, label_vi?, hidden?}`
  - `POST /admin/items/{id}/rerun-ai` enqueues `describe_item`, applied only to non-owner fields.
  - `POST /admin/images/{id}/rerun-cutout`
  - `POST /admin/items/{id}/translate {field, from: "en"|"vi"}`. It uses `chat()` to translate that one field into the other language, marks the result `ai`, and returns 503 if AI is not configured.
  - `GET /admin/status` → `{last_checked_at, last_new_item_at, last_error, queue: {queued, running, failed}, ai_enabled, vision_enabled}`
  - `POST /admin/sync-now` (sets `SyncState.sync_requested`)
- Every mutation triggers client revalidation.

- [ ] **Step 1: Write failing tests:**
  - `test_admin_requires_token`: 401 without the header.
  - `test_patch_marks_owner`.
  - `test_delete_prevents_reimport`: after deleting, `sync_once` with the same asset creates no item.
  - `test_merge_endpoint`.
  - `test_status_shape`.
  - `test_translate_503_without_ai`.
- [ ] **Step 2:** Run `pytest tests/test_admin_api.py -v`. Expected: FAIL.
- [ ] **Step 3:** Implement, including migration `0002_deleted_assets`. Teach `sync_once` to skip deleted assets.
- [ ] **Step 4:** Run `pytest -v`, the whole backend suite. Expected: PASS.
- [ ] **Step 5: Checkpoint**

---

### Task 11: Seed import of the current 14 charms

**Files:**
- Create: `backend/seed/charms.json`, `backend/seed/images/` (copy the original photos from `client/assets/` plus the existing BiRefNet cutouts from `client/assets/cutout/`), and `backend/app/seed.py` (`python -m app.seed`).
- Test: `backend/tests/test_seed.py`

**Interfaces:**
- `charms.json` is generated once from `client/content/catalog.ts`. Each entry: `{name:{en,vi}, summary:{en,vi} → description, seen:[{en,vi}] → features, form, colors, motifs, featured, images:[{file, cutout, alt:{en,vi}, label:{en,vi}}]}`.
  - **Re-tag by eye** from the photos into the 9-colour and motif vocabularies.
  - Drop `crop`, `video`, `price`, `available` and `options`.
  - The smoky triple loop uses `derived-smoky-triple-loop-poster.jpg` as its only photo.
  - Also drop detail-crop image entries, keeping whole photos only. That leaves 14 items and 15 photos.
- `seed()` is idempotent: it skips if any item exists. It creates items with every field's provenance set to `owner`, status `published`, and images `ready`. The provided cutout is used and only variants are generated, with no BiRefNet run.

- [ ] **Step 1: Write failing tests:** `test_seed_counts` gives 14 items, 15 images, and all items public. `test_seed_idempotent`. `test_seed_tags_in_vocab`.
- [ ] **Step 2:** Run `pytest tests/test_seed.py -v`. Expected: FAIL.
- [ ] **Step 3:** Write `charms.json` (with the by-eye re-tagging) and `seed.py`.
- [ ] **Step 4:** Run the tests. Expected: PASS.
- [ ] **Step 5: Checkpoint**

---

### Task 12: Client reads the library from the backend

**Files:**
- Create: `client/lib/library.ts`, `client/lib/ref.ts`, `client/lib/ref.test.ts`, `client/app/media/[...path]/route.ts`, `client/app/api/revalidate/route.ts`
- Modify:
  - `client/app/api/assist/route.ts`: becomes a thin proxy to `${BACKEND_URL}/assist` that forwards `x-forwarded-for`.
  - `client/lib/view.ts`: drop `priceFor`. `CardData` is built from `ItemOut`. The image becomes `{src, width, height, blur}`.
  - `client/components/ProductCard.tsx`, `ProductGallery.tsx`, `CollectionBrowser.tsx`: render remote variants through `next/image` with a custom loader that maps width → `/media/{id}/w480|w960|w1600.webp`. Filters use `form`, `colors` (9) and `motifs`.
  - `client/app/[lang]/collections/[slug]` → rename the segment to `[ref]`: canonical redirect (308) when the ref isn't canonical, `notFound()` when the item is missing.
  - Home, collections, product and about pages, plus `client/i18n/dictionaries/en.ts|vi.ts`: copy changes from shop to inspiration library.
    - Remove the price block and "Ask for price".
    - The product CTA becomes EN "I'd like something like this" / VI "Mình muốn một mẫu như thế này". `buildProductInquiry` keeps the link line.
    - Write the rest of the copy in the site's existing voice.
  - `client/content/catalog.ts`: delete it; its labels move to `client/content/vocab.ts` (form, colour and motif labels plus swatches, merging `customize.ts` colours).
  - Delete `client/lib/ai/` and `client/scripts`.
  - `client/next.config.ts`: images use the custom loader.
- Test: `client/lib/ref.test.ts`, plus the existing `inquiry.test.ts` updated for the new CTA wording.

**Interfaces:**
- Consumes: backend `GET /public/items`, `GET /public/items/{ref}` and `GET /media/...` (Task 9), and backend `POST /assist` (Task 3).
- Produces:
  - `parseRef(ref: string): number | null` and `formatRef(id: number, slug: string): string`.
  - `getLibrary(): Promise<ItemOut[]>` and `getItem(ref): Promise<{item, canonicalRef} | null>`. Both are cached with the tag `"library"`; read the Next 16 caching docs (`use cache`, `cacheTag`, `cacheLife`) first. If the backend is unreachable, they return the last cached data, or else an empty list. The page then shows a friendly "Collection is updating" state, never a 500.
  - `POST /api/revalidate` with header `x-revalidate-token == REVALIDATE_TOKEN` calls `revalidateTag("library")`. Otherwise it returns 401.
  - `GET /media/[...path]` streams from `${BACKEND_URL}/media/...`, passing the status and cache headers through. Path segments are validated to be `\d+` and an allowed name.
- Env: `BACKEND_URL` (internal, e.g. `http://backend-api:8000`) and `REVALIDATE_TOKEN`.

- [ ] **Step 1: Write failing tests** (`client/lib/ref.test.ts`): `parseRef("12-mint-bear") === 12`, `parseRef("12") === 12`, `parseRef("abc") === null`, `parseRef("0-x") === null`, `parseRef("-1") === null`, and `formatRef(12,"mint-bear") === "12-mint-bear"`.
- [ ] **Step 2:** Run `npm test -w client`. Expected: FAIL on the ref tests.
- [ ] **Step 3:** Implement `ref.ts`, then the library layer, routes and component changes (read the Next docs first).
- [ ] **Step 4:** Run `npm test -w client && npm run typecheck -w client && npm run lint -w client`. Expected: PASS.
- [ ] **Step 5:** With the seeded backend running (`docker compose up -d postgres backend-api` and `python -m app.seed`) and `npm run build -w client && npm run start -w client`:
  - `/en/collections` lists 14 charms.
  - `/en/collections/<id>-<oldslug>` → 308 to the canonical ref.
  - `/en/collections/99999-x` → 404 page.
  - `/vi/...` shows Vietnamese names.
  - The page has no price text (`curl … | grep -ci "price"` → 0 on the charm page).
  - With the backend stopped, `/en/collections` still returns 200.
- [ ] **Step 6: Checkpoint**

---

### Task 13: Admin app

**Files:**
- Create: `admin/` Next.js 16 app (`@rychi/admin`) with:
  - `proxy.ts`
  - `lib/backend.ts` (server-only)
  - `app/layout.tsx` and `app/page.tsx` (library grid plus status line)
  - `app/items/[id]/page.tsx` (editor)
  - `app/actions.ts` (Server Actions)
  - `lib/allowed.ts` and `lib/allowed.test.ts`
- Share with the client: import design tokens and `Sheet`, `Icon`, `ThemeToggle` from `@rychi/client` through the workspace (`transpilePackages: ["@rychi/client"]`). Copy small pieces only if importing proves awkward.

**Interfaces:**
- Consumes: the Task 10 routes.
- `proxy.ts` reads the `Tailscale-User-Login` header that `tailscale serve` sets.
  - If `ADMIN_ALLOWED_LOGINS` (comma-separated) is set and the login isn't in it, or the header is missing, it returns 403 with a short "Not allowed" page.
  - Local development: `ADMIN_DEV_USER` substitutes for the header only when `NODE_ENV !== "production"`.
- `isAllowed(login: string | null, allowList: string | undefined, devUser?: string): boolean` lives in `lib/allowed.ts`.
- `lib/backend.ts`: `backend<T>(path, init?)` adds the `x-admin-token` and `x-admin-user` headers. It's only usable on the server.
- Screens (English UI is enough for admin):
  - **Library:** a grid with status chips (new, processing, published, hidden, failed) and a search box. Multi-select → "Merge into one charm" (choose the main item), featured toggle, hide/unhide.
  - **Status line:** "Last new photo: … · Last checked Immich: … · Queue: n", plus errors and a "Check Immich now" button.
  - **Item editor:**
    - photo strip with drag or arrow reordering, set as main photo, split, hide photo, re-run cutout;
    - original vs cutout preview;
    - EN/VI fields side by side (name, description, features, alt text), each with an "AI" or "Edited by you" badge and an "Update the other language" button;
    - tag pickers drawn from the vocabularies;
    - re-run AI, and delete (with a confirm that says it cannot be undone).

- [ ] **Step 1: Write failing tests** (`admin/lib/allowed.test.ts`): `isAllowed("me@x", "me@x,you@y") === true`, `isAllowed("kid@x", "me@x") === false`, `isAllowed(null, "me@x") === false`, `isAllowed("any@x", undefined) === true`, and in production `isAllowed(null, undefined, "dev") === false`.
- [ ] **Step 2:** Run `npm test -w admin`. Expected: FAIL.
- [ ] **Step 3:** Implement the app (read the Next docs for Server Actions and proxy first).
- [ ] **Step 4:** Run `npm test -w admin && npm run typecheck -w admin && npm run lint -w admin`. Expected: PASS.
- [ ] **Step 5:** Run against the seeded backend with `ADMIN_DEV_USER=dev`.
  - Edit a name, and expect an "Edited by you" badge, with the client showing the new name after the revalidate call.
  - Merge two charms, and expect the client to show one charm with two photos.
  - Request with a disallowed login header, and expect 403.
- [ ] **Step 6: Checkpoint**

---

### Task 14: Docker, configuration, docs, end-to-end smoke

**Files:**
- Create: `backend/Dockerfile` (python:3.13-slim; installs deps; entrypoints `api`: `alembic upgrade head && uvicorn app.api.main:app --host 0.0.0.0 --port 8000`, `worker`: `python -m app.worker`), `client/Dockerfile` and `admin/Dockerfile` (Next standalone output, multi-stage, workspace-aware), `docker-compose.yml`, `.env.example`, `README.md` (rewritten), and `backend/tests/e2e/fake_immich.py` plus `fake_llama.py`.
- Compose:
  - Services: `postgres` (volume `pgdata`, healthcheck), `backend-api` and `backend-worker` (same image, volumes `media:/data/media` and `models:/data/models`), `client` (port `${CLIENT_PORT:-3000}`), `admin` (published only on `${ADMIN_BIND:-127.0.0.1}:3001`), and `cloudflared` (`profiles: ["tunnel"]`, `TUNNEL_TOKEN`).
  - `backend-api` and `postgres` publish no host ports.
  - README: run `tailscale serve --bg --https=443 http://127.0.0.1:3001` on the host for admin.
- `.env.example` variables:
  - `POSTGRES_PASSWORD`, `DATABASE_URL`
  - `IMMICH_URL`, `IMMICH_API_KEY`, `IMMICH_ALBUM=Charms`, `IMMICH_POLL_SECONDS=900`
  - `LLAMA_SWAP_URL`, `LLAMA_SWAP_MODEL`, `LLAMA_SWAP_VISION_MODEL`, `LLAMA_SWAP_API_KEY`, `LLAMA_SWAP_TIMEOUT_MS=120000`
  - `ADMIN_TOKEN`, `ADMIN_ALLOWED_LOGINS`, `REVALIDATE_TOKEN`, `CLIENT_PORT`, `ADMIN_BIND`, `TUNNEL_TOKEN`
  - In Docker, llama-swap on the host is reached at `http://host.docker.internal:<port>` (add `extra_hosts: host-gateway`).
- README also covers:
  - the phone setup (Immich backs up the "Charms" album with album sync on; Tailscale with the optional MacroDroid 00:00/06:00 broadcasts and the battery settings);
  - creating an Immich read-only API key;
  - seeding;
  - backups (`pgdata` and `media`).

- [ ] **Step 1:** Write `fake_immich.py` (serves one album with 2 images from `backend/seed/images`) and `fake_llama.py` (returns a valid description JSON).
- [ ] **Step 2:** Run `docker compose up -d --build` with `IMMICH_URL` and `LLAMA_SWAP_URL` pointing at the fakes. Expected: all services healthy.
- [ ] **Step 3:** Smoke checks.
  - Within 2 poll cycles (set `IMMICH_POLL_SECONDS=10` for the test), `GET` of the client's `/en/collections` shows 16 charms (14 seeded plus 2 new) with AI names.
  - `curl` to the backend port from the host fails, because it isn't published.
  - Admin answers only on `ADMIN_BIND`.
  - Stop the fake llama, add a third asset, and expect it to appear named `RyChi charm #<id>`.
- [ ] **Step 4:** Run the whole suite: `cd backend && pytest -v`, then `npm test && npm run typecheck && npm run lint` at the root. Expected: all PASS.
- [ ] **Step 5: Checkpoint.** All three apps are initially ready. Tell the owner, who decides on the first commit.
