"""Item rules: provenance, slugs, merge, split, visibility."""

import re
import unicodedata

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session, object_session

from app.ai.describe import Description
from app.jobs import enqueue
from app.models import (
    ImageStatus,
    Item,
    ItemImage,
    ItemStatus,
    Job,
    JobKind,
    JobStatus,
    SlugHistory,
)
from app.vocab import COLORS, FORMS, MOTIFS

AI = "ai"
OWNER = "owner"

# Item fields carrying provenance (text + tags).
ITEM_FIELDS = (
    "name_en",
    "name_vi",
    "description_en",
    "description_vi",
    "features_en",
    "features_vi",
    "form",
    "colors",
    "motifs",
)
# The free-text subset the AI writes; once the owner wrote all of these, describing is pointless.
ITEM_TEXT_FIELDS = ITEM_FIELDS[:6]
# Plain owner-controlled fields without provenance.
ITEM_PLAIN_FIELDS = ("featured", "sort_order")
IMAGE_FIELDS = ("alt_en", "alt_vi", "label_en", "label_vi")
# Provenance key set to OWNER when the owner hid an item/image (album sync must not undo it).
HIDDEN = "hidden"
# Provenance key set by album sync while an image's asset is out of the Immich album.
ALBUM = "album"
REMOVED = "removed"

SLUG_MAX = 60


def slugify(name_en: str) -> str:
    text = (name_en or "").replace("đ", "d").replace("Đ", "D")
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:SLUG_MAX].strip("-")
    return slug or "charm"


def _remember_slug(item: Item, slug: str | None) -> None:
    session = object_session(item)
    if not slug or session is None or item.id is None:
        return
    known = session.scalar(
        select(SlugHistory.id).where(SlugHistory.item_id == item.id, SlugHistory.slug == slug)
    )
    if known is None:
        session.add(SlugHistory(item_id=item.id, slug=slug))


def _reslug(item: Item) -> None:
    new = slugify(item.name_en or "")
    if item.slug != new:
        _remember_slug(item, item.slug)
        item.slug = new


def _set_provenance(holder: Item | ItemImage, field: str, who: str) -> None:
    # Reassign so the JSONB change is detected.
    holder.provenance = {**(holder.provenance or {}), field: who}


def main_image(item: Item) -> ItemImage | None:
    """The image that represents the item: first by position that is ready and not hidden."""
    return next((i for i in item.images if i.status == ImageStatus.ready and not i.hidden), None)


def apply_ai_description(item: Item, d: Description, main: ItemImage | None = None) -> None:
    """Write AI text where the owner hasn't. `main` (default main_image) is the described photo."""
    for field in ITEM_FIELDS:
        if (item.provenance or {}).get(field) == OWNER:
            continue
        value = getattr(d, field)
        setattr(item, field, list(value) if isinstance(value, list) else value)
        _set_provenance(item, field, AI)
    main = main if main is not None else main_image(item)
    if main is not None:
        for field in ("alt_en", "alt_vi"):
            if (main.provenance or {}).get(field) == OWNER:
                continue
            setattr(main, field, getattr(d, field))
            _set_provenance(main, field, AI)
    _reslug(item)


def fill_ai_alt(image: ItemImage, d: Description) -> None:
    """Give a secondary image AI alt text where it has none and the owner hasn't written one."""
    for field in ("alt_en", "alt_vi"):
        if (image.provenance or {}).get(field) == OWNER or getattr(image, field):
            continue
        setattr(image, field, getattr(d, field))
        _set_provenance(image, field, AI)


def apply_placeholder(item: Item) -> None:
    values = {
        "name_en": f"RyChi charm #{item.id}",
        "name_vi": f"Charm RyChi #{item.id}",
        "description_en": "",
        "description_vi": "",
    }
    for field, value in values.items():
        if (item.provenance or {}).get(field) == OWNER:
            continue
        setattr(item, field, value)
        _set_provenance(item, field, AI)
    _reslug(item)


def _validate_tags(changes: dict) -> None:
    if "form" in changes and changes["form"] not in FORMS:
        raise ValueError(f"unknown form: {changes['form']!r}")
    for key, vocab in (("colors", COLORS), ("motifs", MOTIFS)):
        if key in changes:
            bad = [v for v in changes[key] if v not in vocab]
            if bad:
                raise ValueError(f"unknown {key}: {bad}")


def owner_edit(item: Item, changes: dict) -> None:
    allowed = set(ITEM_FIELDS) | set(ITEM_PLAIN_FIELDS)
    unknown = set(changes) - allowed
    if unknown:
        raise ValueError(f"unknown fields: {sorted(unknown)}")
    _validate_tags(changes)
    for field, value in changes.items():
        setattr(item, field, list(value) if isinstance(value, (list, tuple)) else value)
        if field in ITEM_FIELDS:
            _set_provenance(item, field, OWNER)
    if "name_en" in changes:
        _reslug(item)


def owner_edit_image(image: ItemImage, changes: dict) -> None:
    unknown = set(changes) - set(IMAGE_FIELDS)
    if unknown:
        raise ValueError(f"unknown fields: {sorted(unknown)}")
    for field, value in changes.items():
        setattr(image, field, value)
        _set_provenance(image, field, OWNER)


