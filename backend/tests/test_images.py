import base64
import io
import os
from pathlib import Path

import numpy as np
import pillow_heif
import pytest
from PIL import Image

from app.config import get_settings
from app.images import storage
from app.images.cutout import Cutter, load_photo
from app.images.variants import make_variants


def _jpeg_bytes(size, orientation=None):
    img = Image.new("RGB", size, (200, 120, 90))
    buf = io.BytesIO()
    exif = Image.Exif()
    if orientation:
        exif[0x0112] = orientation
    img.save(buf, "JPEG", exif=exif)
    return buf.getvalue()


def test_load_photo_heic():
    pillow_heif.register_heif_opener()
    buf = io.BytesIO()
    Image.new("RGB", (4000, 3000), (10, 200, 30)).save(buf, "HEIF")
    img = load_photo(buf.getvalue())
    assert img.mode == "RGB"
    assert img.size == (3000, 2250)


def test_load_photo_respects_exif_rotation():
    img = load_photo(_jpeg_bytes((400, 200), orientation=6))
    assert img.size == (200, 400)


def test_load_photo_downscales_before_transpose_and_convert(monkeypatch):
    from app.images import cutout

    seen = []
    real = cutout.ImageOps.exif_transpose

    def spy(img, *a, **k):
        seen.append(img.size)
        return real(img, *a, **k)

    monkeypatch.setattr(cutout.ImageOps, "exif_transpose", spy)
    buf = io.BytesIO()
    Image.new("P", (6000, 4000)).save(buf, "PNG")
    img = load_photo(buf.getvalue(), max_edge=1000)
    assert seen and max(seen[0]) <= 1000
    assert img.mode == "RGB" and img.size == (1000, 667)


def test_cut_keeps_framing_and_zeroes_empty_rgb():
    def fake_mask(img):
        a = np.zeros((img.height, img.width), np.uint8)
        a[:, : img.width // 2] = 255
        return Image.fromarray(a, "L")

    photo = Image.new("RGB", (2400, 1200), (180, 90, 140))
    out = Cutter(mask_fn=fake_mask).cut(photo)
    assert out.mode == "RGBA"
    assert out.size == (1800, 900)
    arr = np.asarray(out)
    right = arr[:, 1800 // 2 + 20 :]
    assert (right[..., 3] == 0).all()
    assert (right[..., :3] == 0).all()
    assert (arr[:, :800, 3] == 255).all()


def test_variants_widths():
    cut = Image.new("RGBA", (1800, 900), (200, 100, 50, 255))
    cut.paste((0, 0, 0, 0), (0, 0, 900, 900))  # half transparent: alpha must survive
    v = make_variants(cut)
    assert set(v) == {"w480", "w960", "w1600", "blur"}
    for key, width in (("w480", 480), ("w960", 960), ("w1600", 1600)):
        im = Image.open(io.BytesIO(v[key]))
        assert im.format == "WEBP" and im.width == width
        assert im.mode == "RGBA"
        assert im.getpixel((2, 2))[3] == 0 and im.getpixel((im.width - 3, 2))[3] == 255
    assert v["blur"].startswith("data:image/webp;base64,")
    blur = Image.open(io.BytesIO(base64.b64decode(v["blur"].split(",", 1)[1])))
    assert blur.width == 16


def test_media_path_rejects_traversal(tmp_path, monkeypatch):
    monkeypatch.setenv("MEDIA_DIR", str(tmp_path))
    get_settings.cache_clear()
    try:
        assert storage.media_path(1, "../x") is None
        assert storage.media_path(1, "secret.txt") is None
        assert storage.media_path(0, "cutout.png") is None
        assert storage.media_path(-3, "cutout.png") is None
        assert storage.media_path("1", "cutout.png") is None
        assert storage.media_path(True, "cutout.png") is None
        assert storage.media_path(1, "cutout.png") == tmp_path / "1" / "cutout.png"
    finally:
        get_settings.cache_clear()


def test_save_bytes_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setenv("MEDIA_DIR", str(tmp_path))
    get_settings.cache_clear()
    try:
        storage.save_bytes(7, "w480.webp", b"abc")
        assert storage.image_dir(7) == tmp_path / "7"
        assert (tmp_path / "7" / "w480.webp").read_bytes() == b"abc"
        with pytest.raises(ValueError):
            storage.save_bytes(7, "../evil", b"x")
    finally:
        get_settings.cache_clear()


SLOW_PHOTO = Path(__file__).resolve().parents[1] / "seed" / "images" / "20261022_212425.jpg"


@pytest.mark.slow
@pytest.mark.skipif(os.environ.get("RUN_SLOW") != "1", reason="set RUN_SLOW=1 (downloads BiRefNet model)")
@pytest.mark.skipif(not SLOW_PHOTO.exists(), reason="sample photo missing")
def test_birefnet_end_to_end():
    out = Cutter().cut(load_photo(SLOW_PHOTO.read_bytes()))
    assert out.mode == "RGBA" and max(out.size) == 1800
    alpha = np.asarray(out)[..., 3]
    assert alpha.min() == 0 and alpha.max() == 255
