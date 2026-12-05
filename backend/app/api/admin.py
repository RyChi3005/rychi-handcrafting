"""Private admin API: the owner's fixes after auto-publish. Tailnet only, called server-side
by the admin app. Every route needs `x-admin-token` and `x-admin-user`; every change is logged
as `admin <user> <action> <target>` and followed by client revalidation (after commit)."""

import asyncio
import hmac
import json
import logging
import re
import shutil
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import String, and_, cast, delete, exists, func, or_, select
from sqlalchemy.orm import Session, aliased, selectinload

from app.ai.llama_swap import AssistError, chat, read_config
from app.config import get_settings
from app.db import get_session
from app.images.storage import image_dir, media_path
from app.items import (
    apply_placeholder,
    apply_translation,
    merge,
    owner_edit,
    owner_edit_image,
    owner_hidden,
    removed_from_album,
    reorder,
    set_owner_hidden,
    split,
    update_visibility,
)
from app.jobs import STALE_AFTER, enqueue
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
from app.pipeline.process import ALL, revalidate
from app.schemas import AdminItemOut, admin_item_out

log = logging.getLogger(__name__)

RECENT_ERRORS = 10
NAME_MAX = 200  # items.name_* column length


def require_admin(
    x_admin_token: Annotated[str | None, Header()] = None,
    x_admin_user: Annotated[str | None, Header()] = None,
) -> str:
    """The admin's login. Closed (503) when ADMIN_TOKEN is unset: never open by default."""
    expected = get_settings().admin_token
    if not expected:
        raise HTTPException(503, "Admin is not configured")
    if x_admin_token is None or not hmac.compare_digest(
        x_admin_token.encode(), expected.encode()
    ):
        raise HTTPException(401, "Invalid admin token")
    user = (x_admin_user or "").strip()
    if not user:
        raise HTTPException(401, "Missing admin user")
    return user


router = APIRouter(prefix="/admin", dependencies=[Depends(require_admin)])

DB = Annotated[Session, Depends(get_session)]
User = Annotated[str, Depends(require_admin)]


def _audit(user: str, action: str, target: object) -> None:
    log.info("admin %s %s %s", user, action, target)


