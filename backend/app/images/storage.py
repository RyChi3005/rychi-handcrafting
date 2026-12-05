from pathlib import Path

from app.config import get_settings

ALLOWED_NAMES = frozenset({"original.jpg", "cutout.png", "w480.webp", "w960.webp", "w1600.webp"})


def _valid_id(image_id) -> bool:
    return isinstance(image_id, int) and not isinstance(image_id, bool) and image_id > 0


def image_dir(image_id: int) -> Path:
    return get_settings().media_dir / str(image_id)


def save_bytes(image_id: int, name: str, data: bytes) -> Path:
    path = media_path(image_id, name)
    if path is None:
        raise ValueError(f"invalid media target: {image_id!r}/{name!r}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def media_path(image_id: int, name: str) -> Path | None:
    if not _valid_id(image_id) or name not in ALLOWED_NAMES:
        return None
    return image_dir(image_id) / name
