"""Names of people, bands and shows: when two are the same, where one stands in a list, and who is a
guest (Rules, section 6)."""

from __future__ import annotations

import re
import unicodedata

from qaudio.words import fold

MANY = {"variousartists", "various", "va"}  # what stands for "of many artists"
NOBODY = {"unknownartist", "unknownalbum", "unknown", "noartist", "notitle"}
AND = re.compile(r"\s*&\s*|(?<=\w)\s+\+\s+(?=\w)")
SIGNS = re.compile(r"[\W_]+")
THE = re.compile(r"^the\s+(?=\S)|\s*,\s*the$")
ARTICLE = re.compile(r"(The|A|An)\s+(\S.*)", re.IGNORECASE)


def key(name: str) -> str:
    """How names are compared: `The Paper Lanterns`, `paper-lanterns` and `Paper Lanterns, The` are one."""
    said = AND.sub(" and ", fold(name).strip())
    bare = SIGNS.sub("", THE.sub("", said))
    return bare or SIGNS.sub("", said) or unicodedata.normalize("NFKC", name).strip().casefold()


def nobody(name: str) -> bool:
    """Whether a name only says that there is none."""
    return key(name) in NOBODY or name.strip().lower() in ("[unknown]", "<unknown>")


def sort_name(name: str) -> str:
    """Its place in lists when no tag says it: `Paper Lanterns, The`."""
    found = ARTICLE.fullmatch(name)
    return f"{found[2]}, {found[1]}" if found else name


# --- Guests ----------------------------------------------------------------------------------------------

IN_BRACKETS = re.compile(
    r"\s*[(\[]\s*(?:(?P<sure>feat\.?|ft\.?|featuring)|(?P<with>with|w/))\s+(?P<who>[^()\[\]]+?)\s*[)\]]",
    re.IGNORECASE,
)
OPEN = re.compile(r"\s+(?:feat\.|ft\.|featuring)\s+(?P<who>[^()\[\]]*[^()\[\]\s])", re.IGNORECASE)
APART = re.compile(r"\s*(?:,|&)\s*")
NO_NAME = {"me", "you", "him", "her", "us", "them", "myself", "yourself"}


def guests(text: str, title: bool = False) -> tuple[str, list[str]]:
    """A name or a title without its guests, and the guests. In a title, `with` is followed by a guest
    only when it is in small letters and a name comes after it: not in `(With Strings)`."""
    found: list[str] = []

    def take(mark: re.Match[str]) -> str:
        who = [one.strip() for one in APART.split(mark["who"]) if one.strip()]
        if not who:
            return mark[0]
        if title and "with" in mark.groupdict() and mark["with"]:
            named = all(one[0].isupper() and one.lower() not in NO_NAME for one in who)
            if not named or not mark["with"].islower():
                return mark[0]
        found.extend(who)
        return ""

    rest = OPEN.sub(take, IN_BRACKETS.sub(take, text)).strip()
    if not rest:
        return text, []
    return rest, found
