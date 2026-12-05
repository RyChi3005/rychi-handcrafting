"""
Background removal for product photos with BiRefNet (via rembg).

Output is transparent, same framing as the photo (not cropped, so catalog `crop`
values still line up), longest edge 1800px. Soft edge pixels get the background
colour un-mixed out of them, so no pale paper / green velvet fringe shows on
the dark site.
"""
import io
import os
from collections.abc import Callable

import numpy as np
import pillow_heif
from PIL import Image, ImageOps
from scipy import ndimage as ndi

from app.config import get_settings

MAX_EDGE = 1800
MODEL = "birefnet-general"

MaskFn = Callable[[Image.Image], Image.Image]


def load_photo(data: bytes, max_edge: int = 3000) -> Image.Image:
    pillow_heif.register_heif_opener()
    img = Image.open(io.BytesIO(data))
    # Downscale first (thumbnail uses draft for JPEG), so the transpose and RGB
    # conversion below only ever copy a small image. EXIF info survives thumbnail.
    img.thumbnail((max_edge, max_edge), Image.LANCZOS)
    return ImageOps.exif_transpose(img).convert("RGB")


def plate(img, known):
    """Smooth estimate of the background colour everywhere, from known-background pixels."""
    out = np.zeros_like(img)
    filled = np.zeros(known.shape, bool)
    w = known.astype(np.float32)
    for sigma in (6, 20, 60, 180):
        den = ndi.gaussian_filter(w, sigma)
        num = np.stack([ndi.gaussian_filter(img[..., c] * w, sigma) for c in range(3)], -1)
        ok = (den > 0.02) & ~filled
        out[ok] = num[ok] / den[ok, None]
        filled |= ok
    out[~filled] = img[known].mean(0) if known.any() else 0.5
    return out


class Cutter:
    def __init__(self, mask_fn: MaskFn | None = None):
        self._mask_fn = mask_fn
        self._session = None

    def _birefnet_mask(self, photo: Image.Image) -> Image.Image:
        from rembg import new_session, remove  # heavy import, only when really cutting

        if self._session is None:
            os.environ["U2NET_HOME"] = str(get_settings().models_dir)
            self._session = new_session(MODEL)
        return remove(photo, session=self._session, only_mask=True)

    def cut(self, photo: Image.Image) -> Image.Image:
        photo = ImageOps.exif_transpose(photo).convert("RGB")
        mask = (self._mask_fn or self._birefnet_mask)(photo)
        scale = MAX_EDGE / max(photo.size)
        if scale < 1:
            size = (round(photo.width * scale), round(photo.height * scale))
            photo, mask = photo.resize(size, Image.LANCZOS), mask.resize(size, Image.LANCZOS)

        C = np.asarray(photo, np.float32) / 255
        A = np.asarray(mask, np.float32) / 255
        A[A < 0.03] = 0
        B = plate(C, ndi.binary_erosion(A < 0.02, iterations=6))
        a = np.maximum(A, 0.2)[..., None]
        F = np.clip(np.where(A[..., None] < 0.999, (C - (1 - a) * B) / a, C), 0, 1)
        F[A == 0] = 0  # empty pixels carry no colour, so the PNG compresses well

        rgba = (np.dstack([F, A]) * 255).round().astype(np.uint8)
        return Image.fromarray(rgba, "RGBA")
