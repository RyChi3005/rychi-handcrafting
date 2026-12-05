import httpx
import pytest
import respx
from sqlalchemy import select

from app.immich import Immich
from app.jobs import enqueue
from app.models import ImageStatus, Item, ItemImage, ItemStatus, Job, JobKind, SyncState
from app.pipeline.sync import sync_once

BASE = "http://immich.test"


def asset(id_, type_="IMAGE"):
    return {
        "id": id_,
        "checksum": f"sum-{id_}",
        "type": type_,
        "fileCreatedAt": "2026-10-22T14:24:25.000Z",
    }


def mock_album(router, assets, album_id="alb1", inline=True):
    router.get(f"{BASE}/api/albums").mock(
        return_value=httpx.Response(200, json=[{"id": album_id, "albumName": "Charms"}])
    )
    body = {"id": album_id, "assetCount": len(assets)}
    if inline:
        body["assets"] = assets
    router.get(f"{BASE}/api/albums/{album_id}").mock(return_value=httpx.Response(200, json=body))


def run(session):
    return sync_once(session, Immich(BASE, "key"))


@respx.mock
def test_sync_creates_items_for_new_images_only(session):
    mock_album(respx, [asset("a1"), asset("a2"), asset("v1", "VIDEO")])
    result = run(session)
    assert (result.new, result.hidden) == (2, 0)
    items = session.scalars(select(Item)).all()
    assert len(items) == 2
    assert all(i.status == ItemStatus.new for i in items)
    img = session.scalars(select(ItemImage).where(ItemImage.immich_asset_id == "a1")).one()
    assert img.position == 0
    assert img.status == ImageStatus.new
    assert img.source_checksum == "sum-a1"
    assert img.taken_at is not None and img.taken_at.tzinfo is not None
    jobs = session.scalars(select(Job).where(Job.kind == JobKind.process_image)).all()
    assert {j.target_id for j in jobs} == {i.id for i in session.scalars(select(ItemImage)).all()}
    state = session.get(SyncState, 1)
    assert state.last_checked_at and state.last_new_item_at and state.last_error is None


@respx.mock
def test_sync_is_idempotent(session):
    mock_album(respx, [asset("a1"), asset("a2")])
    run(session)
    result = run(session)
    assert result.new == 0
    assert len(session.scalars(select(Item)).all()) == 2
    assert len(session.scalars(select(Job)).all()) == 2


@respx.mock
def test_asset_removed_from_album_hides_image(session):
    mock_album(respx, [asset("a1"), asset("a2")])
    run(session)
    respx.reset()
    mock_album(respx, [asset("a2")])
    result = run(session)
    assert result.hidden == 1
    a1 = session.scalars(select(ItemImage).where(ItemImage.immich_asset_id == "a1")).one()
    a2 = session.scalars(select(ItemImage).where(ItemImage.immich_asset_id == "a2")).one()
    assert a1.hidden is True and a2.hidden is False
    assert a1.item.status == ItemStatus.hidden
    assert a2.item.status == ItemStatus.new


@respx.mock
def test_readded_asset_is_unhidden(session):
    mock_album(respx, [asset("a1")])
    run(session)
    img = session.scalars(select(ItemImage)).one()
    img.status = ImageStatus.ready
    img.item.status = ItemStatus.published
    session.flush()
    respx.reset()
    mock_album(respx, [])
    run(session)
    assert img.hidden is True and img.item.status == ItemStatus.hidden
    respx.reset()
    mock_album(respx, [asset("a1")])
    result = run(session)
    assert result.new == 0
    assert img.hidden is False
    assert img.item.status == ItemStatus.published


@respx.mock
def test_wrong_api_key_records_error(session):
    respx.get(f"{BASE}/api/albums").mock(return_value=httpx.Response(401, json={"message": "no"}))
    result = run(session)
    assert (result.new, result.hidden) == (0, 0)
    state = session.get(SyncState, 1)
    assert "401" in state.last_error
    assert state.last_checked_at is not None


@respx.mock
def test_album_missing_records_error(session):
    respx.get(f"{BASE}/api/albums").mock(
        return_value=httpx.Response(200, json=[{"id": "x", "albumName": "Other"}])
    )
    run(session)
    assert "Charms" in session.get(SyncState, 1).last_error


@respx.mock
def test_success_clears_error_and_sync_requested(session):
    session.add(SyncState(id=1, last_error="old", sync_requested=True))
    session.flush()
    mock_album(respx, [])
    run(session)
    state = session.get(SyncState, 1)
    assert state.last_error is None and state.sync_requested is False
    assert state.last_new_item_at is None


@respx.mock
def test_search_metadata_pagination_fallback(session):
    # assetCount says 3 but no inline assets -> page through search/metadata
    respx.get(f"{BASE}/api/albums").mock(
        return_value=httpx.Response(200, json=[{"id": "alb1", "albumName": "charms"}])
    )
    respx.get(f"{BASE}/api/albums/alb1").mock(
        return_value=httpx.Response(200, json={"id": "alb1", "assetCount": 3})
    )
    pages = [
        {"assets": {"items": [asset("a1"), asset("a2")], "nextPage": "2"}},
        {"assets": {"items": [asset("a3")], "nextPage": None}},
    ]
    route = respx.post(f"{BASE}/api/search/metadata").mock(
        side_effect=[httpx.Response(200, json=p) for p in pages]
    )
    result = run(session)
    assert result.new == 3
    assert route.call_count == 2


