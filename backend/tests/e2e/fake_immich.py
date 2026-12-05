"""A tiny stand-in for Immich, for the end-to-end smoke test (not collected by pytest).

Serves one album ("Charms" unless FAKE_IMMICH_ALBUM says otherwise) holding photos from
backend/seed/images: 2 at start, one more for each POST /_control/add (up to 3).

    python tests/e2e/fake_immich.py [--port 2283] [--key smoke-key]

Then point the backend at it: IMMICH_URL=http://127.0.0.1:2283 IMMICH_API_KEY=smoke-key.
Only what app/immich.py calls is implemented, shaped like Immich v3 (GET /albums/{id} carries
no `assets`, so the backend lists the album through POST /search/metadata):
    GET /api/albums[?shared=true]   GET /api/albums/{id}   POST /api/search/metadata
    GET /api/assets/{id}/original
"""

import argparse
import hashlib
import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

SEED_IMAGES = Path(__file__).resolve().parents[2] / "seed" / "images"
PHOTOS = (
    "IMG_20261022_214720_092.webp",
    "IMG_20261115_013953_643.webp",
    "IMG_20261115_014056_126.webp",
)
ALBUM_ID = "00000000-0000-4000-8000-00000000a1b0"
ALBUM_NAME = os.environ.get("FAKE_IMMICH_ALBUM", "Charms")

_lock = threading.Lock()
_visible = 2


def _asset_id(n: int) -> str:
    return f"00000000-0000-4000-8000-{n:012d}"


def _assets() -> list[dict]:
    with _lock:
        count = _visible
    out = []
    for n, name in enumerate(PHOTOS[:count], start=1):
        data = (SEED_IMAGES / name).read_bytes()
        out.append(
            {
                "id": _asset_id(n),
                "type": "IMAGE",
                "checksum": hashlib.sha1(data).hexdigest(),
                "fileCreatedAt": f"2026-12-0{n}T10:00:00.000Z",
                "originalFileName": name,
            }
        )
    return out


class Handler(BaseHTTPRequestHandler):
    api_key: str | None = None

    def _send(self, status: int, body: bytes, content_type: str = "application/json") -> None:
        self.send_response(status)
        self.send_header("content-type", content_type)
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, value: object) -> None:
        self._send(status, json.dumps(value).encode())

    def _authorized(self) -> bool:
        if self.api_key and self.headers.get("x-api-key") != self.api_key:
            self._json(401, {"message": "Invalid API key"})
            return False
        return True

    def do_GET(self) -> None:  # noqa: N802 (http.server API)
        if not self._authorized():
            return
        path = urlparse(self.path).path
        if path == "/api/albums":
            assets = _assets()
            self._json(200, [{"id": ALBUM_ID, "albumName": ALBUM_NAME, "assetCount": len(assets)}])
        elif path == f"/api/albums/{ALBUM_ID}":
            assets = _assets()
            self._json(200, {"id": ALBUM_ID, "albumName": ALBUM_NAME, "assetCount": len(assets)})
        elif path.startswith("/api/assets/") and path.endswith("/original"):
            asset_id = path.split("/")[3]
            for n, name in enumerate(PHOTOS, start=1):
                if _asset_id(n) == asset_id:
                    self._send(200, (SEED_IMAGES / name).read_bytes(), "image/webp")
                    return
            self._json(404, {"message": "Asset not found"})
        else:
            self._json(404, {"message": "Not found"})

    def do_POST(self) -> None:  # noqa: N802
        global _visible
        path = urlparse(self.path).path
        if path == "/api/search/metadata":
            if not self._authorized():
                return
            body = json.loads(self.rfile.read(int(self.headers.get("content-length") or 0)) or b"{}")
            items = _assets() if ALBUM_ID in (body.get("albumIds") or []) else []
            # One page holds everything here; nextPage null ends the listing.
            self._json(200, {"assets": {"items": items, "total": len(items), "count": len(items), "nextPage": None}})
        elif path == "/_control/add":
            with _lock:
                _visible = min(_visible + 1, len(PHOTOS))
                count = _visible
            self._json(200, {"assets": count})
        else:
            self._json(404, {"message": "Not found"})

    def log_message(self, fmt: str, *args) -> None:
        print(f"[fake-immich] {self.command} {self.path} -> {args[1] if len(args) > 1 else ''}", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=2283)
    parser.add_argument("--key", default=os.environ.get("FAKE_IMMICH_KEY", "smoke-key"))
    args = parser.parse_args()
    Handler.api_key = args.key or None
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"[fake-immich] album {ALBUM_NAME!r} on http://{args.host}:{args.port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
