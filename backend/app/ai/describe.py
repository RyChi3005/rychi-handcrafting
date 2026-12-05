"""Vision description of a charm photo: bilingual copy, features, alt text and tags."""

import json
import re
import unicodedata
from dataclasses import dataclass, field

from app.ai.llama_swap import chat
from app.config import get_settings
from app.vocab import COLORS, FORMS, MOTIFS

NAME_MAX = 60
DESCRIPTION_MAX = 400
FEATURE_MAX = 80
ALT_MAX = 200
FEATURES_CAP = 5


@dataclass
class Description:
    name_en: str
    name_vi: str
    description_en: str
    description_vi: str
    features_en: list[str] = field(default_factory=list)
    features_vi: list[str] = field(default_factory=list)
    alt_en: str = ""
    alt_vi: str = ""
    form: str = "other"
    colors: list[str] = field(default_factory=list)
    motifs: list[str] = field(default_factory=list)


def describe_prompt() -> list[dict]:
    system = (
        "You describe a photo of one handmade charm for a small shop catalogue. "
        "Reply with ONE JSON object and nothing else, with exactly these keys: "
        "name_en, name_vi, description_en, description_vi, features_en, features_vi, "
        "alt_en, alt_vi, form, colors, motifs.\n"
        "Rules:\n"
        "- Describe only what is visible in the photo.\n"
        "- name: at most 4 words.\n"
        "- description: at most 2 sentences.\n"
        "- features_en / features_vi: 2 to 5 short items about what you can see.\n"
        "- alt_en / alt_vi: one short alt-text sentence.\n"
        "- All *_vi fields must be written in Vietnamese; all *_en fields in English.\n"
        f"- form: one of {', '.join(FORMS)}.\n"
        f"- colors: an array using only these ids: {', '.join(COLORS)}.\n"
        f"- motifs: an array using only these ids: {', '.join(MOTIFS)}.\n"
        "- Never mention prices, availability, materials, or make promises.\n"
        "- Use only the allowed ids; leave an array empty if none fit."
    )
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": "Describe this charm."},
    ]


def parse_json_object(text: str) -> dict | None:
    """First {...} object in a model reply (tolerates ``` fences and prose), or None."""
    if not isinstance(text, str):
        return None
    cleaned = re.sub(r"```(?:json)?", "", text, flags=re.IGNORECASE)
    decoder = json.JSONDecoder()
    start = cleaned.find("{")
    while start != -1:
        try:
            value, _ = decoder.raw_decode(cleaned, start)
        except ValueError:
            start = cleaned.find("{", start + 1)
            continue
        return value if isinstance(value, dict) else None
    return None


def _text(value: object, cap: int) -> str:
    return value.strip()[:cap].strip() if isinstance(value, str) else ""


def _texts(value: object, cap: int, limit: int) -> list[str]:
    if not isinstance(value, list):
        return []
    out: list[str] = []
    for item in value:
        s = _text(item, cap)
        if s and s not in out:
            out.append(s)
    return out[:limit]


def _ids(value: object, allowed: tuple[str, ...]) -> list[str]:
    """Allowed ids only, deduped, in vocabulary order."""
    if not isinstance(value, list):
        return []
    picked = {v.strip().lower() for v in value if isinstance(v, str)}
    return [a for a in allowed if a in picked]


