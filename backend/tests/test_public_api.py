import os

import pytest
from fastapi.testclient import TestClient

from app.api.main import app
from app.config import get_settings
from app.db import get_session
from app.models import ImageStatus, Item, ItemImage, ItemStatus
from app.schemas import item_out


@pytest.fixture
def media_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("MEDIA_DIR", str(tmp_path))
    get_settings.cache_clear()
    yield tmp_path
    get_settings.cache_clear()


@pytest.fixture
def client(session, media_dir):
    app.dependency_overrides[get_session] = lambda: session
    yield TestClient(app)
    app.dependency_overrides.clear()


def make(session, slug="x", status=ItemStatus.published, n_images=1, img_status=ImageStatus.ready, **kw):
    item = Item(slug=slug, status=status, name_en=slug, name_vi=slug, **kw)
    session.add(item)
    session.flush()
    for pos in range(n_images):
        session.add(ItemImage(item_id=item.id, position=pos, status=img_status))
    session.flush()
    session.refresh(item)
    return item


def test_list_excludes_hidden_failed_unpublished(client, session):
    ok = make(session, "ok")
    make(session, "draft", status=ItemStatus.new)
    make(session, "failed", status=ItemStatus.failed)
    hidden = make(session, "hidden")
    hidden.images[0].hidden = True
    make(session, "processing", img_status=ImageStatus.processing)
    session.flush()
    ids = [i["id"] for i in client.get("/public/items").json()]
    assert ids == [ok.id]


def test_list_order_featured_then_sort_order_then_newest(client, session):
    from datetime import datetime, timezone

    def at(day):
        return datetime(2026, 1, day, tzinfo=timezone.utc)

    a = make(session, "a", sort_order=1, published_at=at(1))
    b = make(session, "b", sort_order=0, published_at=at(1))
    c = make(session, "c", sort_order=0, published_at=at(2))
    f = make(session, "f", sort_order=9, featured=True, published_at=at(1))
    ids = [i["id"] for i in client.get("/public/items").json()]
    assert ids == [f.id, c.id, b.id, a.id]


def test_filters_and(client, session):
    both = make(session, "both", colors=["mint", "pearl"], form="clasp", motifs=["bow", "star"])
    one = make(session, "one", colors=["mint"], form="strap", motifs=["bow"])
    q = lambda s: [i["id"] for i in client.get("/public/items?" + s).json()]  # noqa: E731
    assert q("color=mint&color=pearl") == [both.id]
    assert len(q("color=mint")) == 2
    assert q("form=clasp") == [both.id]
    assert q("motif=bow&motif=star") == [both.id]
    assert q("color=mint&form=strap&motif=bow") == [one.id]
    assert q("color=nope") == []
    assert q("form=nope") == []


def test_item_by_ref_and_not_public(client, session):
    item = make(session, "mint-bear")
    res = client.get(f"/public/items/{item.id}-mint-bear")
    assert res.status_code == 200
    assert res.json()["canonical_ref"] == f"{item.id}-mint-bear"
    assert res.json()["item"]["id"] == item.id
    draft = make(session, "d", status=ItemStatus.new)
    assert client.get(f"/public/items/{draft.id}-d").status_code == 404
    assert client.get("/public/items/99999999-zz").status_code == 404
    assert client.get("/public/items/garbage").status_code == 404


def test_item_by_old_ref_reports_canonical(client, session):
    from app import items as rules

    main = make(session, "main")
    other = make(session, "other")
    other_id = other.id
    rules.merge(session, main.id, [other_id])
    res = client.get(f"/public/items/{other_id}-other")
    assert res.status_code == 200
    assert res.json()["canonical_ref"] == f"{main.id}-main"
    # stale slug of a live item
    main.slug = "renamed"
    session.flush()
    res = client.get(f"/public/items/{main.id}-main")
    assert res.json()["canonical_ref"] == f"{main.id}-renamed"


def _write(media_dir, image_id, name, data=b"x"):
    d = media_dir / str(image_id)
    d.mkdir(parents=True, exist_ok=True)
    (d / name).write_bytes(data)


def test_media_serves_with_types_and_cache_header(client, session, media_dir):
    item = make(session)
    iid = item.images[0].id
    for name, mt in [("w480.webp", "image/webp"), ("w1600.webp", "image/webp"), ("cutout.png", "image/png")]:
        _write(media_dir, iid, name)
        res = client.get(f"/media/{iid}/{name}?v=123")
        assert res.status_code == 200
        assert res.headers["content-type"] == mt
        # A day, not immutable: a re-run cutout or a hidden photo must not stick in caches for a year.
        assert res.headers["cache-control"] == "public, max-age=86400"


def test_media_404s(client, session, media_dir):
    item = make(session)
    iid = item.images[0].id
    for name in ["w480.webp", "original.jpg", "cutout.png"]:
        _write(media_dir, iid, name)
    assert client.get(f"/media/{iid}/original.jpg").status_code == 404  # private
    assert client.get(f"/media/{iid}/secret.txt").status_code == 404
    assert client.get(f"/media/{iid}/w960.webp").status_code == 404  # missing file
    assert client.get("/media/999999/w480.webp").status_code == 404

    item.images[0].hidden = True
    session.flush()
    assert client.get(f"/media/{iid}/w480.webp").status_code == 404
    item.images[0].hidden = False
    item.images[0].status = ImageStatus.processing
    session.flush()
    assert client.get(f"/media/{iid}/w480.webp").status_code == 404


def test_media_404_for_hidden_item(client, session, media_dir):
    item = make(session, status=ItemStatus.new)
    iid = item.images[0].id
    _write(media_dir, iid, "w480.webp")
    assert client.get(f"/media/{iid}/w480.webp").status_code == 404
    item.status = ItemStatus.published
    session.flush()
    assert client.get(f"/media/{iid}/w480.webp").status_code == 200


def test_item_out_src_has_cutout_mtime_version(session, media_dir):
    item = make(session, n_images=2)
    a, b = item.images
    _write(media_dir, a.id, "cutout.png")
    os.utime(media_dir / str(a.id) / "cutout.png", (1_700_000_000, 1_700_000_000))
    out = item_out(item)
    src = out.images[0].src
    for url, name in [(src.w480, "w480.webp"), (src.w960, "w960.webp"), (src.w1600, "w1600.webp"), (src.cutout, "cutout.png")]:
        assert url == f"/media/{a.id}/{name}?v=1700000000"
    assert out.images[1].src.cutout == f"/media/{b.id}/cutout.png?v=0"
