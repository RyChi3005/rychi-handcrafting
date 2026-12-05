import json

import pytest
from sqlalchemy import func, select

from app.config import get_settings
from app.items import OWNER, public_status, resolve_ref
from app.models import ImageStatus, Item, ItemImage, ItemStatus
from app.seed import DEFAULT_SEED_DIR, seed
from app.vocab import COLORS, FORMS, MOTIFS


@pytest.fixture
def media_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("MEDIA_DIR", str(tmp_path))
    get_settings.cache_clear()
    yield tmp_path
    get_settings.cache_clear()


def _counts(session):
    return (
        session.scalar(select(func.count()).select_from(Item)),
        session.scalar(select(func.count()).select_from(ItemImage)),
    )


def test_seed_counts(session, media_dir):
    seed(session)
    assert _counts(session) == (14, 16)
    items = session.scalars(select(Item).order_by(Item.sort_order)).all()
    assert all(public_status(i) for i in items)
    assert [i.sort_order for i in items] == list(range(14))
    first = items[0]
    assert first.name_en == "Pastel butterfly cascade"
    assert first.name_vi == "Charm bướm pastel"
    assert first.slug == "pastel-butterfly-cascade"
    assert first.featured is True
    assert first.status == ItemStatus.published and first.published_at is not None
    assert len(first.features_en) == 5 == len(first.features_vi)
    assert all(first.provenance.get(f) == OWNER for f in (
        "name_en", "name_vi", "description_en", "description_vi",
        "features_en", "features_vi", "form", "colors", "motifs",
    ))  # fmt: skip
    assert [img.label_en for img in first.images] == ["Whole charm", "Evening light"]
    for item in items:
        for img in item.images:
            assert img.status == ImageStatus.ready
            assert img.blur.startswith("data:image/webp;base64,")
            assert img.width and img.height
            assert img.alt_en and img.alt_vi and img.label_en and img.label_vi
            assert all(img.provenance.get(f) == OWNER for f in ("alt_en", "alt_vi", "label_en", "label_vi"))
            for name in ("original.jpg", "cutout.png", "w480.webp", "w960.webp", "w1600.webp"):
                assert (media_dir / str(img.id) / name).is_file()
            assert img.original_path == f"{img.id}/original.jpg"
            assert img.cutout_path == f"{img.id}/cutout.png"


def test_seed_idempotent(session, media_dir):
    seed(session)
    assert seed(session) == 0
    assert _counts(session) == (14, 16)


def test_seed_skips_when_a_seed_image_exists(session, media_dir):
    # Seed photos are the only images without an Immich asset.
    item = Item(name_en="existing")
    session.add(item)
    session.flush()
    session.add(ItemImage(item_id=item.id, position=0))
    session.flush()
    assert seed(session) == 0
    assert _counts(session) == (1, 1)


def test_seed_runs_after_first_sync_imported_album_photos(session, media_dir):
    # The worker may sync the Immich album before anyone runs the seed: still seed.
    item = Item(name_en="from album", status=ItemStatus.new)
    session.add(item)
    session.flush()
    session.add(ItemImage(item_id=item.id, position=0, immich_asset_id="asset-1"))
    session.flush()
    assert seed(session) == 14
    assert _counts(session) == (15, 17)
    assert seed(session) == 0


def test_seed_tags_in_vocab():
    charms = json.loads((DEFAULT_SEED_DIR / "charms.json").read_text())
    assert len(charms) == 14
    assert sum(len(c["images"]) for c in charms) == 16
    for c in charms:
        assert c["form"] in FORMS
        assert c["colors"] and set(c["colors"]) <= set(COLORS)
        assert c["motifs"] and set(c["motifs"]) <= set(MOTIFS)
        for img in c["images"]:
            assert (DEFAULT_SEED_DIR / "images" / img["file"]).is_file()
            assert (DEFAULT_SEED_DIR / "images" / img["cutout"]).is_file()


def test_legacy_slug_resolves(session, media_dir):
    seed(session)
    found, canonical = resolve_ref(session, "seashell-mermaid-strap")
    assert found is not None and found.slug == "seashell-mermaid-tail-strap"
    assert canonical is False
    found, canonical = resolve_ref(session, "mint-bear")  # unchanged old slug
    assert found is not None and found.name_en == "Mint bear" and canonical is False


def test_charms_carry_legacy_slugs():
    charms = json.loads((DEFAULT_SEED_DIR / "charms.json").read_text())
    slugs = [c["legacy_slug"] for c in charms]
    assert len(set(slugs)) == 14
    assert slugs[0] == "pastel-butterfly-cascade" and slugs[-1] == "smoky-triple-loop"