@respx.mock
def test_shared_album_and_url_normalisation(session):
    respx.get(f"{BASE}/api/albums", params={"shared": "true"}).mock(
        return_value=httpx.Response(200, json=[{"id": "alb1", "albumName": "Charms"}])
    )
    respx.get(f"{BASE}/api/albums").mock(return_value=httpx.Response(200, json=[]))
    respx.get(f"{BASE}/api/albums/alb1").mock(
        return_value=httpx.Response(200, json={"id": "alb1", "assetCount": 1, "assets": [asset("a1")]})
    )
    client = Immich(BASE + "/api/", "key")
    assert sync_once(session, client).new == 1


@respx.mock
def test_download_original_sends_api_key():
    route = respx.get(f"{BASE}/api/assets/a1/original").mock(
        return_value=httpx.Response(200, content=b"bytes")
    )
    assert Immich(BASE, "secret").download_original("a1") == b"bytes"
    assert route.calls[0].request.headers["x-api-key"] == "secret"


def test_not_configured_records_error(session):
    result = sync_once(session, None)
    assert (result.new, result.hidden) == (0, 0)
    assert session.get(SyncState, 1).last_error == "Immich is not configured"


@respx.mock
def test_html_200_records_error(session):
    respx.get(f"{BASE}/api/albums").mock(
        return_value=httpx.Response(200, text="<html>login</html>")
    )
    result = run(session)
    assert (result.new, result.hidden) == (0, 0)
    assert "unexpected response" in session.get(SyncState, 1).last_error


@respx.mock
def test_unexpected_shape_records_error(session):
    respx.get(f"{BASE}/api/albums").mock(return_value=httpx.Response(200, json={"oops": 1}))
    run(session)
    assert "unexpected response" in session.get(SyncState, 1).last_error


@respx.mock
def test_search_returning_more_than_album_count_is_refused(session):
    # An Immich that ignores albumIds would hand back the whole library: import nothing.
    respx.get(f"{BASE}/api/albums").mock(
        return_value=httpx.Response(200, json=[{"id": "alb1", "albumName": "Charms"}])
    )
    respx.get(f"{BASE}/api/albums/alb1").mock(
        return_value=httpx.Response(200, json={"id": "alb1", "assetCount": 2})
    )
    respx.post(f"{BASE}/api/search/metadata").mock(
        return_value=httpx.Response(
            200, json={"assets": {"items": [asset("a1"), asset("a2"), asset("a3")], "nextPage": None}}
        )
    )
    result = run(session)
    assert result.new == 0
    assert "album filter ignored" in session.get(SyncState, 1).last_error
    assert session.scalars(select(ItemImage)).all() == []


@respx.mock
def test_repeating_next_page_stops(session):
    respx.get(f"{BASE}/api/albums").mock(
        return_value=httpx.Response(200, json=[{"id": "alb1", "albumName": "Charms"}])
    )
    respx.get(f"{BASE}/api/albums/alb1").mock(
        return_value=httpx.Response(200, json={"id": "alb1", "assetCount": 5})
    )
    respx.post(f"{BASE}/api/search/metadata").mock(
        return_value=httpx.Response(200, json={"assets": {"items": [], "nextPage": "1"}})
    )
    run(session)
    assert "pagination" in session.get(SyncState, 1).last_error


def test_unexpected_exception_is_recorded(session):
    class Boom:
        def find_album(self, name):
            raise RuntimeError("kaput")

    sync_once(session, Boom())
    assert "RuntimeError: kaput" in session.get(SyncState, 1).last_error


@respx.mock
def test_owner_hidden_image_stays_hidden_while_in_album(session):
    mock_album(respx, [asset("a1"), asset("a2")])
    run(session)
    img = session.scalars(select(ItemImage).where(ItemImage.immich_asset_id == "a1")).one()
    img.status = ImageStatus.ready
    img.hidden = True
    img.provenance = {"hidden": "owner"}
    session.flush()
    result = run(session)
    assert result.unhidden == 0
    assert img.hidden is True


@respx.mock
def test_owner_hidden_item_not_republished_when_asset_returns(session):
    mock_album(respx, [asset("a1")])
    run(session)
    img = session.scalars(select(ItemImage)).one()
    img.status = ImageStatus.ready
    img.item.status = ItemStatus.hidden
    img.item.provenance = {"hidden": "owner"}
    session.flush()
    respx.reset()
    mock_album(respx, [])
    run(session)
    assert img.hidden is True
    respx.reset()
    mock_album(respx, [asset("a1")])
    result = run(session)
    assert result.unhidden == 1 and img.hidden is False
    assert img.item.status == ItemStatus.hidden


@respx.mock
def test_deleted_asset_is_not_imported(session):
    from app.models import DeletedAsset

    session.add(DeletedAsset(immich_asset_id="a1"))
    session.flush()
    mock_album(respx, [asset("a1"), asset("a2")])
    assert run(session).new == 1
    assert [i.immich_asset_id for i in session.scalars(select(ItemImage))] == ["a2"]


@respx.mock
def test_album_removal_marker_survives_owner_hide(session):
    mock_album(respx, [asset("a1")])
    run(session)
    img = session.scalars(select(ItemImage)).one()
    respx.reset()
    mock_album(respx, [])
    run(session)
    assert img.hidden is True and img.provenance.get("album") == "removed"
    img.provenance = {**img.provenance, "hidden": "owner"}  # owner hides on top
    session.flush()
    run(session)
    assert img.provenance == {"album": "removed", "hidden": "owner"}
    respx.reset()
    mock_album(respx, [asset("a1")])
    run(session)
    assert img.provenance == {"hidden": "owner"} and img.hidden is True
