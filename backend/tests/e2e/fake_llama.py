"""A tiny stand-in for llama-swap, for the end-to-end smoke test (not collected by pytest).

Answers every chat completion with a valid charm description (the JSON that
app/ai/describe.py expects), numbered so each new charm gets its own name.

    python tests/e2e/fake_llama.py [--port 8081]

Then point the backend at it: LLAMA_SWAP_URL=http://127.0.0.1:8081
(LLAMA_SWAP_VISION_MODEL=fake-vision, or leave the model unset: /v1/models lists it).
"""

import argparse
import itertools
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

MODEL = "fake-vision"
_counter = itertools.count(1)


def description(n: int) -> dict:
    return {
        "name_en": f"Smoke lilac charm {n}",
        "name_vi": f"Charm tím khói {n}",
        "description_en": "A lilac charm photographed on a plain background.",
        "description_vi": "Một chiếc charm màu tím chụp trên nền trơn.",
        "features_en": ["Lilac beads", "Small heart"],
        "features_vi": ["Hạt màu tím", "Trái tim nhỏ"],
        "alt_en": "A lilac charm on a plain background.",
        "alt_vi": "Chiếc charm màu tím trên nền trơn.",
        "form": "strap",
        "colors": ["lilac", "pearl"],
        "motifs": ["heart"],
    }


class Handler(BaseHTTPRequestHandler):
    def _json(self, status: int, value: object) -> None:
        body = json.dumps(value).encode()
        self.send_response(status)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802 (http.server API)
        if urlparse(self.path).path == "/v1/models":
            self._json(200, {"object": "list", "data": [{"id": MODEL, "object": "model"}]})
        else:
            self._json(404, {"error": "not found"})

    def do_POST(self) -> None:  # noqa: N802
        if urlparse(self.path).path != "/v1/chat/completions":
            self._json(404, {"error": "not found"})
            return
        length = int(self.headers.get("content-length") or 0)
        self.rfile.read(length)  # the prompt and photo are not looked at
        content = json.dumps(description(next(_counter)), ensure_ascii=False)
        self._json(
            200,
            {
                "id": "chatcmpl-smoke",
                "object": "chat.completion",
                "model": MODEL,
                "choices": [{"index": 0, "message": {"role": "assistant", "content": content}, "finish_reason": "stop"}],
            },
        )

    def log_message(self, fmt: str, *args) -> None:
        print(f"[fake-llama] {self.command} {self.path} -> {args[1] if len(args) > 1 else ''}", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8081)
    args = parser.parse_args()
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"[fake-llama] model {MODEL!r} on http://{args.host}:{args.port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
