import io
import json
import logging
from datetime import UTC, datetime, timedelta

import httpx
import pytest
import respx
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import select

from app import worker
from app.ai.describe import Description
from app.api.main import app
from app.config import get_settings
from app.db import get_session
from app.images import storage
from app.images.cutout import Cutter
from app.immich import Immich
from app.models import (
    DeletedAsset,
    ImageStatus,
    Item,
    ItemImage,
    ItemStatus,
    Job,
    JobKind,
    JobStatus,
    SyncState,
)
from app.pipeline import process
from app.pipeline.sync import sync_once

TOKEN = "admin-secret"
HEADERS = {"x-admin-token": TOKEN, "x-admin-user": "rychi"}
IMMICH = "http://immich.test"
LLAMA = "http://llama.test/v1"
REVALIDATE_URL = "http://client.test/api/revalidate"


@pytest.fixture(autouse=True)
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("MEDIA_DIR", str(tmp_path))
    monkeypatch.setenv("ADMIN_TOKEN", TOKEN)
    for name in ("CLIENT_REVALIDATE_URL", "REVALIDATE_TOKEN", "LLAMA_SWAP_URL", "LLAMA_SWAP_MODEL",
                 "LLAMA_SWAP_VISION_MODEL"):
        monkeypatch.delenv(name, raising=False)
    get_settings.cache_clear()
    yield tmp_path
    get_settings.cache_clear()


@pytest.fixture
def client(session):
    app.dependency_overrides[get_session] = lambda: session
    yield TestClient(app, headers=HEADERS)
    app.dependency_overrides.clear()


@pytest.fixture
def ai_env(monkeypatch):
    from app.ai import llama_swap

    monkeypatch.setenv("LLAMA_SWAP_URL", "http://llama.test")
    monkeypatch.setenv("LLAMA_SWAP_MODEL", "test-model")
    get_settings.cache_clear()
    monkeypatch.setattr(llama_swap, "_cached_model", None)


@pytest.fixture
def revalidate_env(monkeypatch):
    monkeypatch.setenv("CLIENT_REVALIDATE_URL", REVALIDATE_URL)
    monkeypatch.setenv("REVALIDATE_TOKEN", "tok")
    get_settings.cache_clear()


def make(session, name="x", status=ItemStatus.published, n_images=1, img_status=ImageStatus.ready, **kw):
    item = Item(slug=name, status=status, name_en=name, name_vi=name, **kw)
    session.add(item)
    session.flush()
    for pos in range(n_images):
        session.add(ItemImage(item_id=item.id, position=pos, status=img_status))
    session.flush()
    session.refresh(item)
    return item


def png_bytes():
    buf = io.BytesIO()
    Image.new("RGBA", (300, 200), (10, 20, 30, 255)).save(buf, "PNG")
    return buf.getvalue()


def mock_album(router, asset_ids):
    router.get(f"{IMMICH}/api/albums").mock(
        return_value=httpx.Response(200, json=[{"id": "alb1", "albumName": "Charms"}])
    )
    assets = [
        {"id": a, "checksum": f"sum-{a}", "type": "IMAGE", "fileCreatedAt": "2026-10-22T14:24:25.000Z"}
        for a in asset_ids
    ]
    router.get(f"{IMMICH}/api/albums/alb1").mock(
        return_value=httpx.Response(200, json={"id": "alb1", "assetCount": len(assets), "assets": assets})
    )


def llama_reply(content):
    return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})


# --- auth ---------------------------------------------------------------------


def test_admin_requires_token(session, client):
    bare = TestClient(app)
    assert bare.get("/admin/items").status_code == 401
    assert bare.get("/admin/items", headers={"x-admin-token": "wrong", "x-admin-user": "u"}).status_code == 401
    assert bare.get("/admin/items", headers={"x-admin-token": TOKEN}).status_code == 401  # no user
    assert bare.post("/admin/sync-now").status_code == 401
    assert bare.get("/admin/items", headers=HEADERS).status_code == 200


def test_admin_closed_when_token_unset(session, client, monkeypatch):
    monkeypatch.delenv("ADMIN_TOKEN")
    get_settings.cache_clear()
    res = client.get("/admin/items")
    assert res.status_code == 503
    assert res.json()["detail"] == "Admin is not configured"


