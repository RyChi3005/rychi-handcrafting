"""Job handlers: photo -> cutout + variants -> AI naming -> published; plus client revalidation."""

import asyncio
import io
import logging
from datetime import UTC, datetime, timedelta

import httpx
from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.describe import Description, RejectedReply, describe_image
from app.ai.llama_swap import AssistError
from app.config import get_settings
from app.images.cutout import Cutter, load_photo
from app.images.storage import media_path, save_bytes
from app.images.variants import make_variants
from app.immich import Immich
from app.items import (
    apply_ai_description,
    apply_placeholder,
    fill_ai_alt,
    main_image,
    owner_hidden,
    owner_wrote_all_text,
    public_status,
)
from app.jobs import enqueue, postpone
from app.models import ImageStatus, Item, ItemImage, ItemStatus, Job, JobKind

log = logging.getLogger(__name__)

DESCRIBE_RETRY = timedelta(minutes=30)
AI_MAX_EDGE = 1024
JPEG_QUALITY = 90
REVALIDATE_TIMEOUT = 5.0

ALL = "all"  # revalidate target meaning "every page"


def revalidate(target: int | str | None) -> None:
    """Ask the client to refresh its cache for one item (or ALL). Never raises."""
    if target is None:
        return
    s = get_settings()
    if not s.client_revalidate_url:
        return
    body = {"all": True} if target == ALL else {"item_id": target}
    try:
        res = httpx.post(
            s.client_revalidate_url,
            headers={"x-revalidate-token": s.revalidate_token or ""},
            json=body,
            timeout=REVALIDATE_TIMEOUT,
        )
        if res.status_code >= 400:
            log.warning("Revalidate %s returned %s", body, res.status_code)
    except httpx.HTTPError as e:
        log.warning("Revalidate %s failed: %s", body, e)


def _ai_png(cutout: Image.Image) -> bytes:
    """Cutout on white, long edge <= AI_MAX_EDGE, as PNG (empty pixels are black otherwise)."""
    img = cutout.convert("RGBA")
    img.thumbnail((AI_MAX_EDGE, AI_MAX_EDGE), Image.LANCZOS)
    flat = Image.new("RGB", img.size, (255, 255, 255))
    flat.paste(img, mask=img.getchannel("A"))
    buf = io.BytesIO()
    flat.save(buf, "PNG")
    return buf.getvalue()


def _describe(png: bytes) -> tuple[Description | None, str | None]:
    """(description, None), or (None, why) when AI is unavailable or its answer is unusable.
    `why` ends up on the retry job, so the admin status line can show "Retrying: <why>"."""
    try:
        d = asyncio.run(describe_image(png))
    except AssistError as e:
        log.info("AI description unavailable (%s): %s", e.code, e)
        return None, f"AI unavailable ({e.code}): {e}"
    except RejectedReply as e:  # e.g. "AI reply mentioned 'mạ vàng'"
        log.info("AI description rejected: %s", e)
        return None, str(e)
    return (d, None) if d is not None else (None, "AI reply was unusable")


