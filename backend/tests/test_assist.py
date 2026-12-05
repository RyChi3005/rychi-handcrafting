import pytest
from fastapi.testclient import TestClient

from app.ai.assist import clean_email, email_keeps_facts, tailor_email_prompt
from app.api import assist as assist_api
from app.api.main import app


def test_prompt_asks_for_visitors_language_and_forbids_invented_facts():
    system, user = tailor_email_prompt("vi", "Mẫu: Gấu mint")
    assert "Vietnamese" in system["content"]
    assert "Do not add prices" in system["content"]
    assert user["content"] == "Mẫu: Gấu mint"


def test_tailored_email_must_keep_links_and_numbers():
    original = "Design: Mint bear\nLink: https://x.test/en/collections/mint-bear\nQuantity: 2"
    assert email_keeps_facts(
        original, "Hi RyChi! I'd love 2 of the Mint bear (https://x.test/en/collections/mint-bear)."
    )
    assert not email_keeps_facts(original, "Hi RyChi! I'd love two Mint bears.")
    assert not email_keeps_facts(original, "I'd like 2 Mint bears please.")
    assert not email_keeps_facts(original, "")
    assert not email_keeps_facts("Quantity: 1", "x" * 400)


def test_cleans_subject_lines_fences_and_quotes_from_a_reply():
    assert clean_email('```\n"Hi RyChi!"\n```') == "Hi RyChi!"
    assert clean_email("Subject: Charm request\n\nHi RyChi!") == "Hi RyChi!"


@pytest.fixture
def client(llama_env):
    assist_api._hits.clear()
    return TestClient(app)


def test_assist_endpoint_lost_details(client, monkeypatch):
    async def fake_chat(*args, **kwargs):
        return "Hi RyChi, I'd like two of them."

    monkeypatch.setattr(assist_api, "chat", fake_chat)
    res = client.post("/assist", json={"locale": "en", "message": "Design: Mint bear\nQuantity: 2"})
    assert res.status_code == 422
    assert res.json() == {"error": "lost_details"}


def test_assist_endpoint_success_and_retry(client, monkeypatch):
    replies = iter(["two please", "I'd like 2 please."])

    async def fake_chat(*args, **kwargs):
        return next(replies)

    monkeypatch.setattr(assist_api, "chat", fake_chat)
    res = client.post("/assist", json={"locale": "en", "message": "Quantity: 2"})
    assert res.status_code == 200
    assert res.json() == {"email": "I'd like 2 please."}


def test_assist_endpoint_validation_and_limits(client):
    assert client.post("/assist", json={"message": "  "}).status_code == 400
    assert client.post("/assist", json={"message": "x" * 4001}).status_code == 400
    assert client.post("/assist", content="nope").status_code == 400


def test_assist_endpoint_rate_limit(client, monkeypatch):
    async def fake_chat(*args, **kwargs):
        return "ok"

    monkeypatch.setattr(assist_api, "chat", fake_chat)
    headers = {"x-forwarded-for": "1.2.3.4, 10.0.0.1"}
    codes = [client.post("/assist", json={"message": "hi"}, headers=headers).status_code for _ in range(9)]
    assert codes[-1] == 429
    assert 429 not in codes[:8]


def test_assist_endpoint_not_configured_and_enabled_flag(client, monkeypatch):
    from app.config import get_settings

    assert client.get("/assist").json() == {"enabled": True}
    monkeypatch.delenv("LLAMA_SWAP_URL")
    monkeypatch.setenv("LLAMA_SWAP_URL", "")
    get_settings.cache_clear()
    assert client.get("/assist").json() == {"enabled": False}
    res = client.post("/assist", json={"message": "hi"})
    assert res.status_code == 503
    assert res.json() == {"error": "not_configured"}


def test_assist_endpoint_maps_errors(client, monkeypatch):
    from app.ai.llama_swap import AssistError

    for code, status, name in [("timeout", 504, "timeout"), ("unreachable", 502, "unavailable")]:

        async def fake_chat(*args, _c=code, **kwargs):
            raise AssistError(_c, "boom")

        monkeypatch.setattr(assist_api, "chat", fake_chat)
        assist_api._hits.clear()
        res = client.post("/assist", json={"message": "hi"})
        assert (res.status_code, res.json()) == (status, {"error": name})


def test_assist_uses_its_own_short_budget(client, monkeypatch):
    # Naming jobs may wait 5 min for a cold model; a visitor's email helper must not.
    from app.config import get_settings

    monkeypatch.setenv("LLAMA_SWAP_TIMEOUT_MS", "300000")
    get_settings.cache_clear()
    seen = []

    async def fake_chat(*args, timeout=None, **kwargs):
        seen.append(timeout)
        return "I'd like 2 please."

    monkeypatch.setattr(assist_api, "chat", fake_chat)
    res = client.post("/assist", json={"message": "Quantity: 2"})
    assert res.status_code == 200
    assert seen and 0 < seen[0] <= assist_api.ASSIST_BUDGET_SECONDS


def test_assist_budget_is_shared_across_attempts(client, monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(assist_api, "_clock", lambda: now[0])
    seen = []

    async def slow_wrong_reply(*args, timeout=None, **kwargs):
        seen.append(timeout)
        now[0] += 60  # the first try used 60 of the 90 seconds
        return "two please"

    monkeypatch.setattr(assist_api, "chat", slow_wrong_reply)
    res = client.post("/assist", json={"message": "Quantity: 2"})
    assert res.status_code == 422
    assert len(seen) == 2 and seen[1] == pytest.approx(assist_api.ASSIST_BUDGET_SECONDS - 60)

    # First try ran past the whole budget: no second try.
    seen.clear()

    async def too_slow(*args, timeout=None, **kwargs):
        seen.append(timeout)
        now[0] += 120
        return "two please"

    monkeypatch.setattr(assist_api, "chat", too_slow)
    assist_api._hits.clear()
    res = client.post("/assist", json={"message": "Quantity: 2"})
    assert res.status_code == 422 and len(seen) == 1


def test_assist_total_budget_times_out(client, monkeypatch):
    import asyncio

    monkeypatch.setattr(assist_api, "ASSIST_BUDGET_SECONDS", 0.05)

    async def hangs(*args, **kwargs):
        await asyncio.sleep(5)
        return "never"

    monkeypatch.setattr(assist_api, "chat", hangs)
    res = client.post("/assist", json={"message": "hi"})
    assert (res.status_code, res.json()) == (504, {"error": "timeout"})
