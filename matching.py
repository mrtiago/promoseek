"""Keyword matching, kept free of Telegram and database code so it is easy to test."""

import re
import unicodedata

_TOKEN = re.compile(r"[a-z]+|[0-9]+")


def _normalize(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def tokenize(text: str) -> list[str]:
    """Split into runs of letters and runs of digits: "5060Ti 16GB" -> 5060, ti, 16, gb."""
    return _TOKEN.findall(_normalize(text))


def matches(keyword: str, text: str) -> bool:
    """True if the keyword appears in the text, ignoring case, accents, spacing and punctuation.

    The literal substring check comes first so that anything the old search
    found is still found.
    """
    if not keyword.strip():
        return False
    if keyword.lower() in text.lower():
        return True
    wanted = tokenize(keyword)
    if not wanted:
        return False
    tokens = tokenize(text)
    size = len(wanted)
    return any(tokens[i:i + size] == wanted for i in range(len(tokens) - size + 1))
