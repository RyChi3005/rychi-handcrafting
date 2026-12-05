import pytest
from sqlalchemy import select

from app import items as rules
from app.ai.describe import Description
from app.models import (
    ImageStatus,
    Item,
    ItemImage,
    ItemStatus,
    Job,
    JobKind,
    SlugHistory,
)
from app.schemas import item_out


def make_item(session, n_images=1, status=ItemStatus.published, **kw):
    item = Item(status=status, **kw)
    session.add(item)
    session.flush()
    for i in range(n_images):
        session.add(ItemImage(item_id=item.id, position=i, status=ImageStatus.ready))
    session.flush()
    session.refresh(item)
    return item


def desc(**kw):
    base = dict(
        name_en="Lilac bow",
        name_vi="Nơ tím",
        description_en="A bow.",
        description_vi="Một cái nơ.",
        features_en=["soft"],
        features_vi=["mềm"],
        alt_en="alt en",
        alt_vi="alt vi",
        form="clasp",
        colors=["lilac"],
        motifs=["bow"],
    )
    base.update(kw)
    return Description(**base)


def test_slugify():
    assert rules.slugify("Mint Bear!") == "mint-bear"
    assert rules.slugify("Nơ tím") == "no-tim"
    assert rules.slugify("???") == "charm"
    assert len(rules.slugify("a" * 100)) <= 60


def test_ai_does_not_overwrite_owner_fields(session):
    item = make_item(session)
    rules.owner_edit(item, {"name_en": "Mint bear"})
    rules.apply_ai_description(item, desc())
    assert item.name_en == "Mint bear"
    assert item.provenance["name_en"] == "owner"
    assert item.description_en == "A bow."
    assert item.provenance["description_en"] == "ai"
    assert item.name_vi == "Nơ tím"
    assert item.slug == "mint-bear"
    assert item.images[0].alt_en == "alt en"
    assert item.images[0].provenance["alt_en"] == "ai"


def test_ai_respects_owner_image_alt(session):
    item = make_item(session)
    rules.owner_edit_image(item.images[0], {"alt_en": "mine"})
    rules.apply_ai_description(item, desc())
    assert item.images[0].alt_en == "mine"
    assert item.images[0].alt_vi == "alt vi"


def test_rename_keeps_old_slug_redirectable(session):
    item = make_item(session)
    rules.apply_ai_description(item, desc(name_en="Old name"))
    assert item.slug == "old-name"
    rules.owner_edit(item, {"name_en": "New name"})
    assert item.slug == "new-name"
    found, canonical = rules.resolve_ref(session, f"{item.id}-old-name")
    assert found is item and canonical is False
    found, canonical = rules.resolve_ref(session, f"{item.id}-new-name")
    assert found is item and canonical is True
    found, canonical = rules.resolve_ref(session, f"{item.id}-whatever")
    assert found is item and canonical is False


def test_resolve_unknown_or_garbage_ref(session):
    assert rules.resolve_ref(session, "999999-x") == (None, False)
    assert rules.resolve_ref(session, "abc") == (None, False)


def test_current_slug_without_id_resolves(session):
    item = make_item(session)
    rules.owner_edit(item, {"name_en": "Mint bear"})
    session.flush()
    found, canonical = rules.resolve_ref(session, "mint-bear")
    assert found is item and canonical is False


def test_history_slug_without_id_resolves(session):
    item = make_item(session)
    rules.owner_edit(item, {"name_en": "Old legacy name"})
    session.flush()
    rules.owner_edit(item, {"name_en": "Brand new name"})
    session.flush()
    found, canonical = rules.resolve_ref(session, "old-legacy-name")
    assert found is item and canonical is False


def test_owner_edit_rejects_unknown_color(session):
    item = make_item(session)
    with pytest.raises(ValueError):
        rules.owner_edit(item, {"colors": ["neon"]})
    with pytest.raises(ValueError):
        rules.owner_edit(item, {"form": "hat"})
    with pytest.raises(ValueError):
        rules.owner_edit(item, {"motifs": ["dragon"]})
    with pytest.raises(ValueError):
        rules.owner_edit(item, {"bogus": 1})


def test_owner_edit_featured_not_provenance(session):
    item = make_item(session)
    rules.owner_edit(item, {"featured": True, "sort_order": 3, "colors": ["mint"]})
    assert item.featured is True and item.sort_order == 3
    assert "featured" not in item.provenance
    assert item.provenance["colors"] == "owner"


def test_placeholder(session):
    item = make_item(session)
    rules.owner_edit(item, {"name_vi": "Tên"})
    rules.apply_placeholder(item)
    assert item.name_en == f"RyChi charm #{item.id}"
    assert item.name_vi == "Tên"
    assert item.description_en == ""
    assert item.slug == f"rychi-charm-{item.id}"


