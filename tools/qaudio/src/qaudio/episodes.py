"""How collections of old radio name an episode: the show, the date, a number, the title (Rules, section 5)."""

from __future__ import annotations

import re
from typing import NamedTuple, Sequence

from qaudio import dates, names

IN = r"(?:ep(?:isode)?s?[. ]*|no?[. ]+|#\s*)"
# (012), [ep 12], ep012, #12, and 012 or 123 by themselves
FIRST = re.compile(rf"(?:[(\[]\s*{IN}?(\d{{1,4}})\s*[)\]]|{IN}(\d{{1,4}})|(0\d{{1,3}}|\d{{3}}))(?![^\W_])", re.IGNORECASE)  # fmt: skip
LAST = re.compile(rf"\s*[-,]?\s*(?:[(\[]\s*{IN}(\d{{1,4}})\s*[)\]]|\bep(?:isode)?[. ]*(\d{{1,4}}))$", re.IGNORECASE)  # fmt: skip
RATE = re.compile(r"\s+\d{2,3}[- ](?:16|22|24|32|44|48)$")  # `32-22`: how well it was made
YEARS = re.compile(r"[\s,\-–(\[]+((?:19|20)\d\d)(?:\s*[-–/]\s*(?:19|20)?\d\d)?[)\]]?$")
# A folder inside a show's: `1942`, `1942-43`, `Season 2`, `CD 1`
WITHIN = re.compile(r"(?:19|20)\d\d(?:s|\s*[-–/]\s*(?:19|20)?\d\d)?|(?:season|series|volume|vol|part|disc|disk|cd|year)[ .]*\d+", re.IGNORECASE)  # fmt: skip
NO_FOLDER = {"unsorted", "undated", "downloads", "desktop", "documents", "music", "audio", "mp3", "mp3s", "spokenword", "newfolder", "untitledfolder"}  # fmt: skip
SHORT = 4  # letters: anything shorter stands for a show's name, and is none
NO_SHOW = {"otr", "otrr", "oldtimeradio", "oldtimeradioshow", "oldtimeradioshows", "radio", "radioshow", "radioshows", "podcast"}  # fmt: skip


class Name(NamedTuple):
    show: str | None
    date: str | None
    number: int | None
    title: str


def read(text: str, shows: Sequence[str] = (), of_file: bool = False) -> Name:
    """What the name of a file says, or a title. `shows`: whose it is, as far as that is known."""
    text = RATE.sub("", text) if of_file else text
    keys = {names.key(one) for one in shows}
    found = dates.find(text)
    if found is None:
        show, title = None, _without(text, keys)
        number, rest = _number(title) if title != text or of_file else (None, title)
        return Name(None, None, number, rest or title)
    before, after = found.before, found.after
    if not after:  # the date stands last
        number, rest = _number("" if names.key(before) in keys else _without(before, keys))
        return Name(None, found.date, number, rest)
    number, title = _number(after)
    show = before if len(names.key(before)) >= SHORT and names.key(before) not in keys else None
    return Name(show, found.date, number, title)


def _without(text: str, keys: set[str]) -> str:
    """`Harbour Watch - The Last Boat` without the show in front."""
    for found in re.finditer(r"\s+[-–—:]\s+|:\s+", text):
        if names.key(text[: found.start()]) in keys and text[found.end() :].strip():
            return text[found.end() :].strip()
    return text


def _number(text: str) -> tuple[int | None, str]:
    """An episode's number in front of its title, or behind it; and the title without it."""
    if found := FIRST.match(text):
        number, rest = next(filter(None, found.groups())), text[found.end() :].strip(dates.JOIN)
        a_year = found[1] and len(number) == 4 and number[0] in "12"
        if not a_year and (rest or not found[3] or number[0] == "0"):
            return int(number) or None, rest
    if found := LAST.search(text):
        return int(found[1] or found[2]) or None, text[: found.start()].strip(dates.JOIN)
    return None, text


def is_show(name: str) -> bool:
    """Not one that only says that it is old radio, that there are many, or that nobody knows."""
    return not names.nobody(name) and names.key(name) not in NO_SHOW | names.MANY


def of_folders(folders: Sequence[str]) -> str | None:
    """The show by the folders a file lies in, the one it is in last: the nearest that can be the name of one."""
    for folder in reversed(folders):
        name = " ".join(folder.replace("_", " ").split())
        show, _year = show_and_year(name)
        if not WITHIN.fullmatch(name) and names.key(name) not in NO_FOLDER and names.key(show) and is_show(show):
            return show
    return None


def show_and_year(name: str) -> tuple[str, str | None]:
    """`Harbour Watch 1942` is a show and a year: some collections have an album for each."""
    found = YEARS.search(name)
    if not found or not name[: found.start()].strip():
        return name, None
    several = found[0].strip(" ,-–()[]") != found[1]
    return name[: found.start()].strip(dates.JOIN), None if several else found[1]