# --- read -----------------------------------------------------------------------


def test_list_items_all_statuses_newest_first_with_all_images(session, client):
    pub = make(session, "Mint bow", n_images=2)
    pub.images[1].hidden = True
    failed = make(session, "Broken", status=ItemStatus.failed, img_status=ImageStatus.failed)
    failed.images[0].error = "model exploded"
    new = make(session, "Fresh", status=ItemStatus.new, n_images=0)
    session.flush()

    body = client.get("/admin/items").json()
    assert [i["id"] for i in body] == [new.id, failed.id, pub.id]
    by_id = {i["id"]: i for i in body}
    assert len(by_id[pub.id]["images"]) == 2  # hidden image included
    assert by_id[pub.id]["images"][1]["hidden"] is True
    assert by_id[failed.id]["images"][0]["error"] == "model exploded"
    assert by_id[failed.id]["status"] == "failed"

    assert [i["id"] for i in client.get("/admin/items?status=failed").json()] == [failed.id]
    assert [i["id"] for i in client.get("/admin/items?q=mint").json()] == [pub.id]
    assert [i["id"] for i in client.get(f"/admin/items?q={new.id}").json()] == [new.id]


def test_get_item_and_404(session, client):
    item = make(session, "One")
    res = client.get(f"/admin/items/{item.id}")
    assert res.status_code == 200 and res.json()["name"]["en"] == "One"
    assert client.get("/admin/items/999999").status_code == 404


# --- edit -----------------------------------------------------------------------


