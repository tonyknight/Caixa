"""What is known of a video: what its name says, then what is written in it, then its folder (Schema, section 5).

The first that says something is used. What another says differently is kept beside it, and so is where each value
came from.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from typing import Any, Iterable, Sequence

from qvideo import called, names
from qvideo.answers import Answers
from qvideo.called import Home
from qvideo.dates import Date
from qvideo.metadata import Said, Tagged, Written, key
from qvideo.words import words

NAME, FOLDER = "file name", "folder"


@dataclass(frozen=True)
class Credit:
    role: str  # artist, guest
    name: str


@dataclass(frozen=True)
class Tag:
    name: str
    said_as: str | None = None  # person, subject; None: the file's name, which does not say
    category: str | None = None


@dataclass
class Known:
    """Everything the database keeps of what a video is."""

    values: dict[str, Any] = field(default_factory=dict)  # by the columns of cx_video
    credits: list[Credit] = field(default_factory=list)
    genres: list[str] = field(default_factory=list)
    tags: list[Tag] = field(default_factory=list)
    sources: dict[str, str] = field(
        default_factory=dict
    )  # by a column, or artist, guest, tag, genre
    conflicts: dict[tuple[str, str], str] = field(default_factory=dict)  # by that and the source
    error: str | None = None  # why what is written in it could not be read

    def of(self, role: str) -> list[str]:
        return [one.name for one in self.credits if one.role == role]

    def choose(self, column: str, said: Iterable[Said], text: bool = False) -> Any:
        """The first of these; and those that say something else are kept."""
        found = None
        for one in said:
            if one.value is None or one.value == "":
                continue
            if found is None:
                found = one.value
                self.values[column], self.sources[column] = one.value, one.source
            elif not _alike(found, one.value) if text else found != one.value:
                self.conflicts.setdefault((column, one.source), str(one.value))
        return found


def _alike(one: Any, other: Any) -> bool:
    return bool(words(str(one)) == words(str(other)))


def know(
    centre: str, stem: str, written: Written, folders: Sequence[str], answers: Answers | None = None
) -> Known:
    """`stem`: the file's name without its ending; `folders`: those it came from, the nearest first,
    and last the one that was brought."""
    known = Known(error=written.error)
    if centre == "artist":
        _entertainment(known, stem, written, folders, answers or Answers())
    else:
        _home(known, stem, written, folders)
    known.choose("cx_caption", written.values.get("cx_caption", ()), text=True)
    known.choose("cx_place", written.values.get("cx_place", ()), text=True)
    known.choose("cx_stars", written.values.get("cx_stars", ()))
    for one in written.values.get("position", ())[:1]:
        for column, value in zip(("cx_latitude", "cx_longitude", "cx_altitude"), one.value):
            known.choose(column, [Said(value, one.source)])
    for one in written.values.get("camera", ())[:1]:
        for column, value in zip(("cx_camera_make", "cx_camera_model"), one.value):
            known.choose(column, [Said(value, one.source)])
    return known


# --- entertainment ---------------------------------------------------------------------------------


def _entertainment(
    known: Known, stem: str, written: Written, folders: Sequence[str], answers: Answers
) -> None:
    said = called.entertainment(stem)
    inside = [
        (who, one.source) for one in written.values.get("artist", ()) if (who := _who(one.value))
    ]
    folder = called.artist_of(folders[:-1])  # (the one that was brought says nothing of an artist)
    places: list[tuple[list[Credit], str]] = []
    if said.artist:
        places.append(([Credit("artist", said.artist)], NAME))
    places += inside
    if folder:
        places.append(([Credit("artist", folder)], FOLDER))
    titles = [Said(said.title, NAME)]
    for one in written.values.get("cx_title", ()):
        title, guests = names.guests(one.value, title=True)
        titles.append(Said(title, one.source))
        if not said.title and len(titles) == 2 and guests:
            said.guests += [name for name in guests if name not in said.guests]
    known.choose("cx_title", [*titles, Said(said.own, NAME)] if not any(one.value for one in titles) else titles, text=True)  # fmt: skip
    if places:
        credits, source = places[0]
        known.credits, known.sources["artist"] = list(credits), source
        for other, place in places[1:]:
            theirs = [one.name for one in other if one.role == "artist"]
            if {names.key(one) for one in theirs} != {names.key(one) for one in known.of("artist")}:
                known.conflicts.setdefault(("artist", place), "; ".join(theirs))
    known.credits += [Credit("guest", one) for one in said.guests]
    known.credits = _divided(known.credits, answers)
    if known.of("guest"):
        known.sources["guest"] = NAME if said.guests else known.sources["artist"]
    dates = [one for one in written.values.get("cx_date", ()) if called.may_be(int(one.value[:4]))]
    if said.date:  # (of a year, another place may know the day: that is no other year)
        dates = [one for one in dates if not one.value.startswith(said.date)]
    known.choose("cx_date", [Said(said.date, NAME), *dates])
    if said.notes:
        known.values["cx_note"], known.sources["cx_note"] = ", ".join(said.notes), NAME
    for one in written.values.get("genre", ())[:1]:
        known.genres = list({names.key(genre): genre for genre in one.value}.values())
        known.sources["genre"] = one.source


def _who(said: Iterable[str]) -> list[Credit]:
    """The artists a tag names, and their guests."""
    found = []
    for name in said:
        who, guests = names.guests(name)
        if someone := called.someone(who):
            found.append(Credit("artist", someone))
        found += [Credit("guest", one) for one in guests]
    return found if any(one.role == "artist" for one in found) else []


def _divided(credits: Iterable[Credit], answers: Answers) -> list[Credit]:
    """Each once; and a name that the owner says stands for several gives way to those."""
    found: dict[str, Credit] = {}
    for credit in credits:
        for name in answers.who(credit.name) or [credit.name]:
            found.setdefault(answers.key(name), Credit(credit.role, name))
    return list(found.values())


# --- home videos --------------------------------------------------------------------------------------


def _home(known: Known, stem: str, written: Written, folders: Sequence[str]) -> None:
    said = called.home(stem)
    known.choose("cx_title", [Said(said.title, NAME), *written.values.get("cx_title", ())], text=True)  # fmt: skip
    _when(known, said, written.dates, called.date_of(folders))
    found: dict[str, Tag] = {key(one): Tag(one) for one in said.tags}
    for tagged in written.tags:
        _add(found, tagged)
    known.tags = list(found.values())
    if known.tags:
        known.sources["tag"] = NAME if said.tags else written.tags[0].source


def _add(found: dict[str, Tag], tagged: Tagged) -> None:
    """What a field says a tag is counts for the same tag in the file's name."""
    before = found.get(key(tagged.name))
    name = tagged.name if before is None else before.name
    found[key(tagged.name)] = Tag(name, tagged.said_as, tagged.category)


