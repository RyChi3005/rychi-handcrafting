"""Public read-only API for the client (internal network only; no auth)."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db import get_session
from app.images.storage import media_path
from app.items import public_status, resolve_ref
from app.models import ImageStatus, Item, ItemImage, ItemStatus
from app.schemas import ItemOut, item_out

router = APIRouter()

MEDIA_TYPES = {
    "w480.webp": "image/webp",
    "w960.webp": "image/webp",
    "w1600.webp": "image/webp",
    "cutout.png": "image/png",
}
# A day: media URLs carry ?v=, but a hidden photo or re-run cutout must not stay cached for a year.
CACHE_CONTROL = "public, max-age=86400"


class ItemDetail(BaseModel):
    item: ItemOut
    canonical_ref: str


@router.get("/public/items", response_model=list[ItemOut])
def list_items(
    session: Annotated[Session, Depends(get_session)],
    form: str | None = None,
    color: Annotated[list[str] | None, Query()] = None,
    motif: Annotated[list[str] | None, Query()] = None,
) -> list[ItemOut]:
    stmt = (
        select(Item)
        .where(Item.status == ItemStatus.published)
        .options(selectinload(Item.images))
        .order_by(Item.featured.desc(), Item.sort_order, Item.published_at.desc().nulls_last(), Item.id)
    )
    if form:
        stmt = stmt.where(Item.form == form)
    if color:
        stmt = stmt.where(Item.colors.contains(color))
    if motif:
        stmt = stmt.where(Item.motifs.contains(motif))
    return [item_out(i) for i in session.scalars(stmt) if public_status(i)]


@router.get("/public/items/{ref}", response_model=ItemDetail)
def get_item(ref: str, session: Annotated[Session, Depends(get_session)]) -> ItemDetail:
    item, _canonical = resolve_ref(session, ref)
    if item is None or not public_status(item):
        raise HTTPException(404, "not found")
    return ItemDetail(item=item_out(item), canonical_ref=f"{item.id}-{item.slug or ''}")


@router.get("/media/{image_id}/{name}")
def get_media(image_id: int, name: str, session: Annotated[Session, Depends(get_session)]) -> FileResponse:
    media_type = MEDIA_TYPES.get(name)  # original.jpg is deliberately not public
    path = media_path(image_id, name) if media_type else None
    if path is None or not path.is_file():
        raise HTTPException(404, "not found")
    image = session.get(ItemImage, image_id)
    if (
        image is None
        or image.hidden
        or image.status != ImageStatus.ready
        or not public_status(image.item)
    ):
        raise HTTPException(404, "not found")
    return FileResponse(path, media_type=media_type, headers={"Cache-Control": CACHE_CONTROL})
