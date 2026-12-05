"""Minimal async client for a llama-swap server (OpenAI-compatible API).

Configured through Settings (LLAMA_SWAP_URL, LLAMA_SWAP_MODEL, LLAMA_SWAP_API_KEY,
LLAMA_SWAP_TIMEOUT_MS, LLAMA_SWAP_DISABLE_THINKING). The AI features are off while LLAMA_SWAP_URL is unset.
"""

import base64
import re
from dataclasses import dataclass
from typing import Literal

import httpx

from app.config import get_settings

ErrorCode = Literal["not_configured", "unreachable", "bad_response", "timeout"]


class AssistError(Exception):
    def __init__(self, code: ErrorCode, message: str):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class Config:
    base: str
    model: str | None
    vision_model: str | None
    api_key: str | None
    timeout: float  # seconds
    disable_thinking: bool = True


def read_config() -> Config | None:
    s = get_settings()
    raw = (s.llama_swap_url or "").strip()
    if not raw:
        return None
    base = re.sub(r"/v1$", "", raw.rstrip("/")) + "/v1"
    timeout_ms = s.llama_swap_timeout_ms if s.llama_swap_timeout_ms > 0 else 120000
    return Config(
        base=base,
        model=(s.llama_swap_model or "").strip() or None,
        vision_model=(s.llama_swap_vision_model or "").strip() or None,
        api_key=(s.llama_swap_api_key or "").strip() or None,
        timeout=timeout_ms / 1000,
        disable_thinking=s.llama_swap_disable_thinking,
    )


def _headers(config: Config) -> dict[str, str]:
    headers = {"content-type": "application/json"}
    if config.api_key:
        headers["authorization"] = f"Bearer {config.api_key}"
    return headers


_cached_model: tuple[str, str] | None = None  # (base, id)


async def resolve_model(config: Config, client: httpx.AsyncClient) -> str:
    """The configured model, or the first one llama-swap advertises."""
    global _cached_model
    if config.model:
        return config.model
    if _cached_model and _cached_model[0] == config.base:
        return _cached_model[1]
    try:
        res = await client.get(f"{config.base}/models", headers=_headers(config), timeout=10)
    except httpx.HTTPError as e:
        raise AssistError("unreachable", f"Could not reach {config.base}/models") from e
    if res.status_code >= 400:
        raise AssistError("bad_response", f"GET /models returned {res.status_code}")
    try:
        data = res.json().get("data") or []
    except ValueError:
        data = []
    model_id = next((m["id"] for m in data if isinstance(m, dict) and isinstance(m.get("id"), str)), None)
    if not model_id:
        raise AssistError("bad_response", "llama-swap listed no models; set LLAMA_SWAP_MODEL")
    _cached_model = (config.base, model_id)
    return model_id


def _with_images(messages: list[dict], images: list[bytes]) -> list[dict]:
    """Attach images to the last user message as OpenAI image_url data-URL parts."""
    parts = [
        {"type": "image_url", "image_url": {"url": "data:image/png;base64," + base64.b64encode(b).decode()}}
        if not b.startswith(b"\xff\xd8")
        else {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(b).decode()}}
        for b in images
    ]
    out = [dict(m) for m in messages]
    for i in range(len(out) - 1, -1, -1):
        if out[i]["role"] == "user":
            content = out[i]["content"]
            text_parts = [{"type": "text", "text": content}] if isinstance(content, str) else list(content)
            out[i]["content"] = text_parts + parts
            return out
    out.append({"role": "user", "content": parts})
    return out


async def chat(
    messages: list[dict],
    *,
    json: bool = False,
    max_tokens: int = 600,
    temperature: float = 0.3,
    model: str | None = None,
    images: list[bytes] | None = None,
    timeout: float | None = None,
) -> str:
    """One chat completion. Asks for JSON mode when `json` is set, retrying without it on a 400.
    `timeout` (seconds) overrides LLAMA_SWAP_TIMEOUT_MS for this call."""
    config = read_config()
    if config is None:
        raise AssistError("not_configured", "LLAMA_SWAP_URL is not set")
    if images:
        messages = _with_images(messages, images)

    async with httpx.AsyncClient() as client:
        chosen = model or (config.vision_model if images else None) or await resolve_model(config, client)

        async def attempt(with_json_mode: bool) -> httpx.Response:
            payload: dict = {
                "model": chosen,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": max_tokens,
                "stream": False,
            }
            if with_json_mode:
                payload["response_format"] = {"type": "json_object"}
            if config.disable_thinking:
                # llama.cpp / vLLM pass this to the chat template (Qwen3, Gemma...): answer directly.
                payload["chat_template_kwargs"] = {"enable_thinking": False}
            try:
                return await client.post(
                    f"{config.base}/chat/completions",
                    headers=_headers(config),
                    json=payload,
                    timeout=timeout if timeout is not None else config.timeout,
                )
            except httpx.TimeoutException as e:
                raise AssistError("timeout", "The model took too long to answer") from e
            except httpx.HTTPError as e:
                raise AssistError("unreachable", f"Could not reach {config.base}/chat/completions") from e

        res = await attempt(json)
        if json and res.status_code == 400:
            res = await attempt(False)

    if res.status_code >= 400:
        raise AssistError("bad_response", f"chat/completions returned {res.status_code}")
    try:
        message = res.json()["choices"][0]["message"]
        content = message.get("content")
        reasoning = message.get("reasoning_content")
    except (ValueError, KeyError, IndexError, TypeError, AttributeError):
        content = reasoning = None
    if not (isinstance(content, str) and content.strip()) and reasoning:
        # Never use the reasoning as the answer: it is a draft, not the reply.
        raise AssistError(
            "bad_response",
            "The model spent its answer on reasoning; raise max_tokens or disable thinking "
            "(LLAMA_SWAP_DISABLE_THINKING=true)",
        )
    if not isinstance(content, str):
        raise AssistError("bad_response", "No message content in reply")
    # Reasoning models may prepend <think>…</think>; drop it.
    return re.sub(r"<think>[\s\S]*?</think>", "", content).strip()