def _locked_item(session: Session, item_id: int) -> Item | None:
    """Re-read the item and its images from the database under row locks.

    Called after the slow steps (cutout, AI call), so the write-back sees owner edits made
    meanwhile and provenance checks run on current data, not on a stale in-memory copy.
    """
    item = session.get(Item, item_id, with_for_update=True, populate_existing=True)
    if item is None:
        return None
    session.scalars(
        select(ItemImage)
        .where(ItemImage.item_id == item_id)
        .order_by(ItemImage.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).all()
    session.expire(item, ["images"])
    return item


def _public_text(item: Item) -> tuple:
    return (
        item.name_en, item.name_vi, item.description_en, item.description_vi,
        tuple(item.features_en or ()), tuple(item.features_vi or ()),
        item.form, tuple(item.colors or ()), tuple(item.motifs or ()), item.slug,
        tuple((i.id, i.alt_en, i.alt_vi) for i in item.images),
    )  # fmt: skip


def _name_item(
    session: Session,
    item: Item,
    main: ItemImage,
    d: Description | None,
    job: Job | None = None,
    ai_error: str | None = None,
) -> None:
    """Apply AI text (alt goes to `main`, the described photo), or on AI trouble a placeholder
    (only if unnamed) and a describe retry in 30 min that remembers why (`ai_error`)."""
    if d is not None:
        apply_ai_description(item, d, main)
        for image in item.images:
            if image is not main and image.status == ImageStatus.ready:
                fill_ai_alt(image, d)
        return
    if not item.name_en:
        apply_placeholder(item)
    if job is not None and job.kind == JobKind.describe_item and job.target_id == item.id:
        postpone(job, DESCRIBE_RETRY)  # same row, attempts untouched: AI downtime isn't a failure
        retry = job
    else:
        retry = enqueue(session, JobKind.describe_item, item.id, run_after=datetime.now(UTC) + DESCRIBE_RETRY)
    retry.last_error = ai_error


def _save_cutout_files(image_id: int, cutout: Image.Image) -> str:
    """Write cutout.png and the WebP variants; returns the blur data URL."""
    buf = io.BytesIO()
    cutout.save(buf, "PNG")
    save_bytes(image_id, "cutout.png", buf.getvalue())
    variants = make_variants(cutout)
    for key in ("w480", "w960", "w1600"):
        save_bytes(image_id, f"{key}.webp", variants[key])
    return variants["blur"]


def _publish(item: Item) -> None:
    """Publish after a successful cutout. A hidden item stays hidden if the owner hid it or it
    has no ready visible photo; one hidden only by sync (e.g. before its photo was processed)
    is published, like update_visibility does."""
    item.error = None
    if item.status == ItemStatus.hidden and (
        owner_hidden(item)
        or not any(i.status == ImageStatus.ready and not i.hidden for i in item.images)
    ):
        return
    item.status = ItemStatus.published
    if item.published_at is None:
        item.published_at = datetime.now(UTC)


def _cut_and_publish(
    session: Session, image: ItemImage, photo: Image.Image, cutter: Cutter, *, original: bool
) -> int | None:
    """Cut out, save files, describe if the item has no name yet; then write back under lock."""
    image_id = image.id
    cutout = cutter.cut(photo)
    blur = _save_cutout_files(image_id, cutout)
    wants_name = not image.item.name_en
    d, ai_error = _describe(_ai_png(cutout)) if wants_name else (None, None)

    current = session.scalars(
        select(ItemImage).where(ItemImage.id == image_id).execution_options(populate_existing=True)
    ).first()
    if current is None:
        return None
    item = _locked_item(session, current.item_id)
    if item is None:
        return None
    image = session.get(ItemImage, image_id)
    if original:
        image.original_path = f"{image_id}/original.jpg"
    image.cutout_path = f"{image_id}/cutout.png"
    image.blur = blur
    image.width, image.height = cutout.size
    image.status = ImageStatus.ready
    image.error = None
    _publish(item)
    if wants_name:
        _name_item(session, item, image, d, ai_error=ai_error)
    session.flush()
    return item.id if item.status == ItemStatus.published else None


def process_image(session: Session, image_id: int, immich: Immich, cutter: Cutter) -> int | None:
    """Download, cut out and publish one image. Returns the item id to revalidate."""
    image = session.get(ItemImage, image_id)
    if image is None:
        return None
    if not image.immich_asset_id:
        raise ValueError(f"image {image_id} has no Immich asset")
    photo = load_photo(immich.download_original(image.immich_asset_id))
    buf = io.BytesIO()
    photo.save(buf, "JPEG", quality=JPEG_QUALITY)
    save_bytes(image_id, "original.jpg", buf.getvalue())
    return _cut_and_publish(session, image, photo, cutter, original=True)


def cutout_image(session: Session, image_id: int, cutter: Cutter) -> int | None:
    """Re-run the cutout for one image from its saved original.jpg."""
    image = session.get(ItemImage, image_id)
    if image is None:
        return None
    path = media_path(image_id, "original.jpg")
    if path is None or not path.exists():
        raise FileNotFoundError(f"image {image_id} has no saved original.jpg")
    with Image.open(path) as f:
        photo = f.convert("RGB")
    return _cut_and_publish(session, image, photo, cutter, original=False)


def describe_item(session: Session, item_id: int, job: Job | None = None) -> int | None:
    """(Re)describe an item from its main image. AI downtime reschedules `job`, never fails it."""
    item = session.get(Item, item_id)
    if item is None:  # merged away or deleted
        return None
    if owner_wrote_all_text(item):
        return None  # nothing the AI may change: done, no AI call and no retry
    main = main_image(item)
    path = media_path(main.id, "cutout.png") if main is not None else None
    if path is None or not path.exists():
        return None  # process_image names the item once a cutout exists
    main_id = main.id
    with Image.open(path) as f:
        png = _ai_png(f)
    d, ai_error = _describe(png)

    item = _locked_item(session, item_id)
    if item is None:  # merged away during the AI call
        return None
    main = session.get(ItemImage, main_id)
    if main not in item.images:  # moved during the AI call: describe again from scratch
        if job is not None:
            postpone(job, timedelta(0))
        return None
    before = _public_text(item)
    _name_item(session, item, main, d, job, ai_error=ai_error)
    session.flush()
    changed = _public_text(item) != before
    return item.id if changed and item.status == ItemStatus.published else None


def run_job(session: Session, job: Job, immich: Immich | None, cutter: Cutter) -> int | None:
    """Dispatch one job. Returns the item id to revalidate after commit, if any."""
    match job.kind:
        case JobKind.process_image:
            if immich is None:
                raise RuntimeError("Immich is not configured")
            return process_image(session, job.target_id, immich, cutter)
        case JobKind.cutout_image:
            return cutout_image(session, job.target_id, cutter)
        case JobKind.describe_item:
            return describe_item(session, job.target_id, job)
    raise ValueError(f"unknown job kind {job.kind!r}")


def mark_failed(session: Session, job: Job, err: str) -> int | None:
    """Record a job failure on its image/item. Returns the item id to revalidate, if any."""
    if job.kind not in (JobKind.process_image, JobKind.cutout_image):
        return None
    image = session.get(ItemImage, job.target_id)
    if image is None:
        return None
    item = image.item
    was_public = public_status(item)
    # A failed re-run keeps the previous cutout files, so a ready image stays ready.
    if job.kind == JobKind.process_image or image.status != ImageStatus.ready:
        image.status = ImageStatus.failed
    image.error = err
    item.error = err
    if not public_status(item) and item.status != ItemStatus.hidden:
        item.status = ItemStatus.failed
    session.flush()
    return item.id if was_public != public_status(item) else None
