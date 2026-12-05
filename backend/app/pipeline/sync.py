import logging
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.immich import AssetRef, Immich, ImmichError
from app.jobs import enqueue
from app.items import owner_hidden, removed_from_album, set_removed_from_album, update_visibility
from app.models import DeletedAsset, ImageStatus, Item, ItemImage, ItemStatus, JobKind, SyncState

log = logging.getLogger(__name__)


@dataclass
class SyncResult:
    new: int = 0
    hidden: int = 0
    unhidden: int = 0


def immich_from_settings() -> Immich | None:
    s = get_settings()
    if not s.immich_url or not s.immich_api_key:
        return None
    return Immich(s.immich_url, s.immich_api_key)


def _add_asset(session: Session, asset: AssetRef) -> bool:
    """Create item + image + job for an unseen asset. False if another writer got there first
    or the owner deleted it."""
    if session.get(DeletedAsset, asset.id) is not None:
        return False
    try:
        with session.begin_nested():
            item = Item(status=ItemStatus.new)
            session.add(item)
            session.flush()
            image = ItemImage(
                item_id=item.id,
                position=0,
                immich_asset_id=asset.id,
                source_checksum=asset.checksum,
                taken_at=asset.taken_at,
                status=ImageStatus.new,
            )
            session.add(image)
            session.flush()
            enqueue(session, JobKind.process_image, image.id)
    except IntegrityError:
        return False
    return True


def _reconcile(session: Session, present: dict[str, AssetRef]) -> tuple[int, int, int]:
    """Add unseen assets; hide/unhide images by album membership. Returns (new, hidden, unhidden)."""
    existing = {
        i.immich_asset_id: i
        for i in session.scalars(select(ItemImage).where(ItemImage.immich_asset_id.is_not(None)))
    }
    deleted = set(
        session.scalars(
            select(DeletedAsset.immich_asset_id).where(DeletedAsset.immich_asset_id.in_(present))
        )
    )
    new = sum(
        1
        for aid, a in present.items()
        if aid not in existing and aid not in deleted and _add_asset(session, a)
    )

    hidden = unhidden = 0
    touched: dict[int, Item] = {}
    for aid, image in existing.items():
        if aid in present and removed_from_album(image):
            set_removed_from_album(image, False)
        elif aid not in present and not removed_from_album(image):
            set_removed_from_album(image, True)  # survives an owner hide/unhide meanwhile
        if aid not in present and not image.hidden:
            image.hidden = True
            hidden += 1
            touched[image.item_id] = image.item
        elif aid in present and image.hidden and not owner_hidden(image):
            image.hidden = False
            unhidden += 1
            touched[image.item_id] = image.item
    session.flush()

    for item in touched.values():
        session.refresh(item)
        update_visibility(item)
    session.flush()
    return new, hidden, unhidden


def sync_once(session: Session, immich: Immich | None) -> SyncResult:
    """Mirror the owner's Immich album into items. Never raises on Immich problems."""
    state = session.get(SyncState, 1)
    if state is None:
        state = SyncState(id=1)
        session.add(state)
    now = datetime.now(UTC)
    state.last_checked_at = now
    state.sync_requested = False
    result = SyncResult()

    if immich is None:
        state.last_error = "Immich is not configured"
        session.flush()
        return result

    try:
        album_name = get_settings().immich_album
        album_id = immich.find_album(album_name)
        if album_id is None:
            raise ImmichError(f"Immich album {album_name!r} was not found")
        present = {a.id: a for a in immich.album_image_assets(album_id)}
    except ImmichError as e:
        state.last_error = str(e)
        session.flush()
        return result
    except Exception as e:  # last resort: never let the worker die
        log.exception("Unexpected error while reading Immich")
        state.last_error = f"{type(e).__name__}: {e}"
        session.flush()
        return result

    try:
        with session.begin_nested():
            result.new, result.hidden, result.unhidden = _reconcile(session, present)
    except Exception as e:  # last resort: never let the worker die
        log.exception("Unexpected error while syncing album")
        state.last_error = f"{type(e).__name__}: {e}"
        session.flush()
        return SyncResult()
    state.last_error = None
    if result.new:
        state.last_new_item_at = now
    session.flush()
    return result