def merge(session: Session, main_id: int, other_ids: list[int]) -> Item:
    other_ids = list(dict.fromkeys(other_ids))
    if main_id in other_ids:
        raise ValueError("main item cannot be merged into itself")
    main = session.get(Item, main_id)
    others = [session.get(Item, i) for i in other_ids]
    if main is None or any(o is None for o in others):
        raise ValueError("item not found")
    for other in others:
        # Re-point history (incl. redirects of earlier merges) before the cascade delete.
        session.execute(
            update(SlugHistory).where(SlugHistory.item_id == other.id).values(item_id=main.id)
        )
        session.add(SlugHistory(item_id=main.id, slug=other.slug or "", old_item_id=other.id))
        # describe_item targets an item id; image-targeted jobs stay valid on main.
        session.execute(
            delete(Job).where(
                Job.kind == JobKind.describe_item,
                Job.target_id == other.id,
                Job.status == JobStatus.queued,
            )
        )
        for image in list(other.images):
            main.images.append(image)  # moves it out of other.images
        session.flush()
        session.delete(other)
    for pos, image in enumerate(main.images):
        image.position = pos
    session.flush()
    return main


def split(session: Session, image_id: int) -> Item:
    image = session.get(ItemImage, image_id)
    if image is None:
        raise ValueError("image not found")
    old = image.item
    if len(old.images) <= 1:
        raise ValueError("cannot split the only image of an item")
    new = Item(status=ItemStatus.new)
    session.add(new)
    session.flush()
    image.item = new  # backref moves it out of old.images
    image.position = 0
    for pos, remaining in enumerate(old.images):
        remaining.position = pos
    session.flush()
    enqueue(session, JobKind.describe_item, new.id)
    return new


def reorder(session: Session, item_id: int, image_ids: list[int]) -> None:
    item = session.get(Item, item_id)
    if item is None:
        raise ValueError("item not found")
    by_id = {i.id: i for i in item.images}
    if sorted(image_ids) != sorted(by_id):
        raise ValueError("image_ids must list exactly the item's images")
    for pos, image_id in enumerate(image_ids):
        by_id[image_id].position = pos
    session.flush()
    session.refresh(item)


def apply_translation(holder: Item | ItemImage, field: str, value: str | list[str]) -> None:
    """Write an AI translation the owner asked for (may replace owner text); marks it AI.
    Items take their text fields; images take their alt/label fields."""
    allowed = IMAGE_FIELDS if isinstance(holder, ItemImage) else ITEM_FIELDS
    if field not in allowed:
        raise ValueError(f"unknown field: {field!r}")
    setattr(holder, field, list(value) if isinstance(value, list) else value)
    _set_provenance(holder, field, AI)
    if isinstance(holder, Item) and field == "name_en":
        _reslug(holder)


def owner_wrote_all_text(item: Item) -> bool:
    """True when every AI-writable text field (names, descriptions, features) is the owner's."""
    prov = item.provenance or {}
    return all(prov.get(f) == OWNER for f in ITEM_TEXT_FIELDS)


def owner_hidden(holder: Item | ItemImage) -> bool:
    return (holder.provenance or {}).get(HIDDEN) == OWNER


def set_owner_hidden(holder: Item | ItemImage, hidden: bool) -> None:
    """Record (or clear) that the owner hid this, so album sync leaves it alone."""
    prov = dict(holder.provenance or {})
    if hidden:
        prov[HIDDEN] = OWNER
    else:
        prov.pop(HIDDEN, None)
    holder.provenance = prov


def removed_from_album(image: ItemImage) -> bool:
    return (image.provenance or {}).get(ALBUM) == REMOVED


def set_removed_from_album(image: ItemImage, removed: bool) -> None:
    prov = dict(image.provenance or {})
    if removed:
        prov[ALBUM] = REMOVED
    else:
        prov.pop(ALBUM, None)
    image.provenance = prov


def update_visibility(item: Item) -> None:
    """Item hidden when no image is visible; re-published when one is ready again,
    unless the owner hid the item."""
    visible = [i for i in item.images if not i.hidden]
    if not visible:
        item.status = ItemStatus.hidden
    elif (
        item.status == ItemStatus.hidden
        and not owner_hidden(item)
        and any(i.status == ImageStatus.ready for i in visible)
    ):
        item.status = ItemStatus.published


def public_status(item: Item) -> bool:
    return (
        item.status == ItemStatus.published
        and any(i.status == ImageStatus.ready and not i.hidden for i in item.images)
    )


def _resolve_bare_slug(session: Session, slug: str) -> Item | None:
    """Old-site links were /collections/<slug> with no id: match a current slug, else history."""
    if not slug:
        return None
    item = session.scalars(select(Item).where(Item.slug == slug).order_by(Item.id).limit(1)).first()
    if item is not None:
        return item
    item_id = session.scalar(
        select(SlugHistory.item_id)
        .where(SlugHistory.slug == slug)
        .order_by(SlugHistory.id.desc())
        .limit(1)
    )
    return session.get(Item, item_id) if item_id is not None else None


def resolve_ref(session: Session, ref: str) -> tuple[Item | None, bool]:
    m = re.match(r"(\d{1,9})(?:-(.*))?$", ref or "", re.DOTALL)
    if not m:
        return _resolve_bare_slug(session, ref or ""), False
    item_id = int(m.group(1))
    item = session.get(Item, item_id)
    if item is None:
        moved = session.scalar(
            select(SlugHistory.item_id).where(SlugHistory.old_item_id == item_id).limit(1)
        )
        item = session.get(Item, moved) if moved is not None else None
        return (item, False) if item is not None else (None, False)
    return item, (m.group(2) or "") == (item.slug or "")
