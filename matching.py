"""Keyword matching, kept free of Telegram and database code so it is easy to test."""

import re
import unicodedata

_TOKEN = re.compile(r"[a-z]+|[0-9]+")
# A line break or a spaced dash separates unrelated parts of a post.
_BREAK = re.compile(r"[\r\n]+|\s[-\u2013\u2014|]\s")


def _normalize(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def tokenize(text: str) -> list[str]:
    """Split into runs of letters and runs of digits: "5060Ti 16GB" -> 5060, ti, 16, gb."""
    return _TOKEN.findall(_normalize(text))


def _contains(wanted: list[str], text: str) -> bool:
    size = len(wanted)
    for part in _BREAK.split(text):
        tokens = tokenize(part)
        if any(tokens[i:i + size] == wanted for i in range(len(tokens) - size + 1)):
            return True
    return False


def matches(keyword: str, text: str) -> bool:
    """True if the keyword appears in the text, ignoring case, accents, spacing and punctuation.

    Words starting with "-" exclude: "5060ti 16 -radeon" skips posts with "radeon".
    The literal substring check comes first so that anything the old search
    found is still found, unless excluded.
    """
    words = keyword.split()
    excluded = [tokenize(w) for w in words if w.startswith("-")]
    included = " ".join(w for w in words if not w.startswith("-"))
    wanted = tokenize(included)
    if not wanted:
        return False
    if any(e and _contains(e, text) for e in excluded):
        return False
    return included.lower() in text.lower() or _contains(wanted, text)