def _when(known: Known, said: Home, inside: Sequence[Said], folder: Date | None) -> None:
    """The date (Rules, section 6): in the name; else what a camera wrote, unless the folder says an earlier year."""
    first: Said | None = None
    if said.date is not None:
        first = Said(said.date, NAME)
    elif folder is not None and (not inside or folder.year < inside[0].value.year):
        first = Said(folder, FOLDER)
    if first is None:
        if not inside:
            return
        first, inside = inside[0], inside[1:]
    fuller = next((one for one in inside if _goes_on(first.value, one.value)), None)
    date: Date = fuller.value if fuller else first.value
    others = [one for one in inside if one is not fuller]
    known.values["cx_date"] = day = date.whole[:10]
    known.sources["cx_date"] = first.source if first.value.whole[:10] == day else fuller.source if fuller else ""  # fmt: skip
    if date.hour is not None:
        known.values["cx_time"] = date.whole[11:]
        same = first.value.whole == date.whole
        known.sources["cx_time"] = first.source if same or not fuller else fuller.source
        if date.offset:
            known.values["cx_utc_offset"] = date.offset
            known.sources["cx_utc_offset"] = fuller.source if fuller else first.source
    for one in others:
        if not day.startswith(one.value.whole[:10]) and not one.value.whole.startswith(day):
            known.conflicts.setdefault(("cx_date", one.source), one.value.whole.replace("T", " "))


def _goes_on(date: Date, other: Date) -> bool:
    """Whether the second says the same as the first, as far as that goes, and more."""
    one, two = replace(date, fraction=None), replace(other, fraction=None)
    more = len(two.whole) > len(one.whole) or two.offset and not one.offset
    return bool(more) and re.match(re.escape(one.whole) + r"(?!\d)", two.whole) is not None
