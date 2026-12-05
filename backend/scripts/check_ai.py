"""Checks the llama-swap connector: `python scripts/check_ai.py` (from backend/).

Reads LLAMA_SWAP_* from the environment / backend/.env, lists models, asks the
text model for a tiny email and, if configured, asks the vision model about a
64x64 test image.
"""

import asyncio
import io
import sys
import time
from pathlib import Path

import httpx
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.ai.llama_swap import AssistError, _headers, chat, read_config  # noqa: E402


def make_test_png() -> bytes:
    img = Image.new("RGB", (64, 64), (230, 60, 60))
    for x in range(16, 48):
        for y in range(16, 48):
            img.putpixel((x, y), (40, 90, 220))
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


async def main() -> int:
    config = read_config()
    if config is None:
        print("✖ LLAMA_SWAP_URL is not set. Set it in backend/.env or the environment.")
        return 1
    try:
        async with httpx.AsyncClient() as client:
            res = await client.get(f"{config.base}/models", headers=_headers(config), timeout=10)
        if res.status_code >= 400:
            raise RuntimeError(f"GET {config.base}/models → {res.status_code}")
        ids = [m.get("id") for m in res.json().get("data", [])]
        print(f"✔ Reached {config.base}. Models: {', '.join(ids) or '(none)'}")
        model = config.model or (ids[0] if ids else None)
        if not model:
            raise RuntimeError("No model listed; set LLAMA_SWAP_MODEL.")
        if config.model and config.model not in ids:
            print(f"! {config.model} is not in the list above.")

        print(f"… Asking {model} for a test email (first call may load the model)")
        started = time.monotonic()
        text = await chat(
            [
                {"role": "system", "content": "Write a two-sentence email body to RyChi, a charm maker. No subject line."},
                {"role": "user", "content": "Design: Mint bear\nQuantity: 2"},
            ],
            max_tokens=120,
            model=model,
        )
        print(f"✔ Reply in {time.monotonic() - started:.1f}s:\n\n{text}\n")

        if config.vision_model:
            print(f"… Asking vision model {config.vision_model} about a 64x64 test image")
            started = time.monotonic()
            text = await chat(
                [{"role": "user", "content": "Describe this image in one short sentence."}],
                max_tokens=80,
                images=[make_test_png()],
            )
            print(f"✔ Vision reply in {time.monotonic() - started:.1f}s: {text}\n")
        else:
            print("- LLAMA_SWAP_VISION_MODEL is not set; skipping the vision check.")
        print("The AI helper is ready.")
        return 0
    except (AssistError, RuntimeError, httpx.HTTPError) as e:
        print(f"✖ {e}")
        return 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
