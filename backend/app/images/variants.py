import base64
import io

from PIL import Image

WIDTHS = {"w480": 480, "w960": 960, "w1600": 1600}
BLUR_WIDTH = 16


def _webp(img: Image.Image, width: int, **opts) -> bytes:
    height = max(1, round(img.height * width / img.width))
    buf = io.BytesIO()
    img.resize((width, height), Image.LANCZOS).save(buf, "WEBP", **opts)
    return buf.getvalue()


def make_variants(cutout: Image.Image) -> dict[str, bytes | str]:
    rgba = cutout.convert("RGBA")
    out: dict[str, bytes | str] = {
        key: _webp(rgba, width, quality=82) for key, width in WIDTHS.items()
    }
    blur = _webp(rgba, BLUR_WIDTH, quality=60)
    out["blur"] = "data:image/webp;base64," + base64.b64encode(blur).decode()
    return out
