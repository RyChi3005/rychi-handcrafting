import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError

from app.api.main import app
from app.models import Item, ItemImage, ItemStatus


def test_item_defaults(session):
    item = Item()
    session.add(item)
    session.flush()
    session.refresh(item)
    assert item.status == ItemStatus.new
    assert item.provenance == {}
    assert item.featured is False
    assert item.features_en == []


def test_immich_asset_id_unique(session):
    item = Item()
    session.add(item)
    session.flush()
    session.add(ItemImage(item_id=item.id, immich_asset_id="abc"))
    session.flush()
    session.add(ItemImage(item_id=item.id, immich_asset_id="abc"))
    with pytest.raises(IntegrityError):
        session.flush()


def test_health():
    r = TestClient(app).get("/health")
    assert r.status_code == 200
    assert r.json() == {"ok": True}
