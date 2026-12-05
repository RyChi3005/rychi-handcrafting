# RyChi library platform — client, admin, backend

Date: 2026-12-04 · Status: draft for approval (builder-checked)

## Intent

RyChi's website is an **inspiration library**, not a shop. Visitors browse RyChi's
handmade charms to show the style they like, then email RyChi ("something like this",
or a custom request). Nothing is sold on the site; no prices, stock or checkout.

The owner should never have to "update the website". Their whole routine is:
**photograph a charm on the phone into the "Charms" album**. Overnight it reaches the
home server, the background is removed, an AI suggests a name, description and tags in
English and Vietnamese, and it appears on the site automatically. A private admin is
for fixing things afterwards, not for approving.

## Goals

- Automatic pipeline: phone album → Immich → backend → published on the client.
- Clean transparent cutouts (BiRefNet quality, as in the current site).
- Bilingual (EN / VI) names and descriptions written by AI; owner can correct them.
- Private admin to edit text and tags, hide/delete items, re-run AI or cutout, and see
  pipeline health.
- AI email helper moves from the client into the backend.
- Everything runs in Docker on the owner's home server.

## Non-goals (v1)

- Selling: prices, availability, options, cart, payments.
- Videos (skip video assets in the album; photos only).
- Manual image editing in admin (crop, retouch). Re-running the cutout is enough.
- Multiple admin users or roles.
- Google Photos integration (Google closed library reading to third-party apps on
  2025-03-31; Picker API is manual only).

## Anti-goals (would be failures even if it "works")

- Anything outside the "Charms" album ever appearing on the public site.
- The family photo library (Immich) or the admin becoming reachable from the internet.
- AI text that invents prices, availability, promises or materials not visible.
- An AI re-run overwriting text the owner edited by hand.
- A pipeline failure that nobody can see (silent gaps).
- Claiming an email was "sent" (existing rule: we only open a draft / copy text).

## Environment and constraints

- **Home 1**: home server (Docker host) and TrueNAS (runs Immich) on the same LAN and
  on the owner's tailnet. **Home 2**: the owner's phone (Samsung S25 Ultra), different
  network.
- Phone reaches Immich over Tailscale. Owner may schedule Tailscale 00:00–06:00 with
  MacroDroid broadcasts (`com.tailscale.ipn.CONNECT_VPN` / `DISCONNECT_VPN`); Immich
  app backs up only the "Charms" device album, with album sync on.
- Public access to the client: **Cloudflare Tunnel**. Admin: **tailnet only**. Backend
  and database: internal Docker network only.
- llama-swap (OpenAI-compatible) is reachable by URL; may live on another machine.
- Home server hardware unknown → assume **CPU only**; BiRefNet needs ~2–4 GB RAM while
  running and may take up to ~1 min per photo. Processing is a background queue.