def test_patch_marks_owner(session, client, caplog):
    item = make(session, "Old")
    caplog.set_level(logging.INFO, logger="app.api.admin")
    res = client.patch(
        f"/admin/items/{item.id}",
        json={"name_en": "Pearl heart", "colors": ["pearl"], "featured": True, "sort_order": 3},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["name"]["en"] == "Pearl heart" and body["slug"] == "pearl-heart"
    assert body["provenance"]["name_en"] == "owner" and body["provenance"]["colors"] == "owner"
    assert body["featured"] is True and body["sort_order"] == 3
    session.refresh(item)
    assert item.provenance["name_en"] == "owner"
    assert f"admin rychi edit item {item.id}" in caplog.text


def test_patch_rejects_bad_values(session, client):
    item = make(session, "Old")
    res = client.patch(f"/admin/items/{item.id}", json={"colors": ["neon"]})
    assert res.status_code == 422 and "neon" in res.json()["detail"]
    assert client.patch(f"/admin/items/{item.id}", json={"slug": "x"}).status_code == 422
    assert client.patch("/admin/items/999999", json={"name_en": "x"}).status_code == 404


@respx.mock
def test_mutation_revalidates_client(session, client, revalidate_env):
    route = respx.post(REVALIDATE_URL).mock(return_value=httpx.Response(200))
    item = make(session, "Old")
    client.patch(f"/admin/items/{item.id}", json={"name_vi": "Mới"})
    assert route.call_count == 1
    assert json.loads(route.calls[0].request.content) == {"item_id": item.id}


# --- hide / unhide ----------------------------------------------------------------


def test_hide_and_unhide(session, client):
    item = make(session, "Shown")
    res = client.post(f"/admin/items/{item.id}/hide")
    assert res.status_code == 200 and res.json()["status"] == "hidden"
    session.refresh(item)
    assert item.provenance["hidden"] == "owner"
    res = client.post(f"/admin/items/{item.id}/unhide")
    assert res.status_code == 200 and res.json()["status"] == "published"
    session.refresh(item)
    assert "hidden" not in item.provenance


def test_unhide_without_ready_image_is_409(session, client):
    item = make(session, "Pending", img_status=ImageStatus.processing)
    client.post(f"/admin/items/{item.id}/hide")
    res = client.post(f"/admin/items/{item.id}/unhide")
    assert res.status_code == 409
    assert "ready" in res.json()["detail"]
    session.refresh(item)
    assert item.status == ItemStatus.hidden


# --- delete -----------------------------------------------------------------------


def test_delete_prevents_reimport(session, client, env):
    with respx.mock:
        mock_album(respx, ["a1"])
        assert sync_once(session, Immich(IMMICH, "key")).new == 1
    image = session.scalars(select(ItemImage).where(ItemImage.immich_asset_id == "a1")).one()
    item_id, image_id = image.item_id, image.id
    storage.save_bytes(image_id, "cutout.png", png_bytes())
    session.add(Job(kind=JobKind.describe_item, target_id=item_id))
    session.flush()

    assert client.delete(f"/admin/items/{item_id}").status_code == 204
    session.expire_all()
    assert session.get(Item, item_id) is None
    assert session.get(DeletedAsset, "a1") is not None
    assert not (env / str(image_id)).exists()
    assert session.scalars(
        select(Job).where(Job.status == JobStatus.queued, Job.target_id.in_([item_id, image_id]))
    ).all() == []

    with respx.mock:
        mock_album(respx, ["a1"])
        assert sync_once(session, Immich(IMMICH, "key")).new == 0
    assert session.scalars(select(ItemImage).where(ItemImage.immich_asset_id == "a1")).all() == []
    assert client.delete(f"/admin/items/{item_id}").status_code == 404


# --- merge / split / order ----------------------------------------------------------


def test_merge_endpoint(session, client):
    main = make(session, "Main")
    other = make(session, "Other", n_images=2)
    other_id = other.id
    res = client.post("/admin/items/merge", json={"main_id": main.id, "other_ids": [other_id]})
    assert res.status_code == 200
    body = res.json()
    assert body["id"] == main.id and len(body["images"]) == 3
    assert [i["position"] for i in body["images"]] == [0, 1, 2]
    session.expire_all()
    assert session.get(Item, other_id) is None
    assert client.post("/admin/items/merge", json={"main_id": main.id, "other_ids": [999999]}).status_code == 404
    assert client.post("/admin/items/merge", json={"main_id": main.id, "other_ids": [main.id]}).status_code == 400


def test_split_endpoint(session, client):
    item = make(session, "Two", n_images=2)
    moved = item.images[1]
    res = client.post(f"/admin/images/{moved.id}/split")
    assert res.status_code == 200
    body = res.json()
    assert body["id"] != item.id and [i["id"] for i in body["images"]] == [moved.id]
    assert body["status"] == "published"  # ready image: visible right away
    assert client.post(f"/admin/images/{item.images[0].id}/split").status_code == 400  # last image
    assert client.post("/admin/images/999999/split").status_code == 404


def test_order_endpoint(session, client):
    item = make(session, "Three", n_images=3)
    a, b, c = (i.id for i in item.images)
    res = client.put(f"/admin/items/{item.id}/order", json={"image_ids": [c, a, b]})
    assert res.status_code == 200
    assert [i["id"] for i in res.json()["images"]] == [c, a, b]
    assert client.put(f"/admin/items/{item.id}/order", json={"image_ids": [a, b]}).status_code == 400


# --- images -----------------------------------------------------------------------


def test_patch_image_text_and_hidden(session, client):
    item = make(session, "Pics", n_images=2)
    img = item.images[1]
    res = client.patch(f"/admin/images/{img.id}", json={"alt_en": "Owner alt", "hidden": True})
    assert res.status_code == 200
    out = {i["id"]: i for i in res.json()["images"]}[img.id]
    assert out["alt"]["en"] == "Owner alt" and out["hidden"] is True
    session.refresh(img)
    assert img.provenance == {"alt_en": "owner", "hidden": "owner"}
    client.patch(f"/admin/images/{img.id}", json={"hidden": False})
    session.refresh(img)
    assert img.hidden is False and "hidden" not in img.provenance
    assert client.patch(f"/admin/images/{img.id}", json={"width": 3}).status_code == 422
    assert client.patch("/admin/images/999999", json={"alt_en": "x"}).status_code == 404


def test_rerun_cutout(session, client):
    item = make(session, "Cut")
    img = item.images[0]
    res = client.post(f"/admin/images/{img.id}/rerun-cutout")
    assert res.status_code == 409
    storage.save_bytes(img.id, "original.jpg", b"jpeg")
    res = client.post(f"/admin/images/{img.id}/rerun-cutout")
    assert res.status_code == 202
    job = session.get(Job, res.json()["job_id"])
    assert (job.kind, job.target_id, job.status) == (JobKind.cutout_image, img.id, JobStatus.queued)


def test_rerun_cutout_without_original_redownloads_from_immich(session, client):
    # A permanently failed download leaves no original.jpg: re-run must queue the download again.
    item = make(session, "Lost", status=ItemStatus.failed, img_status=ImageStatus.failed)
    img = item.images[0]
    img.immich_asset_id = "asset-lost"
    session.add(Job(kind=JobKind.process_image, target_id=img.id, status=JobStatus.failed, attempts=5,
                    last_error="download failed"))
    session.flush()
    res = client.post(f"/admin/images/{img.id}/rerun-cutout")
    assert res.status_code == 202
    job = session.get(Job, res.json()["job_id"])
    assert (job.kind, job.target_id, job.status) == (JobKind.process_image, img.id, JobStatus.queued)


def test_rerun_ai_redescribes_named_item_keeping_owner_fields(session, client, monkeypatch):
    item = make(session, "Old AI name", provenance={"name_en": "ai", "name_vi": "owner"})
    img = item.images[0]
    storage.save_bytes(img.id, "cutout.png", png_bytes())
    # A describe retry parked for later must run now when the owner asks.
    parked = Job(kind=JobKind.describe_item, target_id=item.id,
                 run_after=datetime.now(UTC) + timedelta(minutes=30))
    session.add(parked)
    session.flush()

    res = client.post(f"/admin/items/{item.id}/rerun-ai")
    assert res.status_code == 202
    assert res.json()["job_id"] == parked.id
    session.refresh(parked)
    assert parked.run_after <= datetime.now(UTC)

    async def fake(png):
        return Description(
            name_en="Lilac bow", name_vi="Nơ tím", description_en="A bow.", description_vi="Một cái nơ.",
            features_en=["soft"], features_vi=["mềm"], alt_en="alt", alt_vi="alt vi",
            form="clasp", colors=["lilac"], motifs=["bow"],
        )

    monkeypatch.setattr(process, "describe_image", fake)
    worker.run_one(session, None, Cutter(mask_fn=lambda img: None))
    session.refresh(item)
    assert item.name_en == "Lilac bow"  # named by AI before: re-described
    assert item.name_vi == "Old AI name"  # owner field untouched
    assert client.post("/admin/items/999999/rerun-ai").status_code == 404


# --- translate --------------------------------------------------------------------


def test_translate_503_without_ai(session, client):
    item = make(session, "Mint bow")
    res = client.post(f"/admin/items/{item.id}/translate", json={"field": "name", "from": "en"})
    assert res.status_code == 503


@respx.mock
def test_translate_writes_other_language_as_ai(session, client, ai_env):
    item = make(session, "Mint bow", provenance={"name_vi": "owner"})
    route = respx.post(f"{LLAMA}/chat/completions").mock(return_value=llama_reply("Nơ bạc hà"))
    res = client.post(f"/admin/items/{item.id}/translate", json={"field": "name", "from": "en"})
    assert res.status_code == 200
    assert res.json()["name"]["vi"] == "Nơ bạc hà"
    assert res.json()["provenance"]["name_vi"] == "ai"
    sent = json.loads(route.calls[0].request.content)["messages"]
    assert "Mint bow" in sent[-1]["content"]


@respx.mock
def test_translate_features_keeps_line_count(session, client, ai_env):
    item = make(session, "Bow", features_vi=["mềm", "nhẹ"])
    respx.post(f"{LLAMA}/chat/completions").mock(
        side_effect=[llama_reply('{"lines": ["soft", "light"]}'), llama_reply('{"lines": ["only one"]}')]
    )
    res = client.post(f"/admin/items/{item.id}/translate", json={"field": "features", "from": "vi"})
    assert res.status_code == 200 and res.json()["features"]["en"] == ["soft", "light"]
    res = client.post(f"/admin/items/{item.id}/translate", json={"field": "features", "from": "vi"})
    assert res.status_code == 502


@respx.mock
def test_translate_errors(session, client, ai_env):
    item = make(session, "Bow")
    assert client.post(f"/admin/items/{item.id}/translate", json={"field": "form", "from": "en"}).status_code == 400
    assert client.post(f"/admin/items/{item.id}/translate", json={"field": "name", "from": "fr"}).status_code == 400
    respx.post(f"{LLAMA}/chat/completions").mock(side_effect=httpx.ConnectError("down"))
    assert client.post(f"/admin/items/{item.id}/translate", json={"field": "name", "from": "en"}).status_code == 502


def _with_alt(session, alt_en="Mint bow charm", alt_vi="", provenance=None):
    item = make(session, "Mint bow")
    image = item.images[0]
    image.alt_en, image.alt_vi, image.provenance = alt_en, alt_vi, provenance or {}
    session.flush()
    return item, image


@respx.mock
def test_translate_image_alt_writes_other_language_as_ai(session, client, ai_env):
    item, image = _with_alt(session, provenance={"alt_en": "owner", "alt_vi": "owner"}, alt_vi="cũ")
    route = respx.post(f"{LLAMA}/chat/completions").mock(return_value=llama_reply("Charm nơ bạc hà"))
    res = client.post(f"/admin/images/{image.id}/translate", json={"field": "alt", "from": "en"})
    assert res.status_code == 200
    out = next(i for i in res.json()["images"] if i["id"] == image.id)
    assert out["alt"] == {"en": "Mint bow charm", "vi": "Charm nơ bạc hà"}
    assert out["provenance"]["alt_vi"] == "ai"  # the owner asked: the target becomes AI-written
    assert out["provenance"]["alt_en"] == "owner"  # the source is left alone
    sent = json.loads(route.calls[0].request.content)["messages"]
    assert "Mint bow charm" in sent[-1]["content"]


def test_translate_image_alt_503_without_ai(session, client):
    _, image = _with_alt(session)
    res = client.post(f"/admin/images/{image.id}/translate", json={"field": "alt", "from": "en"})
    assert res.status_code == 503


@respx.mock
def test_translate_image_alt_errors(session, client, ai_env):
    _, image = _with_alt(session)
    url = f"/admin/images/{image.id}/translate"
    assert client.post(url, json={"field": "label", "from": "en"}).status_code == 400
    assert client.post(url, json={"field": "alt", "from": "fr"}).status_code == 400
    assert client.post(url, json={"field": "alt", "from": "vi"}).status_code == 400  # empty source
    assert client.post("/admin/images/999999/translate", json={"field": "alt", "from": "en"}).status_code == 404
    respx.post(f"{LLAMA}/chat/completions").mock(side_effect=httpx.ConnectError("down"))
    assert client.post(url, json={"field": "alt", "from": "en"}).status_code == 502


# --- status / sync ------------------------------------------------------------------


def test_status_shape(session, client):
    session.add(SyncState(id=1, last_error="Immich is not configured"))
    session.add(Job(kind=JobKind.process_image, target_id=1))
    broken = make(session, "Broken", status=ItemStatus.failed, img_status=ImageStatus.failed, error="bad photo")
    image_id = broken.images[0].id
    session.add(Job(kind=JobKind.cutout_image, target_id=image_id, status=JobStatus.failed, attempts=5,
                    last_error="model exploded"))
    session.flush()
    body = client.get("/admin/status").json()
    assert set(body) >= {"last_checked_at", "last_new_item_at", "last_error", "queue", "ai_enabled",
                         "vision_enabled", "recent_errors"}
    assert body["last_error"] == "Immich is not configured"
    assert body["queue"] == {"queued": 1, "running": 0, "failed": 1}
    assert body["ai_enabled"] is False and body["vision_enabled"] is False
    errors = body["recent_errors"]
    assert {"source": "job", "kind": "cutout_image", "target_id": image_id, "error": "model exploded",
            "attempts": 5} in [{k: e[k] for k in ("source", "kind", "target_id", "error", "attempts")}
                               for e in errors]
    assert any(e["source"] == "item" and e["error"] == "bad photo" for e in errors)


def test_status_shows_postponed_jobs_retrying(session, client):
    # AI down: describe jobs are pushed back and stay queued with last_error set.
    session.add(Job(kind=JobKind.describe_item, target_id=7, attempts=2,
                    last_error="llama-swap unreachable"))
    session.add(Job(kind=JobKind.process_image, target_id=8))  # queued, no error: not listed
    session.flush()
    errors = client.get("/admin/status").json()["recent_errors"]
    retrying = [e for e in errors if e["source"] == "job" and e["kind"] == "describe_item"]
    assert retrying == [{"source": "job", "kind": "describe_item", "target_id": 7, "item_id": None,
                         "error": "Retrying: llama-swap unreachable", "attempts": 2}]
    assert not any(e["target_id"] == 8 for e in errors)


def test_status_hides_failed_jobs_that_no_longer_matter(session, client):
    item = make(session, "Fixed", n_images=1)
    img = item.images[0]
    gone_item, gone_image = 999_001, 999_002
    session.add_all([
        # a later run of the same job succeeded: no longer a problem
        Job(kind=JobKind.cutout_image, target_id=img.id, status=JobStatus.failed, attempts=5,
            last_error="old failure"),
        # the target was merged away / deleted
        Job(kind=JobKind.process_image, target_id=gone_image, status=JobStatus.failed, attempts=5,
            last_error="gone image"),
        Job(kind=JobKind.describe_item, target_id=gone_item, status=JobStatus.failed, attempts=5,
            last_error="gone item"),
    ])
    session.flush()
    session.add(Job(kind=JobKind.cutout_image, target_id=img.id, status=JobStatus.done))
    # still a real problem: failed, target exists, nothing done since
    session.add(Job(kind=JobKind.describe_item, target_id=item.id, status=JobStatus.failed, attempts=5,
                    last_error="still broken"))
    session.flush()
    body = client.get("/admin/status").json()
    job_errors = [e["error"] for e in body["recent_errors"] if e["source"] == "job"]
    assert job_errors == ["still broken"]
    assert body["queue"]["failed"] == 1


def test_status_flags_worker_that_stopped_checking(session, client, monkeypatch):
    monkeypatch.setenv("IMMICH_POLL_SECONDS", "600")
    get_settings.cache_clear()
    state = SyncState(id=1, last_checked_at=datetime.now(UTC) - timedelta(minutes=5))
    session.add(state)
    session.flush()
    body = client.get("/admin/status").json()
    assert body["poll_seconds"] == 600 and body["worker_stale"] is False
    state.last_checked_at = datetime.now(UTC) - timedelta(minutes=21)  # over 2 x 10 min
    session.flush()
    assert client.get("/admin/status").json()["worker_stale"] is True


def test_status_worker_not_stale_before_first_check(session, client):
    assert client.get("/admin/status").json()["worker_stale"] is False


def test_sync_now(session, client):
    res = client.post("/admin/sync-now")
    assert res.status_code == 202
    assert session.get(SyncState, 1).sync_requested is True


# --- fix round 1 --------------------------------------------------------------------


def test_unhide_image_removed_from_album_is_409(session, client):
    item = make(session, "Gone", n_images=2)
    img = item.images[1]
    img.hidden = True  # hidden by sync: asset left the album
    img.provenance = {"album": "removed"}
    session.flush()
    res = client.patch(f"/admin/images/{img.id}", json={"hidden": False, "alt_en": "x"})
    assert res.status_code == 409 and "Charms album" in res.json()["detail"]
    session.refresh(img)
    assert img.hidden is True and img.alt_en is None
    # an owner hide on top doesn't make it unhideable while it's out of the album
    client.patch(f"/admin/images/{img.id}", json={"hidden": True})
    assert client.patch(f"/admin/images/{img.id}", json={"hidden": False}).status_code == 409
    # legacy sync hide without the album marker is refused too
    img.provenance = {}
    session.flush()
    assert client.patch(f"/admin/images/{img.id}", json={"hidden": False}).status_code == 409
    # owner hide/unhide of an album photo still works
    other = item.images[0]
    client.patch(f"/admin/images/{other.id}", json={"hidden": True})
    assert client.patch(f"/admin/images/{other.id}", json={"hidden": False}).status_code == 200


def test_split_off_owner_hidden_item_stays_hidden(session, client):
    item = make(session, "Secret", n_images=2)
    client.post(f"/admin/items/{item.id}/hide")
    moved = item.images[1]
    body = client.post(f"/admin/images/{moved.id}/split").json()
    assert body["status"] == "hidden"
    assert body["provenance"]["hidden"] == "owner"


def test_split_off_unpublished_item_does_not_publish(session, client):
    item = make(session, "Draft", status=ItemStatus.new, n_images=2)
    body = client.post(f"/admin/images/{item.images[1].id}/split").json()
    assert body["status"] == "new"


def test_split_last_visible_photo_hides_old_item(session, client):
    item = make(session, "Two", n_images=2)
    item.images[0].hidden = True
    item.images[0].provenance = {"hidden": "owner"}
    session.flush()
    body = client.post(f"/admin/images/{item.images[1].id}/split").json()
    assert body["status"] == "published"
    session.refresh(item)
    assert item.status == ItemStatus.hidden


@pytest.mark.parametrize("main_status", [ItemStatus.failed, ItemStatus.new])
def test_merge_into_unpublished_main_publishes(session, client, main_status):
    main = make(session, "Main", status=main_status, img_status=ImageStatus.failed)
    other = make(session, "Other")
    body = client.post("/admin/items/merge", json={"main_id": main.id, "other_ids": [other.id]}).json()
    assert body["status"] == "published"


def test_merge_into_nameless_main_gets_placeholder_and_describe_job(session, client):
    # main's own photo failed before AI could name it; the merged-in photo publishes it.
    main = make(session, "Main", status=ItemStatus.failed, img_status=ImageStatus.failed)
    main.name_en = main.name_vi = None
    session.flush()
    other = make(session, "Other")
    body = client.post("/admin/items/merge", json={"main_id": main.id, "other_ids": [other.id]}).json()
    assert body["status"] == "published"
    session.refresh(main)
    assert main.name_en == f"RyChi charm #{main.id}" and main.name_vi == f"Charm RyChi #{main.id}"
    job = session.scalars(select(Job).where(Job.kind == JobKind.describe_item, Job.target_id == main.id)).one()
    assert job.status == JobStatus.queued


def test_merge_into_sync_hidden_main_republishes(session, client):
    main = make(session, "Main", status=ItemStatus.hidden)
    main.images[0].hidden = True
    session.flush()
    other = make(session, "Other")
    body = client.post("/admin/items/merge", json={"main_id": main.id, "other_ids": [other.id]}).json()
    assert body["status"] == "published"


def test_merge_into_owner_hidden_main_stays_hidden(session, client):
    main = make(session, "Main")
    client.post(f"/admin/items/{main.id}/hide")
    other = make(session, "Other")
    body = client.post("/admin/items/merge", json={"main_id": main.id, "other_ids": [other.id]}).json()
    assert body["status"] == "hidden"


# --- admin media --------------------------------------------------------------


def _write_media(media_dir, image_id, name, data=b"x"):
    d = media_dir / str(image_id)
    d.mkdir(parents=True, exist_ok=True)
    (d / name).write_bytes(data)


def test_admin_media_requires_auth(session, client, env):
    item = make(session, "m")
    iid = item.images[0].id
    _write_media(env, iid, "original.jpg")
    bare = TestClient(app)
    assert bare.get(f"/admin/media/{iid}/original.jpg").status_code == 401
    assert bare.get(
        f"/admin/media/{iid}/original.jpg", headers={"x-admin-token": "wrong", "x-admin-user": "u"}
    ).status_code == 401


def test_admin_media_serves_original_and_non_public_images(session, client, env):
    item = make(session, "m", status=ItemStatus.hidden, img_status=ImageStatus.failed)
    image = item.images[0]
    image.hidden = True
    session.flush()
    _write_media(env, image.id, "original.jpg", b"jpeg-bytes")
    _write_media(env, image.id, "cutout.png", b"png-bytes")
    res = client.get(f"/admin/media/{image.id}/original.jpg")
    assert res.status_code == 200
    assert res.content == b"jpeg-bytes"
    assert res.headers["content-type"] == "image/jpeg"
    assert "private" in res.headers["cache-control"]
    res = client.get(f"/admin/media/{image.id}/cutout.png?v=1")
    assert res.status_code == 200
    assert res.headers["content-type"] == "image/png"


def test_admin_media_404s(session, client, env):
    item = make(session, "m")
    iid = item.images[0].id
    _write_media(env, iid, "secret.txt")
    assert client.get(f"/admin/media/{iid}/secret.txt").status_code == 404  # unknown name
    assert client.get(f"/admin/media/{iid}/..%2F..%2Fetc%2Fpasswd").status_code == 404
    assert client.get(f"/admin/media/{iid}/w960.webp").status_code == 404  # missing file
    _write_media(env, 999999, "original.jpg")
    assert client.get("/admin/media/999999/original.jpg").status_code == 404  # no such image