def _lock_items(session: Session, ids: list[int]) -> dict[int, Item]:
    """Lock item rows, then their images (the worker's order, so no deadlock), re-read fresh."""
    ids = sorted(set(ids))
    items = session.scalars(
        select(Item)
        .where(Item.id.in_(ids))
        .order_by(Item.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).all()
    session.scalars(
        select(ItemImage)
        .where(ItemImage.item_id.in_(ids))
        .order_by(ItemImage.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).all()
    for item in items:
        session.expire(item, ["images"])
    return {i.id: i for i in items}


def _lock_item(session: Session, item_id: int) -> Item:
    item = _lock_items(session, [item_id]).get(item_id)
    if item is None:
        raise HTTPException(404, "Item not found")
    return item


def _lock_image(session: Session, image_id: int) -> tuple[Item, ItemImage]:
    """Lock an image's item, then its images."""
    item_id = session.scalar(select(ItemImage.item_id).where(ItemImage.id == image_id))
    if item_id is None:
        raise HTTPException(404, "Image not found")
    item = _lock_items(session, [item_id]).get(item_id)
    image = session.get(ItemImage, image_id)
    if item is None or image is None or image.item_id != item_id:
        raise HTTPException(409, "The image changed meanwhile; reload and try again")
    return item, image


def _commit(session: Session, item: Item, user: str, action: str, target: int | str) -> AdminItemOut:
    out = admin_item_out(item)
    session.commit()
    _audit(user, action, item.id)
    revalidate(target)
    return out


def _queue_now(session: Session, kind: JobKind, target_id: int) -> Job:
    """Enqueue, and pull a queued retry parked for later (e.g. AI downtime) forward to now."""
    job = enqueue(session, kind, target_id)
    now = datetime.now(UTC)
    if job.status == JobStatus.queued and job.run_after > now:
        job.run_after = now
    return job


# --- read ---------------------------------------------------------------------------


@router.get("/items", response_model=list[AdminItemOut])
def list_items(session: DB, status: ItemStatus | None = None, q: str | None = None) -> list[AdminItemOut]:
    stmt = (
        select(Item)
        .options(selectinload(Item.images))
        .order_by(Item.created_at.desc(), Item.id.desc())
    )
    if status is not None:
        stmt = stmt.where(Item.status == status)
    if q and q.strip():
        pattern = "%" + re.sub(r"([%_\\])", r"\\\1", q.strip()) + "%"
        stmt = stmt.where(
            or_(
                Item.name_en.ilike(pattern),
                Item.name_vi.ilike(pattern),
                cast(Item.id, String).ilike(pattern),
            )
        )
    return [admin_item_out(i) for i in session.scalars(stmt)]


@router.get("/items/{item_id}", response_model=AdminItemOut)
def get_item(item_id: int, session: DB) -> AdminItemOut:
    item = session.get(Item, item_id)
    if item is None:
        raise HTTPException(404, "Item not found")
    return admin_item_out(item)


ADMIN_MEDIA_TYPES = {
    "original.jpg": "image/jpeg",
    "cutout.png": "image/png",
    "w480.webp": "image/webp",
    "w960.webp": "image/webp",
    "w1600.webp": "image/webp",
}


@router.get("/media/{image_id}/{name}")
def get_media(image_id: int, name: str, session: DB) -> FileResponse:
    """Any image's files, original included, whatever its status: the owner's preview."""
    media_type = ADMIN_MEDIA_TYPES.get(name)
    path = media_path(image_id, name) if media_type else None  # known names only: no traversal
    if path is None or not path.is_file() or session.get(ItemImage, image_id) is None:
        raise HTTPException(404, "not found")
    return FileResponse(path, media_type=media_type, headers={"Cache-Control": "private, no-cache"})


# --- edit ---------------------------------------------------------------------------


class ItemPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name_en: str = ""
    name_vi: str = ""
    description_en: str = ""
    description_vi: str = ""
    features_en: list[str] = []
    features_vi: list[str] = []
    form: str = ""
    colors: list[str] = []
    motifs: list[str] = []
    featured: bool = False
    sort_order: int = 0


@router.patch("/items/{item_id}", response_model=AdminItemOut)
def patch_item(item_id: int, body: ItemPatch, session: DB, user: User) -> AdminItemOut:
    changes = body.model_dump(exclude_unset=True)
    item = _lock_item(session, item_id)
    try:
        owner_edit(item, changes)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    return _commit(session, item, user, "edit item", item.id)


@router.post("/items/{item_id}/hide", response_model=AdminItemOut)
def hide_item(item_id: int, session: DB, user: User) -> AdminItemOut:
    item = _lock_item(session, item_id)
    item.status = ItemStatus.hidden
    set_owner_hidden(item, True)
    return _commit(session, item, user, "hide item", item.id)


@router.post("/items/{item_id}/unhide", response_model=AdminItemOut)
def unhide_item(item_id: int, session: DB, user: User) -> AdminItemOut:
    item = _lock_item(session, item_id)
    if not any(i.status == ImageStatus.ready and not i.hidden for i in item.images):
        raise HTTPException(
            409, "This item has no ready, visible photo yet, so it can't be shown. "
            "Unhide a photo or wait for processing to finish.",
        )
    item.status = ItemStatus.published
    if item.published_at is None:
        item.published_at = datetime.now(UTC)
    set_owner_hidden(item, False)
    return _commit(session, item, user, "unhide item", item.id)


@router.delete("/items/{item_id}", status_code=204)
def delete_item(item_id: int, session: DB, user: User) -> Response:
    item = _lock_item(session, item_id)
    image_ids = [i.id for i in item.images]
    for asset_id in {i.immich_asset_id for i in item.images if i.immich_asset_id}:
        session.merge(DeletedAsset(immich_asset_id=asset_id))
    session.execute(
        delete(Job).where(
            Job.status == JobStatus.queued,
            or_(
                (Job.kind == JobKind.describe_item) & (Job.target_id == item.id),
                Job.kind.in_([JobKind.process_image, JobKind.cutout_image])
                & Job.target_id.in_(image_ids or [-1]),
            ),
        )
    )
    session.delete(item)
    session.commit()
    _audit(user, "delete item", item_id)
    for image_id in image_ids:
        try:
            shutil.rmtree(image_dir(image_id))
        except FileNotFoundError:
            pass
        except OSError as e:
            log.warning("Could not remove media of image %d: %s", image_id, e)
    revalidate(ALL)
    return Response(status_code=204)


# --- merge / split / order ------------------------------------------------------------


class MergeIn(BaseModel):
    main_id: int
    other_ids: list[int]


@router.post("/items/merge", response_model=AdminItemOut)
def merge_items(body: MergeIn, session: DB, user: User) -> AdminItemOut:
    if not body.other_ids:
        raise HTTPException(400, "Choose at least one item to merge in")
    ids = {body.main_id, *body.other_ids}
    if len(_lock_items(session, list(ids))) != len(ids):
        raise HTTPException(404, "Item not found")
    try:
        main = merge(session, body.main_id, body.other_ids)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    # Merged-in photos must not drop off the site because main was hidden-by-sync/new/failed.
    update_visibility(main)
    if (
        main.status in (ItemStatus.new, ItemStatus.failed)
        and not owner_hidden(main)
        and any(i.status == ImageStatus.ready and not i.hidden for i in main.images)
    ):
        main.status = ItemStatus.published
        if main.published_at is None:
            main.published_at = datetime.now(UTC)
    if not main.name_en:
        # main never got named (its own photo failed first): no nameless charm on the site.
        apply_placeholder(main)
        _queue_now(session, JobKind.describe_item, main.id)
    return _commit(session, main, user, f"merge {sorted(set(body.other_ids))} into item", ALL)


@router.post("/images/{image_id}/split", response_model=AdminItemOut)
def split_image(image_id: int, session: DB, user: User) -> AdminItemOut:
    old, image = _lock_image(session, image_id)
    was_published = old.status == ItemStatus.published
    try:
        new = split(session, image_id)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    if old.status == ItemStatus.hidden:
        # Never let a split reveal a photo of a hidden item; keep the owner's hide too.
        new.status = ItemStatus.hidden
        if owner_hidden(old):
            set_owner_hidden(new, True)
    elif was_published and image.status == ImageStatus.ready and not image.hidden:
        # Show it now under a placeholder name; the queued describe_item renames it.
        new.status = ItemStatus.published
        new.published_at = datetime.now(UTC)
    apply_placeholder(new)
    session.flush()
    session.refresh(old)
    session.refresh(new)
    # Only ever hide here (e.g. the moved photo was old's only visible one, or is itself
    # hidden): a hidden item's state is copied above, never lifted by a split.
    for item in (old, new):
        if item.status != ItemStatus.hidden:
            update_visibility(item)
    return _commit(session, new, user, f"split image {image_id} into item", ALL)


class OrderIn(BaseModel):
    image_ids: list[int]


@router.put("/items/{item_id}/order", response_model=AdminItemOut)
def order_images(item_id: int, body: OrderIn, session: DB, user: User) -> AdminItemOut:
    item = _lock_item(session, item_id)
    try:
        reorder(session, item_id, body.image_ids)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    return _commit(session, item, user, "reorder item", item.id)


# --- images ---------------------------------------------------------------------------


class ImagePatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    alt_en: str = ""
    alt_vi: str = ""
    label_en: str = ""
    label_vi: str = ""
    hidden: bool = False


@router.patch("/images/{image_id}", response_model=AdminItemOut)
def patch_image(image_id: int, body: ImagePatch, session: DB, user: User) -> AdminItemOut:
    changes = body.model_dump(exclude_unset=True)
    hidden = changes.pop("hidden", None)
    item, image = _lock_image(session, image_id)
    # Only photos in the Charms album may be public. The album marker survives an owner hide;
    # a hidden image that is neither marked nor owner-hidden was hidden by sync (older rows).
    if hidden is False and image.hidden and (
        removed_from_album(image) or not owner_hidden(image)
    ):
        raise HTTPException(
            409, "This photo was removed from the Charms album; add it back in Immich to show it"
        )
    try:
        owner_edit_image(image, changes)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    if hidden is not None:
        image.hidden = hidden
        set_owner_hidden(image, hidden)
        session.flush()
        update_visibility(item)
    return _commit(session, item, user, f"edit image {image_id} of item", item.id)


class JobOut(BaseModel):
    job_id: int


@router.post("/items/{item_id}/rerun-ai", response_model=JobOut, status_code=202)
def rerun_ai(item_id: int, session: DB, user: User) -> JobOut:
    if session.get(Item, item_id) is None:
        raise HTTPException(404, "Item not found")
    # describe_item re-describes named items too; apply_ai_description skips owner fields.
    job = _queue_now(session, JobKind.describe_item, item_id)
    out = JobOut(job_id=job.id)
    session.commit()
    _audit(user, "rerun-ai item", item_id)
    return out  # the worker revalidates when the job changes public text


@router.post("/images/{image_id}/rerun-cutout", response_model=JobOut, status_code=202)
def rerun_cutout(image_id: int, session: DB, user: User) -> JobOut:
    image = session.get(ItemImage, image_id)
    if image is None:
        raise HTTPException(404, "Image not found")
    original = media_path(image_id, "original.jpg")
    if original is not None and original.exists():
        kind = JobKind.cutout_image
    elif image.immich_asset_id:
        # No saved original (e.g. the download failed for good): fetch it from Immich again.
        kind = JobKind.process_image
    else:
        raise HTTPException(409, "This photo has no saved original yet; wait for it to download")
    job = _queue_now(session, kind, image_id)
    out = JobOut(job_id=job.id)
    session.commit()
    _audit(user, "rerun-cutout image" if kind == JobKind.cutout_image else "redownload image", image_id)
    return out


# --- translate --------------------------------------------------------------------------


TRANSLATABLE = ("name", "description", "features")
LANGUAGES = {"en": "English", "vi": "Vietnamese"}


class TranslateIn(BaseModel):
    field: str
    from_: str = Field(alias="from")


def _strip_fences(text: str) -> str:
    m = re.match(r"^```(?:json)?\s*([\s\S]*?)\s*```$", text.strip())
    return m.group(1) if m else text.strip()


async def _translate(field: str, src: str, dst: str, value: str | list[str]) -> str | list[str]:
    """Translate one field's value; raises AssistError, or ValueError on an unusable reply."""
    system = (
        f"You translate product text for a small handmade charm shop from {LANGUAGES[src]} "
        f"to {LANGUAGES[dst]}. Translate faithfully: keep the meaning, add nothing, leave "
        "nothing out. Reply with only the translation."
    )
    lines = isinstance(value, list)
    if lines:
        system += (
            ' The input is a JSON object {"lines": [...]}. Reply with only a JSON object '
            '{"lines": [...]} holding each line translated, in the same order and count.'
        )
        content = json.dumps({"lines": value}, ensure_ascii=False)
    else:
        content = value
    reply = await chat(
        [{"role": "system", "content": system}, {"role": "user", "content": content}],
        json=lines,
        max_tokens=1200,
        temperature=0.2,
    )
    if lines:
        try:
            data = json.loads(_strip_fences(reply))
        except ValueError as e:
            raise ValueError("The model did not reply with JSON") from e
        out = data.get("lines") if isinstance(data, dict) else data
        if (
            not isinstance(out, list)
            or len(out) != len(value)
            or not all(isinstance(s, str) and s.strip() for s in out)
        ):
            raise ValueError("The model did not return one translation per line")
        return [s.strip() for s in out]
    text = reply.strip()
    if not text:
        raise ValueError("The model returned an empty translation")
    if field == "name" and len(text) > NAME_MAX:
        raise ValueError("The translated name is too long")
    return text


@router.post("/items/{item_id}/translate", response_model=AdminItemOut)
def translate(item_id: int, body: TranslateIn, session: DB, user: User) -> AdminItemOut:
    if body.field not in TRANSLATABLE:
        raise HTTPException(400, f"field must be one of {', '.join(TRANSLATABLE)}")
    if body.from_ not in LANGUAGES:
        raise HTTPException(400, 'from must be "en" or "vi"')
    src = body.from_
    dst = "vi" if src == "en" else "en"
    item = session.get(Item, item_id)
    if item is None:
        raise HTTPException(404, "Item not found")
    if read_config() is None:
        raise HTTPException(503, "AI is not configured")
    value = getattr(item, f"{body.field}_{src}")
    if isinstance(value, list):
        value = [s for s in value if s and s.strip()]
    if not value:
        raise HTTPException(400, "Nothing to translate: that field is empty")
    session.commit()  # end the read transaction: hold nothing open during the slow AI call
    try:
        # Sync route: runs in a worker thread with no event loop of its own.
        translated = asyncio.run(_translate(body.field, src, dst, value))
    except AssistError as e:
        log.warning("Translate failed (%s): %s", e.code, e)
        raise HTTPException(502, f"AI translation failed: {e}") from e
    except ValueError as e:
        raise HTTPException(502, f"AI translation failed: {e}") from e
    item = _lock_item(session, item_id)
    apply_translation(item, f"{body.field}_{dst}", translated)
    return _commit(session, item, user, f"translate {body.field} {src}->{dst} item", item.id)


IMAGE_TRANSLATABLE = ("alt",)


@router.post("/images/{image_id}/translate", response_model=AdminItemOut)
def translate_image(image_id: int, body: TranslateIn, session: DB, user: User) -> AdminItemOut:
    """Like item translate, for a photo's alt text: the other language becomes AI-written."""
    if body.field not in IMAGE_TRANSLATABLE:
        raise HTTPException(400, f"field must be one of {', '.join(IMAGE_TRANSLATABLE)}")
    if body.from_ not in LANGUAGES:
        raise HTTPException(400, 'from must be "en" or "vi"')
    src = body.from_
    dst = "vi" if src == "en" else "en"
    image = session.get(ItemImage, image_id)
    if image is None:
        raise HTTPException(404, "Image not found")
    if read_config() is None:
        raise HTTPException(503, "AI is not configured")
    value = (getattr(image, f"{body.field}_{src}") or "").strip()
    if not value:
        raise HTTPException(400, "Nothing to translate: that field is empty")
    session.commit()  # hold nothing open during the slow AI call
    try:
        translated = asyncio.run(_translate(body.field, src, dst, value))
    except AssistError as e:
        log.warning("Translate failed (%s): %s", e.code, e)
        raise HTTPException(502, f"AI translation failed: {e}") from e
    except ValueError as e:
        raise HTTPException(502, f"AI translation failed: {e}") from e
    item, image = _lock_image(session, image_id)
    apply_translation(image, f"{body.field}_{dst}", translated)
    return _commit(
        session, item, user, f"translate image {image_id} {body.field} {src}->{dst} of item", item.id
    )


# --- status / sync ----------------------------------------------------------------------


class QueueOut(BaseModel):
    queued: int = 0
    running: int = 0
    failed: int = 0


class RecentError(BaseModel):
    source: str  # "job" | "image" | "item"
    kind: str | None = None
    target_id: int
    item_id: int | None = None
    error: str | None = None
    attempts: int | None = None


class StatusOut(BaseModel):
    last_checked_at: datetime | None = None
    last_new_item_at: datetime | None = None
    last_error: str | None = None
    queue: QueueOut
    ai_enabled: bool
    vision_enabled: bool
    recent_errors: list[RecentError] = []
    poll_seconds: int
    # No Immich check for over 2 poll intervals: the worker is probably not running.
    worker_stale: bool = False


STALE_MESSAGE = "Running for over 30 minutes: the worker may have stopped"


def _failed_job_still_matters():
    """Failed jobs worth showing: the target still exists and no later run of the same job
    (kind + target) has finished since."""
    later = aliased(Job)
    image_jobs = (JobKind.process_image, JobKind.cutout_image)
    return and_(
        Job.status == JobStatus.failed,
        ~exists().where(
            later.kind == Job.kind,
            later.target_id == Job.target_id,
            later.status == JobStatus.done,
            later.id > Job.id,
        ),
        or_(
            and_(Job.kind.in_(image_jobs), exists().where(ItemImage.id == Job.target_id)),
            and_(Job.kind == JobKind.describe_item, exists().where(Item.id == Job.target_id)),
        ),
    )


@router.get("/status", response_model=StatusOut)
def status(session: DB) -> StatusOut:
    state = session.get(SyncState, 1)
    counts = dict(session.execute(select(Job.status, func.count()).group_by(Job.status)).all())
    still_failed = _failed_job_still_matters()
    queue = QueueOut(
        queued=counts.get(JobStatus.queued, 0),
        running=counts.get(JobStatus.running, 0),
        failed=session.scalar(select(func.count()).select_from(Job).where(still_failed)) or 0,
    )
    config = read_config()

    errors: list[RecentError] = []
    for job in session.scalars(
        select(Job).where(still_failed).order_by(Job.id.desc()).limit(RECENT_ERRORS)
    ):
        errors.append(RecentError(source="job", kind=job.kind, target_id=job.target_id,
                                  error=job.last_error, attempts=job.attempts))
    stale_before = datetime.now(UTC) - STALE_AFTER
    for job in session.scalars(
        select(Job)
        .where(Job.status == JobStatus.running, or_(Job.locked_at.is_(None), Job.locked_at < stale_before))
        .order_by(Job.id.desc())
        .limit(RECENT_ERRORS)
    ):
        errors.append(RecentError(source="job", kind=job.kind, target_id=job.target_id,
                                  error=STALE_MESSAGE, attempts=job.attempts))
    # Postponed retries (e.g. llama-swap down): still queued, but with the last failure noted.
    for job in session.scalars(
        select(Job)
        .where(Job.status == JobStatus.queued, Job.last_error.is_not(None))
        .order_by(Job.id.desc())
        .limit(RECENT_ERRORS)
    ):
        errors.append(RecentError(source="job", kind=job.kind, target_id=job.target_id,
                                  error=f"Retrying: {job.last_error}", attempts=job.attempts))
    for image in session.scalars(
        select(ItemImage)
        .where(ItemImage.status == ImageStatus.failed)
        .order_by(ItemImage.id.desc())
        .limit(RECENT_ERRORS)
    ):
        errors.append(RecentError(source="image", target_id=image.id, item_id=image.item_id,
                                  error=image.error))
    for item in session.scalars(
        select(Item).where(Item.status == ItemStatus.failed).order_by(Item.id.desc()).limit(RECENT_ERRORS)
    ):
        errors.append(RecentError(source="item", target_id=item.id, item_id=item.id, error=item.error))

    poll_seconds = get_settings().immich_poll_seconds
    last_checked = state.last_checked_at if state else None
    worker_stale = last_checked is not None and (
        datetime.now(UTC) - last_checked > timedelta(seconds=2 * poll_seconds)
    )
    return StatusOut(
        poll_seconds=poll_seconds,
        worker_stale=worker_stale,
        last_checked_at=last_checked,
        last_new_item_at=state.last_new_item_at if state else None,
        last_error=state.last_error if state else None,
        queue=queue,
        ai_enabled=config is not None,
        vision_enabled=config is not None and config.vision_model is not None,
        recent_errors=errors,
    )


@router.post("/sync-now", status_code=202)
def sync_now(session: DB, user: User) -> dict[str, bool]:
    state = session.get(SyncState, 1, with_for_update=True)
    if state is None:
        state = SyncState(id=1)
        session.add(state)
    state.sync_requested = True
    session.commit()
    _audit(user, "sync-now", "album")
    return {"sync_requested": True}
