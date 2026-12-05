"""One-time import of the hand-written client catalog (backend/seed) into the database.

Run with `python -m app.seed`. Does nothing once seed photos exist (images with no Immich
asset); photos the worker already imported from the Immich album don't block it.
"""

import io
import json
from datetime import UTC, datetime
from pathlib import Path

from PIL import Image
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.images.cutout import load_photo
from app.images.storage import save_bytes
from app.images.variants import make_variants
from app.items import IMAGE_FIELDS, ITEM_FIELDS, OWNER, slugify
from app.models import ImageStatus, Item, ItemImage, ItemStatus, SlugHistory

DEFAULT_SEED_DIR = Path(__file__).resolve().parent.parent / "seed"
JPEG_QUALITY = 90


def _save_image_files(image_id: int, original: Path, cutout: Path) -> tuple[str, tuple[int, int]]:
    """Write original.jpg, cutout.png and the WebP variants; returns (blur, cutout size)."""
    buf = io.BytesIO()
    load_photo(original.read_bytes()).save(buf, "JPEG", quality=JPEG_QUALITY)
    save_bytes(image_id, "original.jpg", buf.getvalue())
    save_bytes(image_id, "cutout.png", cutout.read_bytes())
    with Image.open(cutout) as img:
        size = img.size
        variants = make_variants(img)
    for key in ("w480", "w960", "w1600"):
        save_bytes(image_id, f"{key}.webp", variants[key])
    return variants["blur"], size


def seed(session: Session, seed_dir: Path = DEFAULT_SEED_DIR) -> int:
    """Create the seed items (published, owner provenance). Returns the number created."""
    seeded = select(ItemImage.id).where(ItemImage.immich_asset_id.is_(None)).limit(1)
    if session.scalar(seeded) is not None:
        return 0
    charms = json.loads((seed_dir / "charms.json").read_text())
    now = datetime.now(UTC)
    for order, c in enumerate(charms):
        item = Item(
            slug=slugify(c["name"]["en"]),
            status=ItemStatus.published,
            published_at=now,
            name_en=c["name"]["en"],
            name_vi=c["name"]["vi"],
            description_en=c["summary"]["en"],
            description_vi=c["summary"]["vi"],
            features_en=[s["en"] for s in c["seen"]],
            features_vi=[s["vi"] for s in c["seen"]],
            form=c["form"],
            colors=list(c["colors"]),
            motifs=list(c["motifs"]),
            provenance={f: OWNER for f in ITEM_FIELDS},
            featured=bool(c.get("featured")),
            sort_order=order,
        )
        session.add(item)
        legacy = c.get("legacy_slug")
        if legacy and legacy != item.slug:
            # The old site linked /collections/<slug> without an id: keep those links working.
            session.flush()  # assigns item.id
            session.add(SlugHistory(item_id=item.id, slug=legacy))
        for pos, spec in enumerate(c["images"]):
            image = ItemImage(
                position=pos,
                alt_en=spec["alt"]["en"],
                alt_vi=spec["alt"]["vi"],
                label_en=spec["label"]["en"],
                label_vi=spec["label"]["vi"],
                provenance={f: OWNER for f in IMAGE_FIELDS},
                status=ImageStatus.processing,
            )
            item.images.append(image)
            session.flush()  # assigns image.id for the media folder
            blur, (width, height) = _save_image_files(
                image.id, seed_dir / "images" / spec["file"], seed_dir / "images" / spec["cutout"]
            )
            image.original_path = f"{image.id}/original.jpg"
            image.cutout_path = f"{image.id}/cutout.png"
            image.blur = blur
            image.width, image.height = width, height
            image.status = ImageStatus.ready
    session.flush()
    return len(charms)


def main() -> None:
    from app.db import SessionLocal

    with SessionLocal() as session:
        created = seed(session)
        session.commit()
        images = session.scalar(select(func.count()).select_from(ItemImage))
    if created:
        print(f"Seeded {created} items with {images} images.")
    else:
        print("Seed skipped: the seed photos are already imported.")


if __name__ == "__main__":
    main()
