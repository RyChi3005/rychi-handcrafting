from pydantic import BaseModel

from app.images.storage import media_path
from app.models import Item, ItemImage, ItemStatus, ImageStatus


class Localized(BaseModel):
    en: str = ""
    vi: str = ""


class Features(BaseModel):
    en: list[str] = []
    vi: list[str] = []


class ImageSrc(BaseModel):
    w480: str
    w960: str
    w1600: str
    cutout: str


class ImageOut(BaseModel):
    id: int
    width: int | None = None
    height: int | None = None
    alt: Localized
    label: Localized | None = None
    blur: str | None = None
    src: ImageSrc


class ItemOut(BaseModel):
    id: int
    slug: str
    ref: str
    name: Localized
    description: Localized
    features: Features
    form: str | None = None
    colors: list[str] = []
    motifs: list[str] = []
    featured: bool = False
    images: list[ImageOut] = []


class AdminImageOut(ImageOut):
    status: ImageStatus
    hidden: bool = False
    position: int = 0
    error: str | None = None
    provenance: dict[str, str] = {}


class AdminItemOut(ItemOut):
    status: ItemStatus
    provenance: dict[str, str] = {}
    error: str | None = None
    sort_order: int = 0
    images: list[AdminImageOut] = []  # type: ignore[assignment]


def _cache_version(image: ItemImage) -> int:
    """mtime of the cutout: re-running a cutout rewrites the same names, so URLs must change."""
    path = media_path(image.id, "cutout.png")
    try:
        return int(path.stat().st_mtime) if path is not None else 0
    except OSError:
        return 0


def _image_fields(image: ItemImage, media_base: str) -> dict:
    base = f"{media_base}/{image.id}"
    v = f"?v={_cache_version(image)}"
    label = None
    if image.label_en or image.label_vi:
        label = Localized(en=image.label_en or "", vi=image.label_vi or "")
    return dict(
        id=image.id,
        width=image.width,
        height=image.height,
        alt=Localized(en=image.alt_en or "", vi=image.alt_vi or ""),
        label=label,
        blur=image.blur,
        src=ImageSrc(
            w480=f"{base}/w480.webp{v}",
            w960=f"{base}/w960.webp{v}",
            w1600=f"{base}/w1600.webp{v}",
            cutout=f"{base}/cutout.png{v}",
        ),
    )


def _item_fields(item: Item) -> dict:
    slug = item.slug or ""
    return dict(
        id=item.id,
        slug=slug,
        ref=f"{item.id}-{slug}",
        name=Localized(en=item.name_en or "", vi=item.name_vi or ""),
        description=Localized(en=item.description_en or "", vi=item.description_vi or ""),
        features=Features(en=list(item.features_en or []), vi=list(item.features_vi or [])),
        form=item.form,
        colors=list(item.colors or []),
        motifs=list(item.motifs or []),
        featured=bool(item.featured),
    )


def image_out(image: ItemImage, media_base: str = "/media") -> ImageOut:
    return ImageOut(**_image_fields(image, media_base))


def item_out(item: Item, media_base: str = "/media") -> ItemOut:
    """Public view: hidden and non-ready images are left out."""
    images = [
        image_out(i, media_base)
        for i in item.images
        if i.status == ImageStatus.ready and not i.hidden
    ]
    return ItemOut(**_item_fields(item), images=images)


def admin_item_out(item: Item, media_base: str = "/media") -> AdminItemOut:
    images = [
        AdminImageOut(
            **_image_fields(i, media_base),
            status=i.status,
            hidden=i.hidden,
            position=i.position,
            error=i.error,
            provenance=dict(i.provenance or {}),
        )
        for i in item.images
    ]
    return AdminItemOut(
        **_item_fields(item),
        status=item.status,
        provenance=dict(item.provenance or {}),
        error=item.error,
        sort_order=item.sort_order or 0,
        images=images,
    )
