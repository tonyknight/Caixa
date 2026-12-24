"""Text as it is searched: small letters, no accents, words apart (the page's `words` is the same)."""

from __future__ import annotations

import re
import unicodedata

LETTERS = str.maketrans(
    {"ß": "ss", "ø": "o", "ł": "l", "đ": "d", "ð": "d", "þ": "th", "æ": "ae", "œ": "oe", "ı": "i"}
)
APART = re.compile(r"[\W_]+")


def fold(text: str) -> str:
    """The text without capitals or accents: `São` as `sao`."""
    plain = unicodedata.normalize("NFKD", text.lower())
    if not plain.isascii():
        plain = "".join(one for one in plain if unicodedata.category(one) != "Mn").translate(
            LETTERS
        )
    return plain


def words(text: str) -> str:
    """The words, each after one space, so that ` word` finds the start of a word."""
    found = APART.sub(" ", fold(text)).strip()
    return f" {found}" if found else ""