# The prompt forbids prices, availability and materials the photo can't show; small models still
# slip. A reply whose free text (names, descriptions, features, alt) makes such a claim is rejected,
# so the item keeps its placeholder and describe retries later, with the matched term on the job.
# Visible colours are fine: bare silver / gold / bạc / vàng, "silver-coloured", "màu bạc",
# "bướm vàng", "xanh bạc hà" (mint), "đồng hồ" (clock) and "giá trị" (value) all pass. Only
# material claims, prices next to a number, price words and availability are caught.
# Case-insensitive, whole words; materials come first so "14k gold" reads as a material.
_FORBIDDEN = re.compile(
    "|".join(
        (
            # materials
            r"\bsterling\b", r"\b925\b", r"\b(?:solid|real|pure|genuine)\s+(?:silver|gold)\b",
            r"\b(?:silver|gold)[- ]plated\b", r"\bplated\b", r"\b\d+\s?(?:k|kt|karat)\s+gold\b",
            r"\bmade of (?:silver|gold)\b", r"\bmạ\s+(?:vàng|bạc)\b", r"\b(?:bằng|làm từ)\s+(?:vàng|bạc)\b",
            r"\b(?:vàng|bạc)\s+(?:thật|nguyên chất|925|\d+k)\b",
            # currency, only next to a number (plus bare currency codes)
            r"\$", "₫", r"\d[\d.,]*\s?(?:k|đ|vnd|usd|đồng)\b", r"\b(?:vnd|usd)\b",
            # price: "giá" only as a price ("giá: 50k", "giá chỉ", "giá bán", "giá là", "giá 50k")
            r"\bpric(?:e|es|ed)\b", r"\bgiá\s*(?::|chỉ\b|bán\b|là\b|\d)",
            # availability
            r"\b(?:in|out of) stock\b", r"\bsold out\b", r"\bcòn hàng\b", r"\bhết hàng\b",
        )
    ),
    re.IGNORECASE,
)


class RejectedReply(ValueError):
    """The AI's description made a claim the site must not show; the message names the term."""


def forbidden_term(text: str) -> str | None:
    """The first price / availability / material claim in `text`, as written, or None."""
    m = _FORBIDDEN.search(unicodedata.normalize("NFC", text))
    return m.group(0) if m else None


def _forbidden_in(d: Description) -> str | None:
    texts = [d.name_en, d.name_vi, d.description_en, d.description_vi, d.alt_en, d.alt_vi,
             *d.features_en, *d.features_vi]
    return next((term for t in texts if (term := forbidden_term(t))), None)


def _build_description(raw: object) -> Description | None:
    if not isinstance(raw, dict):
        return None
    name_en = _text(raw.get("name_en"), NAME_MAX)
    name_vi = _text(raw.get("name_vi"), NAME_MAX)
    description_en = _text(raw.get("description_en"), DESCRIPTION_MAX)
    description_vi = _text(raw.get("description_vi"), DESCRIPTION_MAX)
    if not (name_en and name_vi and description_en and description_vi):
        return None
    form = raw.get("form")
    return Description(
        name_en=name_en,
        name_vi=name_vi,
        description_en=description_en,
        description_vi=description_vi,
        features_en=_texts(raw.get("features_en"), FEATURE_MAX, FEATURES_CAP),
        features_vi=_texts(raw.get("features_vi"), FEATURE_MAX, FEATURES_CAP),
        alt_en=_text(raw.get("alt_en"), ALT_MAX),
        alt_vi=_text(raw.get("alt_vi"), ALT_MAX),
        form=form if isinstance(form, str) and form in FORMS else "other",
        colors=_ids(raw.get("colors"), COLORS),
        motifs=_ids(raw.get("motifs"), MOTIFS),
    )


def sanitize_description(raw: object) -> Description | None:
    """A usable Description, or None (malformed, or a forbidden claim; see `_FORBIDDEN`)."""
    d = _build_description(raw)
    return None if d is None or _forbidden_in(d) else d


async def describe_image(png: bytes) -> Description | None:
    """None when the model's reply is unusable, RejectedReply when it makes a forbidden claim;
    AssistError from chat propagates."""
    reply = await chat(
        describe_prompt(),
        json=True,
        max_tokens=900,
        model=get_settings().llama_swap_vision_model or None,
        images=[png],
    )
    d = _build_description(parse_json_object(reply))
    if d is None:
        return None
    term = _forbidden_in(d)
    if term:
        raise RejectedReply(f"AI reply mentioned '{term}'")
    return d
