# RyChi — handmade charms

RyChi's inspiration library: a public website of handmade charms, filled automatically from
photos taken on the owner's phone, plus a private admin to tidy names, tags and photos.

- **Public site** (`client/`, English `/en` and Vietnamese `/vi`): visitors browse charms, ask
  about one or request a custom charm. They copy a message or open an email draft to
  **rychi3005@gmail.com**. Nothing is sent automatically, and there is no cart, payment or account.
- **Admin** (`admin/`, private, only on your tailnet): library, merge/split, edit EN/VI text, tags,
  hide/delete, re-run cutout or AI, and a status line ("Last new photo · Last checked Immich · Queue").
- **Backend** (`backend/`, FastAPI + Postgres): reads the "Charms" album from Immich, cuts the
  background out of each photo (BiRefNet), asks your own AI (llama-swap) for a name, description
  and tags in both languages, and publishes the charm.

## How it fits together

```
Phone ──Tailscale──► Immich (TrueNAS)            album "Charms", read-only API key
                        ▲
                        │ LAN
 home server (docker compose) ───────────────────────────────────────────────────────
   backend-worker   polls the album every 15 min, cutout, AI naming ──► llama-swap
   backend-api      REST API + photos       (internal only, no port)
   postgres         database                (internal only, no port)
   client           public site  ◄── LAN / tailnet now; cloudflared (Cloudflare Tunnel) later
   admin            private admin ◄── 127.0.0.1:3001 ◄── tailscale serve :8443 ◄── your tailnet
```

A new photo goes: phone → Immich album → worker (cutout, web sizes, AI name) → published on the
site within one poll cycle. If the AI is down, the charm still appears, named
`RyChi charm #<id>`, and the worker asks the AI again every 30 minutes. Text you edit in the
admin is never overwritten by the AI. Removing a photo from the album hides it; adding it
back shows it again.

## Deploy on the home server

The examples use the owner's server: the Ubuntu VM **`ubuntu-hpe`** (8 vCPU, 16 GiB RAM, no GPU
in use, shared with Frigate, Open WebUI and a CI runner; LAN `192.168.27.79`, tailnet
`hpe-ubuntu.tail4ed3a9.ts.net`). Swap in your own names on another machine. You need Docker with
Compose, Tailscale, and your user in the `docker` group (no sudo needed).

### 1. Copy the code to the server

