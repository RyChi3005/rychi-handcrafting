import json

import pytest

from app.ai import describe
from app.ai.describe import describe_image, parse_json_object, sanitize_description
from app.seed import DEFAULT_SEED_DIR

VALID = {
    "name_en": "Lilac butterfly",
    "name_vi": "Bướm tím",
    "description_en": "A small butterfly charm.",
    "description_vi": "Móc hình bướm nhỏ.",
    "features_en": ["Pale wings", " Pale wings ", "", "Round ring"],
    "features_vi": ["Cánh nhạt"],
    "alt_en": "Butterfly charm",
    "alt_vi": "Móc bướm",
}


def test_sanitize_drops_unknown_ids():
    d = sanitize_description({**VALID, "colors": ["mint", "gold"], "motifs": ["star", "dragon"], "form": "necklace"})
    assert d is not None
    assert d.colors == ["mint"]
    assert d.motifs == ["star"]
    assert d.form == "other"
    assert d.features_en == ["Pale wings", "Round ring"]


def test_sanitize_rejects_empty_names():
    assert sanitize_description({**VALID, "name_en": "   "}) is None
    assert sanitize_description("nope") is None


def test_sanitize_caps_lengths():
    d = sanitize_description({**VALID, "name_en": "x" * 500, "features_en": ["f"] * 3 + [str(i) * 200 for i in range(5)]})
    assert d is not None
    assert len(d.name_en) == 60
    assert len(d.features_en) == 5
    assert all(len(f) <= 80 for f in d.features_en)


@pytest.mark.parametrize(
    ("field", "text", "term"),
    [
        ("alt_vi", "Móc mạ vàng", "mạ vàng"),
        ("features_vi", ["Khoen bạc 925"], "bạc 925"),
        ("features_en", ["Sterling silver clasp"], "Sterling"),
        ("description_en", "A gold-plated ring.", "gold-plated"),
        ("name_en", "Mint bear 150k", "150k"),
        ("description_vi", "Chỉ 120.000đ.", "120.000đ"),
        ("description_en", "A sweet charm, only $12.", "$"),
        ("description_vi", "Mẫu bướm, giá: 50k.", "giá:"),
        ("description_vi", "Mẫu này còn hàng.", "còn hàng"),
        ("description_en", "Sold out last week.", "Sold out"),
        ("alt_en", "A charm made of silver", "made of silver"),
        ("description_en", "Priced to sell.", "Priced"),
        ("description_en", "Solid gold star.", "Solid gold"),
        ("description_en", "Set on a 14k gold ring.", "14k gold"),
        ("description_en", "About 20 USD.", "20 USD"),
        ("description_vi", "Giá chỉ 50 nghìn.", "Giá chỉ"),
        ("description_vi", "Làm bằng bạc.", "bằng bạc"),
        ("description_vi", "Vàng thật lấp lánh.", "Vàng thật"),
    ],
)
def test_rejects_price_availability_and_hidden_material(field, text, term):
    assert sanitize_description({**VALID, field: text}) is None
    joined = text if isinstance(text, str) else " ".join(text)
    assert describe.forbidden_term(joined) == term


@pytest.mark.parametrize(
    "text",
    [
        "Four beaded strands fall from a silver-coloured clasp ring.",
        "Bốn dây hạt rủ xuống từ móc tròn màu bạc.",
        "Dây xích màu bạc",
        "Một chiếc hoa vàng xanh và một chiếc hoa hồng.",
        "Gấu xanh bạc hà bóng.",
        "Charm hình đồng hồ nhỏ.",
        "Một món quà có giá trị.",
        "Bướm vàng",
        "Hạt màu vàng nhạt.",
        "A silver star and a gold bow.",  # visible colour, not a material claim
        "A kitty with a milk-white bow, 3 kids' favourite.",
        "Hai đôi hạt, 2 đôi nơ.",
    ],
)
def test_keeps_visible_colours_and_lookalikes(text):
    assert describe.forbidden_term(text) is None
    assert sanitize_description({**VALID, "description_vi": text}) is not None


def _strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for v in value.values():
            yield from _strings(v)
    elif isinstance(value, list):
        for v in value:
            yield from _strings(v)


def test_owner_seed_copy_passes_the_filter():
    charms = json.loads((DEFAULT_SEED_DIR / "charms.json").read_text())
    flagged = {t: describe.forbidden_term(t) for t in _strings(charms) if describe.forbidden_term(t)}
    assert flagged == {}


async def test_describe_image_names_the_rejected_term(monkeypatch):
    reply = json.dumps({**VALID, "alt_vi": "Móc mạ vàng"})

    async def fake_chat(*args, **kwargs):
        return reply

    monkeypatch.setattr(describe, "chat", fake_chat)
    with pytest.raises(describe.RejectedReply, match="AI reply mentioned 'mạ vàng'"):
        await describe_image(b"png")


def test_parse_json_from_fenced_reply():
    assert parse_json_object('Sure!\n```json\n{"a": 1}\n```') == {"a": 1}
    assert parse_json_object("no json") is None


async def test_describe_image_returns_none_on_non_json(monkeypatch):
    async def fake_chat(*a, **k):
        return "sorry"

    monkeypatch.setattr(describe, "chat", fake_chat)
    assert await describe_image(b"png") is None


async def test_describe_image_parses_reply(monkeypatch):
    import json

    seen = {}

    async def fake_chat(messages, **k):
        seen.update(k)
        return json.dumps({**VALID, "form": "clasp", "colors": ["lilac"]})

    monkeypatch.setattr(describe, "chat", fake_chat)
    d = await describe_image(b"png")
    assert d is not None and d.form == "clasp" and d.colors == ["lilac"]
    assert seen["json"] is True and seen["images"] == [b"png"]
