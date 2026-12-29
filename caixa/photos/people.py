"""Who is in the box's photos (Phase1-QfotoIntegration, D9 to D12).

`take` gives each name in the photos an identity of the box. A name that is an identity's, or one of its
other names, is that identity's by itself, the owner's included; a name two identities share is neither's.
**Any other becomes an identity by itself**, in the category one of its nested tags names (`People|Family|Ana
Silva`). Each name is a found name (`found_names`, source `photo_person`), so what was decided about it
holds: merged, renamed, matched elsewhere or kept as a tag. Nobody the owner removed from the box comes back.

What this does as the home videos do it, too, is in `caixa.identities.media`.

`write` tells the library who is who: `Photos/.qfoto/people.yaml` holds each identity that is in the photos,
with one name, its other names and its page, and the gallery's way back to the box.

`faces` is the picture that stands for each identity: the face the owner chose, or the largest (D16).

`on_pages` is what an identity's page and tile show of their photos (D14, D15): the latest as qfoto's own
thumbnails, a link to all of them, and one entry for each day, which leads to that day's.
"""

from __future__ import annotations

import sqlite3
import traceback
from collections import defaultdict
from pathlib import PurePosixPath
from typing import TYPE_CHECKING, Any, Iterable, Optional
from urllib.parse import quote

from caixa import photos, requirements
from caixa.box import Box
from caixa.identities import fold, media
from caixa.identities.names import PHOTOS
from caixa.master import SORTED

if TYPE_CHECKING:
    from qfoto.commands import Face, Someone

INDEX = "../index.html"  # the box's, as the gallery links to it
#: What a level of a nested tag may be, to say the category of a person new to the box.
_CATEGORIES = {fold(name): key for key, name in SORTED.items()} | {"unrecognized": "unrecognized"}


def named(box: Box, all_faces: bool = False) -> Optional[list["Someone"]]:
    """Everyone the photos name; None when there are none, or they cannot be asked."""
    if not photos.there(box) or requirements.missing(["qfoto"]):
        return None
    from qfoto import commands

    try:
        return commands.people(photos.root(box), None if all_faces else 12)
    except (commands.QfotoError, OSError):
        return None


def _key(name: str) -> str:
    """A name as qfoto compares them."""
    from qfoto.commands import Person

    return str(Person(name).keys[0])


MEDIUM = media.Medium(PHOTOS, "photos", _key)


def _category(tags: Iterable[str]) -> Optional[str]:
    for tag in tags:  # (the one on most of their photos first)
        for level in tag.split("|")[:-1]:
            if fold(level) in _CATEGORIES:
                return _CATEGORIES[fold(level)]
    return None


def take(box: Box) -> None:
    """Give every name in the photos its identity (see the module text)."""
    said = named(box)
    if said is None:
        return
    from qfoto import commands

    listed, _ = commands.read_people(photos.root(box))
    groups = {key: one for one in listed for key in one.keys}
    removed = media.removed(box, MEDIUM)
    with box.master() as master:
        known = media.Known(master, MEDIUM)
        rows = media.found(master, MEDIUM)
        here = {fold(name) for someone in said for name in someone.names}
        media.forget(master, MEDIUM, [row for key, row in rows.items() if key not in here])
        for someone in said:
            for name in (" ".join(one.split()) for one in someone.names):
                row = rows.get(fold(name))
                if row is not None and (row["person_id"] is not None or row["decided_at"]):
                    continue
                # What the library's own file says of a name counts the first time the name is seen.
                group = groups.get(_key(name)) if row is None else None
                person = known.whose(name)
                for other in group.names if group and person is None else ():
                    person = person or known.whose(other)
                if group and person is None:
                    person = known.whose(group.name)
                gone = {_key(name), *([_key(group.name)] if group else [])} & removed
                if person is None and not gone:
                    person = known.make(group.name if group else name, _category(someone.tags))
                if person is not None:
                    for other in (name, *(group.names if group else ())):
                        known.call(person, other)
                media.keep(master, MEDIUM, name, "tag" if person is None else "matched", person)
                rows[fold(name)] = {"person_id": person, "decided_at": None}
        master.commit()


def write(box: Box) -> None:
    """Tell the library who is who, and where the gallery's way back leads."""
    said = named(box)
    if said is None:
        return
    from qfoto import commands
    from qfoto.commands import Back, Person

    with box.master(read_only=True) as master:
        everyone = media.listed(master, MEDIUM, [name for someone in said for name in someone.names])
    listed = [Person(shown, others, _page(box, shown)) for shown, others in everyone]
    back = Back(box.name, INDEX)
    if commands.read_people(photos.root(box)) != (tuple(listed), back):
        commands.write_people(photos.root(box), listed, back)


def follow(box: Box) -> None:
    """After a change to people, or once pages were drawn. What it follows is done, so nothing about the
    photos may stop it: when another job has the library, that one brings it up to date as it ends."""
    if not photos.there(box) or requirements.missing(["qfoto"]):
        return
    from qfoto.commands import Busy, QfotoError

    try:
        take(box)
        write(box)
    except Busy:
        return
    except (QfotoError, OSError, sqlite3.Error):
        traceback.print_exc()  # (to the log)


def forget(box: Box) -> None:
    """Drop what the library's own file says of who is who."""
    if not photos.there(box) or requirements.missing(["qfoto"]):
        return
    from qfoto import commands

    commands.write_people(photos.root(box), [], commands.Back(box.name, INDEX))