- Git: **no commits until all three apps are initially ready** (owner's instruction).
- Next.js 16 (App Router, `cacheComponents`) per AGENTS.md: read
  `node_modules/next/dist/docs/` before writing Next code.

## Approaches considered

**Backend**
1. **Python FastAPI, web API + background worker, Postgres — chosen.** Cutout
   (rembg/BiRefNet + numpy/scipy edge un-mixing) is native Python; one backend codebase.
2. TypeScript API + separate Python cutout service — one language for most code but
   two runtimes and a job hand-off.
3. All TypeScript with onnxruntime-node — would re-implement rembg pre/post-processing;
   least proven where quality matters most.

**Client and admin**
1. **Next.js for both — chosen.** Client already built and verified; admin reuses its
   components and look; two languages total (TypeScript, Python).
2. Rust (Leptos) for both — tiny/fast servers but a full client rewrite and slower UI work.
3. Next.js client + Rust admin — three languages, nothing shared.

**Phone → server**
1. **Immich (existing, on TrueNAS) — chosen.** Album membership kept; backend reads it
   via API.
2. Folder sync app (Syncthing-Fork / FolderSync) to a watched folder.
3. Google Photos Picker in admin (manual every time).

## Architecture

```
Phone ──Tailscale──► Immich (TrueNAS, home 1)
                         ▲  read-only API key, LAN
                         │
             ┌───────────┴──────────── home server (docker compose) ───────────────┐
             │  backend-worker  ── polls album, cutout, AI naming ──┐              │
             │  backend-api     ── REST + media ◄────────────────── Postgres       │
             │      ▲     ▲                                         media volume  │
             │      │     └──────── admin (Next.js) ◄── tailnet only (tailscale serve)
             │      └────────────── client (Next.js) ◄── cloudflared ◄── internet │
             └──────────────────────────────────────────────────────────────────────┘
             backend ──► llama-swap (URL, any machine)
```

Repo layout (three top-level apps, plus root orchestration):

```
client/    Next.js public site (current app moved here)
admin/     Next.js private admin
backend/   FastAPI app: api + worker entrypoints, migrations, tests
docker-compose.yml  .env.example  README.md  docs/
```

Client and admin are npm workspaces from the root so admin can import the client's
design tokens and a few components without a fourth top-level folder (how exactly is
the builder's call; small duplication is acceptable).

## Data model (Postgres)

**A charm can have several photos.** Every new photo starts as its own charm; the owner
merges photos of the same charm in admin (decided by the owner). Hence two tables:

`items` — one per charm shown on the site:
- `id` (permanent number), `slug` (cosmetic, from the EN name), old slugs kept for redirects
- `status`: `new → processing → published | hidden | failed`
- text, two copies: `name_en/vi`, `description_en/vi`, `features_en/vi` (the
  "what you can see" list, one line each)
- tags, stored once as ids: `form` (clasp | strap | other) and `colors[]` + `motifs[]`
  — **one colour vocabulary**: the 9 colours of `content/customize.ts` (lilac, blush,
  rose, mint, forest, sky, pearl, clear, midnight) replace the 5 catalog tones
  everywhere (AI, filters, custom-request form). `other` exists on library items only.
- provenance per text/tag field: `ai` | `owner` (owner-edited fields are never
  overwritten by AI)
- `featured`, `sort_order`, `created_at`, `published_at`, `error`

`item_images` — one per photo:
- `item_id`, `position` (0 = main photo), `immich_asset_id` (unique; null for seed),
  `taken_at`, `source_checksum`
- media: original, cutout, derived web sizes, width/height, blur placeholder
- `alt_en/vi` (AI-written for new photos, owner-editable), optional `label_en/vi`
- per-image processing status / error (cutout can be re-run per photo)

`sync_state` — `last_checked_at`, `last_new_item_at`, last error.

**Localisation rule:** only free text is stored twice (EN + VI). AI writes both at
once. In admin, editing one language offers "Update the other language" (AI re-translates
that field and marks it AI-written).

## Pipeline (worker)

1. Every 15 min (configurable): list assets of Immich album `IMMICH_ALBUM` ("Charms").
   Images only. New asset ids → `items` with status `new`. Update `sync_state`.
2. Each new asset becomes a new item with one image. Download original. Cutout with BiRefNet-general (rembg) + background un-mixing (the
   current `scripts/cutout.py` logic): transparent PNG, full framing, long edge 1800px,
   plus web sizes and a blur placeholder.
3. AI naming with a **vision** model via llama-swap (`LLAMA_SWAP_VISION_MODEL`): JSON
   with `name_en/vi`, `description_en/vi`, `features_en/vi`, `alt_en/vi`, `form`,
   `colors`, `motifs`. Sanitize to known
   ids; describe only what is visible; no prices/availability/materials claims.
4. Publish: status `published`, then tell the client to refresh its cached library
   (internal revalidate call).
5. If AI is unavailable: publish anyway with a neutral placeholder name ("RyChi charm
   #12" / "Charm RyChi #12") and retry naming on later runs. If cutout fails: status
   `failed`, visible in admin, retried with backoff.
6. Asset removed from the Immich album → that image is hidden; an item with no visible
   images is `hidden` (nothing is deleted automatically).

**Links.** Public URLs are `/collections/<id>-<slug>` and resolve by the id. When the
name (and so the slug) changes, e.g. placeholder → AI name, the client redirects old
URLs to the current one, so links people emailed never break.

One job at a time; jobs survive restarts.

## Backend API (internal network)

- Public-read (used by client server-side): list published items (filters: form,
  colors, motifs), item by slug, media files.
- AI email helper: `POST /assist` (tailor email) with the existing prompt/fact checks
  and rate limit, ported from `client/lib/ai/assist.ts`.
- Admin (used by admin server-side only): list all items with status, edit fields/tags,
  hide/unhide/delete, re-run cutout / AI, "update other language", sync status, "check
  Immich now".
- OpenAPI is the contract; client and admin generate TypeScript types from it.

## Client changes

- Reads the library from the backend instead of `content/catalog.ts`; cached and
  refreshed on publish (Next 16 caching; no build needed for new charms).
- Copy reframed from products to an inspiration library; remove price/availability
  UI and "Ask for price". The per-charm message becomes "I'd like something like this"
  with the charm's link. Custom request flow, EN/VI, themes, a11y stay.
- Filters driven by item tags (form, colours, motifs).
- `/api/assist` and media are proxied to the backend so only the client is public.
- The 14 current charms (15 photos) and their hand-written EN/VI text — names,
  summaries, "what you can see" lists, alt text, image labels — are imported once as seed
  items with `owner` provenance, re-tagged to the 9-colour list. Detail crops are
  dropped (whole photos only). The smoky triple loop is imported with its still photo
  only (videos are out of scope).

## Admin

Next.js, same visual language, simple. Screens:
- **Library**: grid of all items with status chips, search/filter, featured toggle,
  sort order; hidden and failed items visible.
- **Merge**: select several items in the library → "Merge into one charm". The chosen
  main item keeps its text; the others' photos become its gallery (their text is
  dropped). **Split**: move a photo out of a charm into a new charm. Reorder photos and
  pick the main one.
- **Item**: per-photo cutout vs original preview, EN/VI fields side by side (name,
  description, features, alt text), tag pickers, buttons: hide/unhide, delete, re-run
  cutout (per photo), re-run AI, update other language.
- **Status** (header line): "Last new photo: … · Last checked Immich: … · Queue: n" with
  errors (Immich unreachable, llama-swap down).
- Access: the home server is on the tailnet, so `tailscale serve` on the host proxies
  admin and adds the Tailscale identity headers. `ADMIN_ALLOWED_LOGINS` lists who may
  use it (family devices on the tailnet for Immich are refused); the login is shown as
  "edited by". No public route.

## Docker

`docker-compose.yml` services: `postgres`, `backend-api`, `backend-worker`, `client`,
`admin`; optional `cloudflared` (token from env) if the owner wants it in compose.
Volumes: `pgdata`, `media`, `models` (BiRefNet ~1 GB downloaded on first run, kept).
One root `.env.example` documents: Immich URL/API key/album, llama-swap URL + text and
vision model names, contact email, Cloudflare token (optional), admin bind address.
Only `client` is exposed (to cloudflared); `admin` is published only on the host's
tailnet address / via `tailscale serve`.

## Calls made during review (check these)

- One colour vocabulary (the 9 customize colours) replaces the 5 tones; seed re-tagged
  by eye.
- Alt text and "what you can see" lists are kept, stored bilingually, AI-written for
  new photos.
- Detail crops and the seed video are dropped.
- URLs carry a permanent id; slug changes redirect.
- Admin access limited by `ADMIN_ALLOWED_LOGINS` on top of tailnet-only.

## Left to the builder

- Exact FastAPI layout, ORM/migrations, job-queue mechanism (Postgres-backed is fine).
- Image sizes/format for the web and the placeholder technique.
- How client caching/revalidation is wired in Next 16.
- How admin shares tokens/components with the client.
- Test strategy (keep the existing unit tests meaningful; add backend tests for
  sanitizing, provenance rules and the pipeline state machine).
