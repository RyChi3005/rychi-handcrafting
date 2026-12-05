"""Prompt building and output validation for the AI email helper (pure functions)."""

import re

MESSAGE_LIMIT = 4000

_LANGUAGE_NAME = {"en": "English", "vi": "Vietnamese"}


def tailor_email_prompt(lang: str, message: str) -> list[dict]:
    """Turn the generated request into an email body for RyChi, without changing or adding facts."""
    system = "\n".join(
        [
            "You turn a customer's request into a short email they will send to RyChi, a small handmade charm maker.",
            f"Write the email body in {_LANGUAGE_NAME.get(lang, 'English')}: a greeting to RyChi, the request in natural sentences, any questions, and a warm closing.",
            "Keep it friendly, clear and concise. Keep a short list if it reads better than sentences.",
            "Rules:",
            "- Keep every fact: design names, links/URLs (copy them exactly), quantities, colours, shapes, budget and the customer's questions.",
            "- Do not add prices, availability, deadlines, promises or any detail the customer did not write.",
            "- Do not sign with a name the customer did not give.",
            "- Do not add a subject line.",
            "- Reply with the email body only — no preamble, no quotes, no markdown.",
        ]
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": message}]


def clean_email(reply: str) -> str:
    """Strip wrappers a model may add around the email body."""
    text = reply.strip()
    text = re.sub(r"^(subject|tiêu đề)\s*:.*\n+", "", text, flags=re.IGNORECASE)
    text = re.sub(r"^```[a-z]*\n?", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\n?```$", "", text).strip()
    if re.fullmatch(r"[\"“][\s\S]*[\"”]", text):
        text = text[1:-1].strip()
    return text


_URL = re.compile(r"https?://[^\s)>\]]+")
_NUMBER = re.compile(r"\d+")


def email_keeps_facts(original: str, tailored: str) -> bool:
    """Accept only if every link and number from the original survives and the length is sane."""
    if not tailored.strip() or len(tailored) > len(original) * 2.5 + 200:
        return False
    if not all(u in tailored for u in _URL.findall(original)):
        return False

    def strip_urls(s: str) -> str:
        return _URL.sub(" ", s)

    wanted = _NUMBER.findall(strip_urls(original))
    have = set(_NUMBER.findall(strip_urls(tailored)))
    return all(n in have for n in wanted)