def tell(box: Box, found: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Found names as Names to match shows them: one from the photos says in how many it is (`items`), and
    leads to them (`gallery`, from the box)."""
    if any(one["source"] == PHOTOS for one in found):
        theirs = {fold(name): one for one in named(box) or [] for name in one.names}
        for one in found:
            someone = theirs.get(fold(one["name"])) if one["source"] == PHOTOS else None
            if someone is not None:
                one["items"] = someone.photos
                one["gallery"] = f"{photos.FOLDER}/{someone.gallery}"
    return found


def _whose(box: Box) -> dict[str, str]:
    return media.whose(box, MEDIUM)


def _cut(box: Box, all_of_them: bool = False) -> dict[str, list["Face"]]:
    """`{an identity's name: their faces}`, the largest first: a few of each, or every one."""
    said = named(box, all_of_them)
    if not said:
        return {}
    try:
        whose = _whose(box)
    except sqlite3.Error:  # an older database, before the photos
        return {}
    found: dict[str, dict[tuple[str, str], Face]] = defaultdict(dict)
    for one in said:
        name = next((whose[fold(n)] for n in one.names if fold(n) in whose), None)
        for face in one.faces if name is not None else ():
            found[str(name)].setdefault((face.mark, face.name), face)  # (in two folders, when two tags name them)
    return {name: sorted(cuts.values(), key=lambda face: -face.pixels) for name, cuts in found.items()}


def _chosen(box: Box) -> dict[str, Optional[tuple[str, str]]]:
    """The faces the owner chose, by the identity's name (`Master.faces`)."""
    try:
        with box.master(read_only=True) as master:
            known = {person.id: person.name for person in master.people()}
            return {known[person]: face for person, face in master.faces().items()}
    except (OSError, sqlite3.Error):  # an older database, opened read-only
        return {}


def faces(box: Box) -> dict[str, str]:
    """`{an identity's name: the picture of their face}`, from the box: the one the owner chose, or the
    largest. Nothing for whoever has none, or is to be shown by their initials."""
    if not photos.there(box):
        return {}
    chosen = _chosen(box)
    found = {}
    for name, cuts in _cut(box, any(chosen.values())).items():
        if name in chosen and chosen[name] is None:
            continue
        # (One that was chosen and is gone from the photos: the largest, until it is back.)
        for face in sorted(cuts, key=lambda face: (face.mark, face.name) != chosen.get(name)):
            file = f"{photos.FOLDER}/{face.file}"
            if (box.root / file).is_file():
                found[name] = file
                break
    return found


def faces_of(box: Box, name: str) -> dict[str, Any]:
    """Every face of an identity to choose from, the largest first, and which is chosen: `photo` and `name`
    of one, `initials`, or neither (the largest)."""
    chosen = _chosen(box)
    mine = chosen.get(name)
    return {
        "faces": [
            {"file": f"{photos.FOLDER}/{face.file}", "photo": face.mark, "name": face.name,
             "label": PurePosixPath(face.file).stem}
            for face in _cut(box, True).get(name, [])
        ],
        "chosen": {"photo": mine[0], "name": mine[1]} if mine else None,
        "initials": name in chosen and mine is None,
    }  # fmt: skip


def on_pages(box: Box) -> dict[str, dict[str, Any]]:
    """`{an identity's name: their photos}`, as a group of links of their page (`chattr.pages._page_links`):
    addresses are from the box, and nothing is copied."""
    if not photos.there(box) or requirements.missing(["qfoto"]):
        return {}
    from qfoto import commands

    try:
        seen = commands.appearances(photos.root(box))
        whose = _whose(box)
    except (commands.QfotoError, OSError, sqlite3.Error):
        return {}
    found: dict[str, dict[str, Any]] = {}
    for one in seen:
        name = next((whose[fold(n)] for n in one.names if fold(n) in whose), None)
        if name is None or name in found:  # (kept as a tag; or the library is yet to be told who is who)
            continue
        found[name] = {
            "group": "Photos",
            "source": "Photos",
            "linked": "Photos they are in",
            "links": [
                {"label": _how_many(day.photos, day.videos), "items": day.photos + day.videos,
                 "date": day.date, "href": f"{photos.FOLDER}/{day.gallery}"}
                for day in one.days
            ],
            "pictures": [
                {"src": f"{photos.FOLDER}/{photo.small}", "href": f"{photos.FOLDER}/{photo.link}",
                 "label": photo.caption or "", "date": (photo.taken or "")[:10], "video": photo.kind == "video"}
                for photo in one.latest if photo.small
            ],
            "all": {
                "label": f"See all {_how_many(*(sum(n) for n in zip(*((d.photos, d.videos) for d in one.days))))}",
                "href": f"{photos.FOLDER}/{one.gallery}",
            },
        }  # fmt: skip
    return found


def _how_many(pictures: int, videos: int) -> str:
    said = [
        f"{n:,} {what}{'' if n == 1 else 's'}" for n, what in ((pictures, "photo"), (videos, "video")) if n
    ]
    return " and ".join(said)


def _page(box: Box, name: str) -> Optional[str]:
    """An identity's page, from the library; None while there is none."""
    from caixa.documents.pages import person_page

    page = person_page(name)
    return quote(f"../{page}", safe="/()") if (box.root / page).is_file() else None


__all__ = ["INDEX", "faces", "faces_of", "follow", "forget", "named", "on_pages", "take", "tell", "write"]
