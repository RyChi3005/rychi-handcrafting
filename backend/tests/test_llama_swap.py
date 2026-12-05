import base64
import json

import httpx
import pytest
import respx

from app.ai.llama_swap import AssistError, chat


@respx.mock
async def test_chat_retries_without_json_mode_on_400(llama_env):
    route = respx.post(f"{llama_env}/chat/completions").mock(
        side_effect=[
            httpx.Response(400, json={"error": "no json mode"}),
            httpx.Response(200, json={"choices": [{"message": {"content": "<think>x</think>Hi"}}]}),
        ]
    )
    assert await chat([{"role": "user", "content": "yo"}], json=True) == "Hi"
    assert route.call_count == 2
    assert "response_format" in json.loads(route.calls[0].request.content)
    assert "response_format" not in json.loads(route.calls[1].request.content)


@respx.mock
async def test_chat_sends_images_as_data_urls(llama_env):
    route = respx.post(f"{llama_env}/chat/completions").mock(
        return_value=httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})
    )
    png = b"\x89PNG\r\n\x1a\nfake"
    assert await chat([{"role": "user", "content": "what is this"}], images=[png]) == "ok"
    content = json.loads(route.calls[0].request.content)["messages"][-1]["content"]
    assert content[0] == {"type": "text", "text": "what is this"}
    assert content[1]["type"] == "image_url"
    assert content[1]["image_url"]["url"] == "data:image/png;base64," + base64.b64encode(png).decode()


@respx.mock
async def test_chat_auto_picks_first_model_when_unset(llama_env, monkeypatch):
    from app.config import get_settings

    monkeypatch.delenv("LLAMA_SWAP_MODEL")
    get_settings.cache_clear()
    respx.get(f"{llama_env}/models").mock(
        return_value=httpx.Response(200, json={"data": [{"id": "first"}, {"id": "second"}]})
    )
    route = respx.post(f"{llama_env}/chat/completions").mock(
        return_value=httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})
    )
    await chat([{"role": "user", "content": "hi"}])
    assert json.loads(route.calls[0].request.content)["model"] == "first"


@respx.mock
async def test_chat_error_codes(llama_env):
    respx.post(f"{llama_env}/chat/completions").mock(side_effect=httpx.ConnectTimeout("slow"))
    with pytest.raises(AssistError) as e:
        await chat([{"role": "user", "content": "hi"}])
    assert e.value.code == "timeout"

    respx.post(f"{llama_env}/chat/completions").mock(side_effect=httpx.ConnectError("down"))
    with pytest.raises(AssistError) as e:
        await chat([{"role": "user", "content": "hi"}])
    assert e.value.code == "unreachable"

    respx.post(f"{llama_env}/chat/completions").mock(return_value=httpx.Response(200, json={"nope": 1}))
    with pytest.raises(AssistError) as e:
        await chat([{"role": "user", "content": "hi"}])
    assert e.value.code == "bad_response"


async def test_chat_not_configured(monkeypatch):
    from app.config import get_settings

    monkeypatch.setenv("LLAMA_SWAP_URL", "")
    get_settings.cache_clear()
    with pytest.raises(AssistError) as e:
        await chat([{"role": "user", "content": "hi"}])
    assert e.value.code == "not_configured"
    get_settings.cache_clear()


@respx.mock
async def test_chat_disables_thinking_by_default(llama_env):
    route = respx.post(f"{llama_env}/chat/completions").mock(
        return_value=httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})
    )
    await chat([{"role": "user", "content": "hi"}], json=True)
    body = json.loads(route.calls[0].request.content)
    assert body["chat_template_kwargs"] == {"enable_thinking": False}


@respx.mock
async def test_chat_leaves_thinking_alone_when_setting_off(llama_env, monkeypatch):
    from app.config import get_settings

    monkeypatch.setenv("LLAMA_SWAP_DISABLE_THINKING", "false")
    get_settings.cache_clear()
    route = respx.post(f"{llama_env}/chat/completions").mock(
        return_value=httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})
    )
    await chat([{"role": "user", "content": "hi"}])
    assert "chat_template_kwargs" not in json.loads(route.calls[0].request.content)
    get_settings.cache_clear()


@respx.mock
async def test_chat_empty_content_with_reasoning_is_bad_response(llama_env):
    respx.post(f"{llama_env}/chat/completions").mock(
        return_value=httpx.Response(
            200,
            json={"choices": [{"message": {"content": "", "reasoning_content": "Let me think... {\"name_en\": \"x\"}"}}]},
        )
    )
    with pytest.raises(AssistError) as e:
        await chat([{"role": "user", "content": "hi"}], json=True)
    assert e.value.code == "bad_response"
    assert "reasoning" in str(e.value)