The code lives in the private GitHub repo `RyChi3005/rychi-handcrafting`. On `ubuntu-hpe` it is
cloned at `/home/terry/rychi` with a read-only deploy key (`~/.ssh/rychi_deploy`, registered on
the repo as `ubuntu-hpe-readonly`; the clone's `core.sshCommand` already uses it).

```bash
# first time (another machine: add its own read-only deploy key first)
git clone git@github.com:RyChi3005/rychi-handcrafting.git /home/terry/rychi
# to update
cd /home/terry/rychi && git pull && docker compose up -d --build
```

`.env` is git-ignored, so pulling never touches the server's settings.

### 2. Make the data folders

Data lives in ordinary folders that you choose in `.env`, not inside Docker. On `ubuntu-hpe`:

| Folder | `.env` name | Why there |
|---|---|---|
| `/home/terry/rychi-data/pgdata` | `PGDATA_DIR` | small, on the system disk, in the weekly Proxmox backup |
| `/home/terry/rychi-data/media` | `MEDIA_DIR_HOST` | photos: small, backed up |
| `/home/terry/rychi-data/backups` | (cron, below) | nightly database dumps, backed up |
| `/mnt/data/rychi/models` | `MODELS_DIR_HOST` | ~1 GB AI model, re-downloadable; `/mnt/data` is big but **not** backed up |

Create them **before the first start**, as your own user:

```bash
mkdir -p /home/terry/rychi-data/{pgdata,media,backups} /mnt/data/rychi/models
id -u; id -g      # put these in .env as RYCHI_UID / RYCHI_GID (usually 1000)
```

The containers run as that user, so every file stays yours and needs no sudo. Compose refuses
to start if a folder is missing (rather than creating it owned by root). If a folder ever ends
up owned by someone else, fix it through a container instead of sudo:
`docker run --rm -v /home/terry/rychi-data:/d alpine chown -R 1000:1000 /d`.
Leave the defaults empty on another machine and the folders go in `./data/docker/`
(create `./data/docker/{pgdata,media,models}`).

The system disk has only ~23 GiB free, and it also holds Docker's images (a few GB for RyChi).
`docker image prune` after updates gives space back.

### 3. Settings

`cd /home/terry/rychi && cp .env.example .env`, then fill it in. Each line is explained in the file. At least:

- `POSTGRES_PASSWORD`, `ADMIN_TOKEN`, `REVALIDATE_TOKEN`: make each one with `openssl rand -hex 32`.
- The data folders and `RYCHI_UID` / `RYCHI_GID` from step 2.
- Admin access: on `ubuntu-hpe` keep `ADMIN_TRUST_TAILNET=true` (as in `.env.example`). See
  [Who can open the admin](#who-can-open-the-admin) for why, and for the alternative.
- `IMMICH_URL` / `IMMICH_API_KEY` (see [Immich API key](#immich-read-only-api-key)). On `ubuntu-hpe`
  use the TrueNAS Immich app's LAN address, **`IMMICH_URL=http://192.168.27.199:30041`**: the
  containers reach the LAN directly (the tailnet address `100.112.40.1:30041` isn't needed).
  The key **can wait**. With it empty everything still runs, and the admin status line shows
  "Immich is not configured".
- **AI (llama-swap).** On `ubuntu-hpe` llama-swap runs on the same VM, port 11434, so `.env.example`
  already has `LLAMA_SWAP_URL=http://host.docker.internal:11434` and the model `gemma4-12b` for
  both text and photos (`qwen38-27b` also works; both can see images). Two settings matter:
  - `LLAMA_SWAP_TIMEOUT_MS=300000` (5 minutes). When llama-swap has to load a model first (a cold
    start), the first answer took about 2 min 20 s. The old 2-minute limit would give up on it.
    Once loaded, answers take seconds.
  - `LLAMA_SWAP_DISABLE_THINKING=true`. These are "thinking" models. Left alone, they can use their
    whole answer on hidden reasoning and reply with nothing. With this on, they answer directly.
  To run with the AI off, empty `LLAMA_SWAP_URL`: charms then get placeholder names
  (`RyChi charm #12`) and the admin shows "AI off".

Ports already in use on `ubuntu-hpe`: 5000, 8080, 8554, 8555, 8971, 11434, 18789. RyChi uses
3000 (site) and 3001 (admin), both free. Change `CLIENT_PORT` / `ADMIN_PORT` if that ever changes.

### 4. Start and seed

Seed the 14 original charms before the worker starts, so they come first and the first album
sync doesn't race the seed:

```bash
docker compose build
docker compose up -d --wait backend-api                # Postgres + API; the API runs the migrations
docker compose exec backend-api python -m app.seed     # once: the 14 original charms
docker compose up -d                                   # worker, site, admin, tunnel
docker compose ps        # every service should become "healthy"
```

The seed runs once: later runs do nothing once the seed photos are in. (Photos the worker has
already imported from the Immich album don't stop it, so a late seed still works.)

The compose project is called `rychi`, so it never mixes with Frigate's containers. The first
build takes a while.

### 5. Check

- **Look at the site** on the server: `curl -I http://127.0.0.1:3000/en`. To open it from your
  LAN or tailnet, see [Public site](#public-site-lan-tailnet-then-cloudflare-tunnel).
- **Open the admin** through Tailscale (next section) and **try one save** (edit a name and save).

The first photo cutout downloads the BiRefNet model (about 1 GB) into `MODELS_DIR_HOST`. It
is kept for later runs.

**Memory and CPU.** While BiRefNet cuts out a photo (up to about a minute each on CPU), the
worker uses about 2–4 GB of RAM. Decoding one large HEIC photo can briefly take about 600 MB more.
Photos are processed one at a time. The worker is capped at `WORKER_MEM_LIMIT=6g` and
`WORKER_CPUS=4` so Frigate and the other apps keep their share of the VM.

Everyday commands (from `/home/terry/rychi`):

| What | Command |
|---|---|
| See what's running | `docker compose ps` |
| Logs (e.g. the worker) | `docker compose logs -f backend-worker` |
| Update after copying new code | `docker compose up -d --build` |
| Stop everything | `docker compose down` (data stays in the folders) |

`docker compose stop` gives the worker up to 6 minutes to finish the photo it is on (a cutout plus
a cold AI call can take about 5 minutes) before stopping it.

**Networks.** Inside Docker the services are on separate networks, so what faces the internet
can't reach what has no login: the tunnel (`cloudflared`) and the public site share `edge`; the
site, API and worker share `app`; only the admin and the API share `admin`; the database is on an
internal `db` network with the backend only. So neither the tunnel nor the public site can reach
the admin, which has no login of its own in trust mode.

**cloudflared version.** The image is pinned to a release (`cloudflare/cloudflared:2026.12.0` in
`docker-compose.yml`). Bump the tag now and then (releases are listed on Docker Hub), then
`docker compose --profile tunnel up -d`.

### Admin via tailscale serve

The admin is published only on `127.0.0.1:3001` on the server. Tailscale makes it reachable,
from your devices only, over HTTPS. On `ubuntu-hpe`, **HTTPS port 443 is already used** by
another app served at `/`, and that must stay. So the admin gets its own HTTPS port, **8443**.
Run this once on the server (not in Docker):

```bash
tailscale serve --bg --https=8443 http://127.0.0.1:3001
tailscale serve status      # the existing :443 entry must still be listed
```

Then open **https://hpe-ubuntu.tail4ed3a9.ts.net:8443** on your phone or laptop.

> **On this host, never run `tailscale serve --https=443 …` and never run `tailscale serve reset`.**
> Either would replace or remove the other app's route on 443. To remove only the admin later:
> `tailscale serve --https=8443 off`.

The port is your choice: any HTTPS port not already used by `tailscale serve` works. If you
pick another one, also change `ADMIN_ALLOWED_ORIGINS` in `.env` (next paragraph). HTTPS needs
MagicDNS and HTTPS certificates turned on (Tailscale admin console → DNS).

**Saving forms behind tailscale serve.** Next.js refuses a form save when the browser's address
doesn't match the host it sees. `.env` therefore lists the admin address in
`ADMIN_ALLOWED_ORIGINS=hpe-ubuntu.tail4ed3a9.ts.net:8443` (host and port, no `https://`). It is
built into the admin image, so after changing it run
`docker compose build admin && docker compose up -d admin`. This couldn't be tested before
deploying. **Please try one save right after deploying.** If it fails with "Invalid Server
Actions request" or similar, check that the value matches the address bar exactly.

#### Who can open the admin

`tailscale serve` tells the admin who is visiting through a `Tailscale-User-Login` header, but
**only for devices owned by a user**. Tagged devices send no header. Every device on the
`ubuntu-hpe` tailnet is tagged, so the header never arrives there. Two modes:

- **Trust the tailnet (used on `ubuntu-hpe`):** `ADMIN_TRUST_TAILNET=true`. A visit without the
  header is let in, and edits are labelled "edited by" `ADMIN_TRUSTED_USER` (default `owner`).
  If a visit does carry the header, `ADMIN_ALLOWED_LOGINS` still applies to it.
- **User-owned devices:** `ADMIN_TRUST_TAILNET=false` and `ADMIN_ALLOWED_LOGINS=you@gmail.com`
  (comma-separate several). Only those logins get in. Leaving `ADMIN_ALLOWED_LOGINS` empty lets
  every tailnet login in, family phones included, so set it.

After changing either, run `docker compose up -d admin` (no rebuild needed).

> **Security, please read.** Trust mode is only safe because the admin listens on
> `127.0.0.1:3001` and is reachable **solely through `tailscale serve`**. In this mode anyone
> who can reach the port can edit, and in the other mode anyone who can reach it could fake the
> login header. So:
> - keep `ADMIN_BIND=127.0.0.1` (the default). Never set it to `0.0.0.0` or a LAN address, and
>   never forward port 3001 on your router;
> - use `tailscale serve`, **never `tailscale funnel`** (funnel puts the admin on the public internet);
> - never route the admin through the Cloudflare Tunnel;
> - in trust mode, **any process on the VM** that can reach `127.0.0.1:3001` can edit, including
>   CI runner jobs and containers using host networking. Keep that in mind for what runs on this VM;
> - the tailnet must stay yours alone. If other people's devices ever join it, turn
>   `ADMIN_TRUST_TAILNET` off, or limit who can reach this server's port 8443 with Tailscale ACLs.

The `ADMIN_ALLOWED_ORIGINS=hpe-ubuntu.tail4ed3a9.ts.net:8443` setting above is needed in both modes.

### Public site: LAN, tailnet, then Cloudflare Tunnel

By default the site is published only on the server itself (`CLIENT_BIND=127.0.0.1`).

- **On your LAN:** set `CLIENT_BIND=192.168.27.79` in `.env`, then `docker compose up -d client`.
  Open `http://192.168.27.79:3000`.
- **On your tailnet only:** set `CLIENT_BIND` to the server's Tailscale IP (`tailscale ip -4`).
  Open `http://<that ip>:3000`.
- **On both (what `ubuntu-hpe` does):** keep `CLIENT_BIND=192.168.27.79` for the LAN and add an HTTPS
  route on the tailnet: `tailscale serve --bg --https=8444 http://192.168.27.79:3000`, then open
  **https://hpe-ubuntu.tail4ed3a9.ts.net:8444**. Remove it with `tailscale serve --https=8444 off`.

**Going public, when you decide to:** Cloudflare Tunnel. Only the public site goes through the
tunnel; the admin, backend and database never do. `CLIENT_BIND` can stay as it is, because the
tunnel reaches the site inside Docker.

1. In Cloudflare: **Zero Trust → Networks → Tunnels → Create a tunnel** (type *Cloudflared*), and
   give it a name. Copy the token from the install command it shows (the long string after `--token`).
2. Put the token in `.env` as `TUNNEL_TOKEN=…`.
3. In the tunnel's **Public Hostname** tab, add your domain (e.g. `rychi.example.com`). Set
   service **HTTP** and URL **`client:3000`**.
4. Start it: `docker compose --profile tunnel up -d`.
5. Set the public address in `client/content/brand.ts` (`siteUrl`), so links in messages and
   share previews (Open Graph images, canonical links) point at the live site, copy the code again and run `docker compose up -d --build client`.

## The phone (Samsung) and Immich

The phone sends new charm photos to Immich. The site picks them up from the "Charms" album.

1. **Immich app:** sign in to your Immich server (over Tailscale). In *Backup*, select only the
   device album **Charms** and turn on background backup. Turn on **album sync** ("Sync albums"),
   so the photos land in an Immich album called **Charms**. That album is what the site reads
   (`IMMICH_ALBUM`).
2. **Tailscale app:** signed in to the same tailnet as the server, so Immich is reachable away from home.
3. **Optional: Tailscale only at night (MacroDroid).** To keep the VPN off during the day, create two
   macros that send a broadcast to the Tailscale app (package `com.tailscale.ipn`):
   - at **00:00**: action *Send Intent → Broadcast*, action `com.tailscale.ipn.CONNECT_VPN`;
   - at **06:00**: the same with `com.tailscale.ipn.DISCONNECT_VPN`.
   Photos then upload between midnight and 6 am and appear on the site soon after.
4. **Battery settings**, or Android will stop the uploads. For Immich, Tailscale and MacroDroid:
   *Settings → Apps → (app) → Battery → Unrestricted*. Also take them out of *Sleeping apps* and
   *Deep sleeping apps* (*Settings → Battery → Background usage limits*).

New photos show on the site within about 15 minutes of reaching Immich (`IMMICH_POLL_SECONDS`).
"Sync now" in the admin checks right away. Videos are ignored.

### Immich read-only API key

1. Open Immich on the web as the user who owns (or shares) the "Charms" album.
2. Profile picture → **Account Settings → API Keys → New API Key**. Name it `rychi`.
3. If Immich asks for permissions, tick only **`album.read`**, **`asset.read`** and
   **`asset.download`**. The site only ever reads.
4. Copy the key into `.env` as `IMMICH_API_KEY`, and set `IMMICH_URL` to the address the server
   uses to reach Immich (on `ubuntu-hpe`: `http://192.168.27.199:30041`). Then `docker compose up -d`.
   Works with Immich v3 (the TrueNAS app runs 3.3.3).

If something is wrong, the admin status line says so (for example "Immich returned 401 … check IMMICH_API_KEY").

## Backups

Two folders hold everything that matters:

- **`PGDATA_DIR`**: the database (names, descriptions, tags, edits);
- **`MEDIA_DIR_HOST`**: original photos, cutouts and web images.

`MODELS_DIR_HOST` holds only the downloadable AI model, so no backup is needed.

On `ubuntu-hpe` both live under `/home/terry/rychi-data/`, which the weekly Proxmox backup
covers. A database folder copied while Postgres runs may not restore cleanly, though, so also keep a
**nightly dump** in the same backed-up place. Add it with `crontab -e`:

```cron
# 02:30 every night: dump to a temp file, keep it only if the dump succeeded, keep 14 days
30 2 * * * cd /home/terry/rychi && B=/home/terry/rychi-data/backups && docker compose exec -T postgres pg_dump -U rychi -Fc rychi > $B/.partial.dump && mv $B/.partial.dump $B/rychi-$(date +\%F).dump && find $B -name 'rychi-*.dump' -mtime +14 -delete
```

(In crontab, `%` must be written `\%`.) A failed dump stays as `.partial.dump` and never replaces
a good backup; old dumps are only removed after a successful one. Check it the next morning with
`ls -l /home/terry/rychi-data/backups`. Copying the backups off the VM as well (to the TrueNAS,
for example) protects against losing the whole VM.

To restore a dump onto a fresh install (empty `PGDATA_DIR`, same `MEDIA_DIR_HOST` or a copy of it):

```bash
docker compose up -d postgres
docker compose exec -T postgres pg_restore -U rychi -d rychi --clean --if-exists < /home/terry/rychi-data/backups/rychi-YYYY-MM-DD.dump
docker compose up -d
```

## Local development

Requirements: Node 24, Python 3.13, Docker (for Postgres only).

```bash
npm install                                          # client + admin (npm workspaces)
docker compose -f docker-compose.dev.yml up -d postgres   # Postgres on 127.0.0.1:55432
```

**Backend** (`backend/`, details in `backend/README.md`):

```bash
cd backend
python3.13 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cat > .env <<'EOF'
MEDIA_DIR=../data/media
MODELS_DIR=../data/models
ADMIN_TOKEN=dev-admin-token
REVALIDATE_TOKEN=dev-revalidate-token
CLIENT_REVALIDATE_URL=http://127.0.0.1:3000/api/revalidate
# IMMICH_URL=…  IMMICH_API_KEY=…  LLAMA_SWAP_URL=…  LLAMA_SWAP_VISION_MODEL=…
EOF
alembic upgrade head
python -m app.seed                       # the 14 original charms (before the worker's first sync)
uvicorn app.api.main:app --reload        # API on :8000
python -m app.worker                     # in another terminal: Immich sync, cutouts, AI
```

**Public site** (`client/`): `cp client/.env.example client/.env.local` (set `REVALIDATE_TOKEN`
to the backend's), then `npm run dev -w client`. It runs at http://localhost:3000.

**Admin** (`admin/`): `cp admin/.env.example admin/.env.local` (set `ADMIN_TOKEN` to the
backend's), then `npm run dev -w admin`. It runs at http://localhost:3001. Locally there is no
Tailscale header, so `ADMIN_DEV_USER` stands in for it. That works **in development only**: it
is ignored when `NODE_ENV=production`.

**Tests and checks:**

```bash
cd backend && pytest -v                                   # backend (needs the rychi_test database, see backend/README.md)
npm test && npm run typecheck && npm run lint             # client + admin, from the repo root
```

End-to-end without Immich or llama-swap: `backend/tests/e2e/fake_immich.py` and `fake_llama.py`
(see `backend/README.md`).

### Environment variables

| Variable | Used by | What |
|---|---|---|
| `DATABASE_URL` | backend | Postgres URL (Docker builds it from `POSTGRES_PASSWORD`) |
| `MEDIA_DIR`, `MODELS_DIR` | backend | photo files and the BiRefNet model (Docker: `/data/media`, `/data/models`) |
| `IMMICH_URL`, `IMMICH_API_KEY`, `IMMICH_ALBUM`, `IMMICH_POLL_SECONDS` | worker | the album to mirror |
| `LLAMA_SWAP_URL`, `LLAMA_SWAP_MODEL`, `LLAMA_SWAP_VISION_MODEL`, `LLAMA_SWAP_API_KEY`, `LLAMA_SWAP_TIMEOUT_MS`, `LLAMA_SWAP_DISABLE_THINKING` | backend | AI naming, translations, email helper |
| `ADMIN_TOKEN` | backend, admin | shared secret between admin and backend |
| `REVALIDATE_TOKEN` | backend, client | shared secret for "refresh the site now" |
| `CLIENT_REVALIDATE_URL` | backend | the site's refresh endpoint (Docker: `http://client:3000/api/revalidate`) |
| `BACKEND_URL` | client, admin | the backend API (Docker: `http://backend-api:8000`) |
| `ADMIN_TRUST_TAILNET`, `ADMIN_TRUSTED_USER` | admin | let header-less (tagged-device) visits in under one editor name; only behind `tailscale serve` on 127.0.0.1 |
| `ADMIN_ALLOWED_LOGINS` | admin | Tailscale logins allowed in (user-owned devices; set it when trust mode is off) |
| `ADMIN_TIME_ZONE` | admin | dates in the admin (default `Asia/Ho_Chi_Minh`) |
| `ADMIN_ALLOWED_ORIGINS` | admin (build time) | the admin's address (`host:port`) allowed to save forms behind tailscale serve |
| `ADMIN_DEV_USER` | admin (dev only) | stands in for the Tailscale header outside production |
| `ADMIN_BIND`, `ADMIN_PORT`, `CLIENT_BIND`, `CLIENT_PORT` | docker compose | where the admin and site are published |
| `PGDATA_DIR`, `MEDIA_DIR_HOST`, `MODELS_DIR_HOST`, `RYCHI_UID`, `RYCHI_GID` | docker compose | data folders on the host and the user that owns them |
| `WORKER_MEM_LIMIT`, `WORKER_CPUS`, `TUNNEL_TOKEN`, `POSTGRES_PASSWORD` | docker compose | worker caps, tunnel, database password |

## Where to change things

| What | Where |
|---|---|
| Charm names, descriptions, tags, photos, featured, order | the admin |
| Contact channels (currently email `rychi3005@gmail.com`) and shop policies | `client/content/contact.ts` |
| Brand name, public site URL, currency per language | `client/content/brand.ts` |
| Custom-request choices (types, colours, shapes) | `client/content/customize.ts` |
| Interface copy (EN / VI) | `client/i18n/dictionaries/en.ts`, `vi.ts` |
| Theme colours and fonts | `client/app/[lang]/globals.css`, `client/app/[lang]/layout.tsx` |
| The 14 original charms (seed data) | `backend/seed/charms.json`, `backend/seed/images/` |

Honesty rules the site keeps: it never shows prices, availability, stock, materials or promises
that aren't confirmed. The AI is told the same. Messages are copied or opened as drafts, never
"sent" by the site.

## Still needed from RyChi

- Prices (USD and VND), availability, and any confirmed options.
- Shop policies, if any (shipping, timing, care).
- The public domain (`siteUrl` in `client/content/brand.ts`).
- A native-speaker review of the Vietnamese copy.