def test_merge_moves_images_and_slugs(session):
    main = make_item(session, 2)
    a = make_item(session, 1)
    b = make_item(session, 2)
    rules.apply_ai_description(a, desc(name_en="Alpha"))
    rules.apply_ai_description(b, desc(name_en="Beta"))
    a_img = a.images[0].id
    b_imgs = [i.id for i in b.images]
    a_id, b_id = a.id, b.id
    result = rules.merge(session, main.id, [a_id, b_id])
    assert result is main
    session.refresh(main)
    assert [i.id for i in main.images] == [main.images[0].id, main.images[1].id, a_img, *b_imgs]
    assert [i.position for i in main.images] == list(range(5))
    assert session.get(Item, a_id) is None and session.get(Item, b_id) is None
    slugs = set(session.scalars(select(SlugHistory.slug).where(SlugHistory.item_id == main.id)))
    assert {"alpha", "beta"} <= slugs


def test_merge_validation(session):
    main = make_item(session)
    with pytest.raises(ValueError):
        rules.merge(session, main.id, [main.id])
    with pytest.raises(ValueError):
        rules.merge(session, main.id, [999999])


def test_split_refuses_last_image(session):
    item = make_item(session, 1)
    with pytest.raises(ValueError):
        rules.split(session, item.images[0].id)


def test_split_moves_image(session):
    item = make_item(session, 3)
    moved = item.images[1]
    new = rules.split(session, moved.id)
    session.refresh(item)
    assert new.status == ItemStatus.new
    assert [i.id for i in new.images] == [moved.id]
    assert moved.position == 0
    assert [i.position for i in item.images] == [0, 1]
    job = session.scalars(
        select(Job).where(Job.kind == JobKind.describe_item, Job.target_id == new.id)
    ).one()
    assert job is not None


def test_reorder(session):
    item = make_item(session, 3)
    ids = [i.id for i in item.images]
    rules.reorder(session, item.id, ids[::-1])
    session.refresh(item)
    assert [i.id for i in item.images] == ids[::-1]
    with pytest.raises(ValueError):
        rules.reorder(session, item.id, ids[:2])


def test_public_status_requires_ready_visible_image(session):
    item = make_item(session, 1)
    assert rules.public_status(item) is True
    img = item.images[0]
    img.hidden = True
    assert rules.public_status(item) is False
    img.hidden = False
    img.status = ImageStatus.processing
    assert rules.public_status(item) is False
    img.status = ImageStatus.ready
    item.status = ItemStatus.hidden
    assert rules.public_status(item) is False
    item.status = ItemStatus.new
    assert rules.public_status(item) is False


def test_item_out_filters_images_and_fallbacks(session):
    item = make_item(session, 3)
    item.images[1].hidden = True
    item.images[2].status = ImageStatus.processing
    item.slug = "x"
    out = item_out(item)
    assert out.ref == f"{item.id}-x"
    assert len(out.images) == 1
    assert out.name.en == "" and out.name.vi == ""
    assert out.images[0].src.w480 == f"/media/{item.images[0].id}/w480.webp?v=0"
    assert out.images[0].src.cutout == f"/media/{item.images[0].id}/cutout.png?v=0"
    assert out.images[0].label is None


def test_merged_away_ref_redirects_to_main(session):
    main = make_item(session)
    other = make_item(session)
    rules.apply_ai_description(other, desc(name_en="Alpha"))
    other_id = other.id
    rules.merge(session, main.id, [other_id])
    found, canonical = rules.resolve_ref(session, f"{other_id}-alpha")
    assert found is main and canonical is False


def test_merge_chain_redirects(session):
    c = make_item(session)
    b = make_item(session)
    a = make_item(session)
    a_id, b_id = a.id, b.id
    rules.merge(session, b.id, [a_id])
    rules.merge(session, c.id, [b_id])
    for old in (a_id, b_id):
        found, canonical = rules.resolve_ref(session, f"{old}-x")
        assert found is c and canonical is False


def test_merge_cancels_queued_describe_jobs(session):
    from app.jobs import enqueue

    main = make_item(session)
    other = make_item(session)
    enqueue(session, JobKind.describe_item, other.id)
    keep = enqueue(session, JobKind.describe_item, main.id)
    other_id = other.id
    rules.merge(session, main.id, [other_id])
    left = session.scalars(select(Job).where(Job.kind == JobKind.describe_item)).all()
    assert [j.id for j in left if j.target_id == other_id] == []
    assert keep in left
