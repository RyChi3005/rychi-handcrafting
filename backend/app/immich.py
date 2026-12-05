from dataclasses import dataclass
from datetime import UTC, datetime

import httpx

_TIMEOUT = httpx.Timeout(30.0)
_DOWNLOAD_TIMEOUT = httpx.Timeout(30.0, read=300.0)
_PAGE_SIZE = 250
_MAX_PAGES = 200


class ImmichError(Exception):
    """A problem talking to Immich, worded for the owner."""


@dataclass(frozen=True)
class AssetRef:
    id: str
    checksum: str | None
    taken_at: datetime | None
    type: str


def normalize_base_url(url: str) -> str:
    base = url.strip().rstrip("/")
    if base.endswith("/api"):
        base = base[: -len("/api")]
    return base.rstrip("/")


def _parse_dt(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value)
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def _asset_ref(raw: dict) -> AssetRef:
    return AssetRef(
        id=raw["id"],
        checksum=raw.get("checksum"),
        taken_at=_parse_dt(raw.get("fileCreatedAt") or raw.get("localDateTime")),
        type=str(raw.get("type", "")).upper(),
    )


class Immich:
    def __init__(self, base_url: str, api_key: str):
        self.base_url = normalize_base_url(base_url)
        self.api_key = api_key

    def _request(self, method: str, path: str, *, timeout=_TIMEOUT, **kwargs) -> httpx.Response:
        try:
            resp = httpx.request(
                method,
                f"{self.base_url}/api{path}",
                headers={"x-api-key": self.api_key},
                timeout=timeout,
                **kwargs,
            )
            resp.raise_for_status()
        except httpx.HTTPStatusError as e:
            code = e.response.status_code
            hint = " — check IMMICH_API_KEY" if code in (401, 403) else ""
            raise ImmichError(
                f"Immich returned {code} {e.response.reason_phrase}{hint}"
            ) from e
        except httpx.HTTPError as e:
            raise ImmichError(f"Could not reach Immich at {self.base_url}: {e}") from e
        return resp

    def _json(self, resp: httpx.Response):
        try:
            return resp.json()
        except ValueError as e:
            raise ImmichError(
                f"Immich returned an unexpected response (not JSON) — check IMMICH_URL: {e}"
            ) from e

    def find_album(self, name: str) -> str | None:
        try:
            return self._find_album(name)
        except (KeyError, TypeError, AttributeError) as e:
            raise ImmichError(f"Immich returned an unexpected response: {e!r}") from e

    def _find_album(self, name: str) -> str | None:
        albums: list[dict] = []
        for params in (None, {"shared": "true"}):
            batch = self._json(self._request("GET", "/albums", params=params))
            albums.extend(batch)
            for a in batch:
                if a.get("albumName") == name:
                    return a["id"]
        lowered = name.casefold()
        for a in albums:
            if str(a.get("albumName", "")).casefold() == lowered:
                return a["id"]
        return None

    def album_image_assets(self, album_id: str) -> list[AssetRef]:
        """Every asset of type IMAGE in the album."""
        try:
            return self._album_image_assets(album_id)
        except (KeyError, TypeError, AttributeError) as e:
            raise ImmichError(f"Immich returned an unexpected response: {e!r}") from e

    def _album_image_assets(self, album_id: str) -> list[AssetRef]:
        album = self._json(self._request("GET", f"/albums/{album_id}"))
        assets = album.get("assets")
        if assets is not None and len(assets) == album.get("assetCount", len(assets)):
            raw_assets = assets
        else:
            raw_assets = self._search_album(album_id, album.get("assetCount"))
        return [a for a in map(_asset_ref, raw_assets) if a.type == "IMAGE"]

    def _search_album(self, album_id: str, asset_count: int | None = None) -> list[dict]:
        """Page through search/metadata filtered to the album. If Immich returns more assets
        than the album holds, it ignored the album filter: refuse rather than import the library."""
        out: list[dict] = []
        page: int | str | None = 1
        seen: set[str] = set()
        while page is not None:
            if str(page) in seen or len(seen) >= _MAX_PAGES:
                raise ImmichError("Immich search pagination did not terminate")
            seen.add(str(page))
            body = {"albumIds": [album_id], "page": int(page), "size": _PAGE_SIZE}
            data = self._json(self._request("POST", "/search/metadata", json=body))["assets"]
            out.extend(data.get("items", []))
            if isinstance(asset_count, int) and len({a["id"] for a in out}) > asset_count:
                raise ImmichError("album filter ignored by Immich; refusing to import")
            page = data.get("nextPage") or None
        return out

    def download_original(self, asset_id: str) -> bytes:
        return self._request(
            "GET", f"/assets/{asset_id}/original", timeout=_DOWNLOAD_TIMEOUT
        ).content
