"""AI email tailoring, backed by llama-swap. Off unless LLAMA_SWAP_URL is set."""

import asyncio
import logging
import time

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from app.ai.assist import MESSAGE_LIMIT, clean_email, email_keeps_facts, tailor_email_prompt
from app.ai.llama_swap import AssistError, chat, read_config

router = APIRouter()
log = logging.getLogger(__name__)

# Small in-memory limiter (single api process): a local model is a shared, slow resource.
WINDOW_SECONDS = 60
MAX_PER_WINDOW = 8
_hits: dict[str, list[float]] = {}

# The whole request (both attempts) gets at most this long, whatever LLAMA_SWAP_TIMEOUT_MS is:
# naming jobs may wait minutes for a cold model, a visitor waiting on the email helper may not.
# The client proxy allows a little more (client/app/api/assist/route.ts); on timeout the page
# falls back to the plain draft.
ASSIST_BUDGET_SECONDS = 90.0
_clock = time.monotonic


def _limited(key: str) -> bool:
    now = time.monotonic()
    recent = [t for t in _hits.get(key, []) if now - t < WINDOW_SECONDS]
    recent.append(now)
    _hits[key] = recent
    if len(_hits) > 5000:
        _hits.clear()
    return len(recent) > MAX_PER_WINDOW


def _fail(error: str, status: int) -> JSONResponse:
    return JSONResponse({"error": error}, status_code=status)


@router.get("/assist")
def assist_enabled() -> JSONResponse:
    return JSONResponse({"enabled": read_config() is not None}, headers={"cache-control": "no-store"})


@router.post("/assist")
async def assist(request: Request) -> JSONResponse:
    if read_config() is None:
        return _fail("not_configured", 503)

    forwarded = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    ip = forwarded or (request.client.host if request.client else "local")
    if _limited(ip):
        return _fail("rate_limited", 429)

    try:
        body = await request.json()
    except ValueError:
        body = None
    body = body if isinstance(body, dict) else {}
    locale = "vi" if body.get("locale") == "vi" else "en"
    message = body.get("message")
    message = message.strip() if isinstance(message, str) else ""
    if not message or len(message) > MESSAGE_LIMIT:
        return _fail("invalid_input", 400)

    config = read_config()
    budget = min(config.timeout, ASSIST_BUDGET_SECONDS) if config else ASSIST_BUDGET_SECONDS
    deadline = _clock() + budget
    try:
        prompt = tailor_email_prompt(locale, message)
        # One retry: small models occasionally drop a link or a number. Both share the budget,
        # so there is no retry once the first attempt has used it up.
        for attempt in range(2):
            remaining = deadline - _clock()
            if remaining <= 0:
                break
            async with asyncio.timeout(remaining):
                reply = await chat(prompt, max_tokens=700, temperature=0.1 if attempt else 0.4,
                                   timeout=remaining)
            email = clean_email(reply)
            if email_keeps_facts(message, email):
                return JSONResponse({"email": email})
        return _fail("lost_details", 422)
    except TimeoutError:
        log.error("[assist] timeout: no answer within %.0f s", budget)
        return _fail("timeout", 504)
    except AssistError as e:
        log.error("[assist] %s: %s", e.code, e)
        return _fail("timeout", 504) if e.code == "timeout" else _fail("unavailable", 502)
