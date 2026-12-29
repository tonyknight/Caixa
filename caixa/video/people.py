"""Who and what is in the box's home videos (Istanbul/QVideo, D33, D34).

`take` gives each tag of the home videos its place among the box's found names (source `video_tag`):

- one that is an identity's name, or one of its other names, is that identity's by itself, the owner's included; a name two
  identities share is neither's;
- one that a file has in a field for people, or that the owner calls a person on the page of the videos, is a person: it becomes an
  identity by itself, as a name in the photos does;
- one that the owner calls a subject is kept without an identity. The answer is in the vaults, wherever it was given;
- any other may be anything, so it waits in Names to match, once, however many videos and vaults have it.

A keyword in a file is a subject, unless an identity is called so, and is not asked about. Nobody the owner removed from the box
comes back. What was decided about a name holds (`caixa.identities.media`). Artists have no part in this: a vault for entertainment
has no tags (D8).

`write` tells each vault who is who: its people file has every identity that is in it, with one name, its other names and its page,
and the way back to the box. What was answered in one vault holds in the others.
"""

from __future__ import annotations

import sqlite3
import threading
import traceback
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Iterator, Optional
from urllib.parse import quote

from caixa import undo
from caixa.box import Box
from caixa.identities import fold, media
from caixa.identities.names import PHOTOS, VIDEOS
from caixa.vaults import INDEX, pages
from caixa.vaults.names import plural
from caixa.video import VIDEO


def _key(name: str) -> str:
    """A name as qvideo compares them."""
    return str(VIDEO.commands.tag_key(name))


_ONE_AT_A_TIME = threading.Lock()

MEDIUM = media.Medium(VIDEOS, "videos", _key)


def _open(box: Box) -> Iterator[tuple[Path, Optional[list[Any]]]]:
    """Each vault of the box with its tags, those of the most videos first; None for one that cannot be read."""
    if not VIDEO.there(box) or not VIDEO.installed:
        return
    for vault in VIDEO.vaults(box):
        try:
            yield vault, VIDEO.commands.tags(vault)
        except (VIDEO.error, OSError):
            yield vault, None


@dataclass
class _Name:
    """A name as files have it, and what all the vaults say of it."""

    name: str
    shown: str  # as the vault calls whoever it is
    others: list[str] = field(
        default_factory=list
    )  # other names of the same one, as the vault has it
    owner: str = ""  # what the owner says it is, `person` or `subject`
    person: bool = False  # a file says so
    keyword: bool = True  # a file says it is a subject, and nothing else is said of it
    ours: bool = False  # a people file says who it is


def _names(vaults: Iterable[list[Any]]) -> dict[str, _Name]:
    found: dict[str, _Name] = {}
    for tag in (tag for tags in vaults for tag in tags):
        for name in tag.names:
            one = found.setdefault(fold(name), _Name(" ".join(name.split()), tag.name))
            one.others += [other for other in (tag.name, *tag.names) if other != name]
            if (
                tag.said_by == "owner" and one.owner != "person"
            ):  # (a person in one vault is no subject in another)
                one.owner = tag.kind
            one.person |= (tag.kind, tag.said_by) == ("person", "file")
            one.keyword &= tag.kind == "subject"
            one.ours |= tag.said_by == "program"
    return found


def take(box: Box) -> bool:
    """Give every tag its place (see the module text); whether that changed anything."""
    if not box.master_path.exists() or VIDEO.there(box) and not VIDEO.installed:
        return False
    vaults = [tags for _, tags in _open(box)]
    said = _names(tags for tags in vaults if tags is not None)
    with box.master(read_only=True) as master:
        if not said and not media.found(master, MEDIUM):
            return False
    changed = False
    with box.master() as master:
        rows = media.found(master, MEDIUM)
        if None not in vaults:  # (else nobody knows what is gone)
            gone = [row for key, row in rows.items() if key not in said and not row["decided_at"]]
            media.forget(master, MEDIUM, gone)
            changed = bool(gone)
        removed, known = media.removed(box, MEDIUM), media.Known(master, MEDIUM)
        photographed = media.found(master, MEDIUM._replace(source=PHOTOS))
        for key, one in said.items():
            row = rows.get(key)
            before = (
                (row["status"], row["person_id"], bool(row["decided_at"]))
                if row is not None
                else None
            )
            if one.owner == "subject":
                if before != ("tag", None, True):
                    media.release(master, MEDIUM, row)
                    media.keep(master, MEDIUM, one.name, "tag", None, decided=True)
                    changed = True
                continue
            if before is not None and (before[1] is not None or before[2]):
                if before[0] != "tag" or one.owner != "person":
                    continue
                row = None  # (it was a subject, and the owner says now that it is a person)
            # What the owner decided about a name in the photos holds for the videos that are new here, too.
            decided = photographed.get(key) if row is None else None
            if decided is None or not decided["decided_at"]:
                decided = None
            elif decided["person_id"] is None and one.owner != "person":
                media.keep(master, MEDIUM, one.name, "tag", None, decided=True)
                changed = True
                continue
            # Who a vault says is the same counts when a person said it, and else the first time the name is seen.
            certain = one.person or one.owner == "person"
            group = one.others if certain or row is None else []
            person = decided["person_id"] if decided is not None else None
            if person is None:
                person = next(
                    (
                        whose
                        for name in (one.name, *group)
                        if (whose := known.whose(name)) is not None
                    ),
                    None,
                )
            if person is None and one.keyword:
                if row is not None:
                    media.forget(master, MEDIUM, [row])
                    changed = True
                continue
            out = {_key(name) for name in (one.name, one.shown)} & removed
            if person is None and not out and (certain or one.ours and row is None):
                person = known.make(one.shown)
            if person is not None:
                for name in dict.fromkeys((one.name, *group)):
                    known.call(person, name)
            now = ("matched" if person is not None else "tag" if out else "pending", person, False)
            if before != now:
                media.keep(master, MEDIUM, one.name, now[0], person)
                changed = True
        master.commit()
    return changed


def write(box: Box) -> bool:
    """Tell the vaults who is who, what is a subject, and where the way back leads; whether one of them did not know it yet."""
    changed = False
    commands = VIDEO.commands
    back = commands.Back(box.name, INDEX)
    for vault, tags in _open(box):
        if tags is None:
            continue
        with box.master(read_only=True) as master:
            everyone = media.listed(
                master, MEDIUM, [" ".join(name.split()) for tag in tags for name in tag.names]
            )
            subjects = {
                key
                for key, row in media.found(master, MEDIUM).items()
                if row["status"] == "tag" and row["decided_at"]
            }
        new = [
            tag.name
            for tag in tags
            if tag.said_by != "owner" and tag.kind != "subject" and fold(tag.name) in subjects
        ]
        if new:
            before = commands.by_person(vault)
            commands.say(vault, subjects=new)
            undo.not_by_a_person(box, VIDEO, vault, before, commands.by_person(vault))
            changed = True
        people = commands.People(
            tuple(commands.Person(name, others, _page(box, name)) for name, others in everyone),
            back,
        )
        if commands.read_people(vault) != people:
            commands.write_people(vault, people.people, back)
            changed = True
    return changed


def follow(box: Box, patient: bool = False) -> bool:
    """After an import or a change to people, or to what is said of tags; whether it changed anything about the box's people. What it
    follows is done, so nothing about the videos may stop it: when another job has a vault, that one brings it up to date as it ends,
    or it is waited for a while (`patient`)."""
    changed = False
    try:
        with _ONE_AT_A_TIME:  # (a job and a change to people: the later one knows more)
            for _ in range(
                3
            ):  # (once a vault is told, a file may have the say about a tag again, and that is followed)
                changed |= take(box)
                if not (VIDEO.when_free(write, box) if patient else write(box)):
                    break
    except VIDEO.commands.Busy:
        pass
    except (VIDEO.error, OSError, sqlite3.Error):
        traceback.print_exc()  # (to the log)
    return changed


def answer(box: Box, name: str, subject: bool) -> None:
    """Whether this tag is a subject, as the owner said it in Names to match: kept in every vault that has it. That it is none
    takes back what was said there before."""
    for vault, tags in _open(box):
        for tag in tags or ():
            if fold(name) not in map(fold, tag.names):
                continue
            is_one = (tag.kind, tag.said_by) == ("subject", "owner")
            if subject and not is_one:
                VIDEO.when_free(VIDEO.commands.say, vault, subjects=[name])
            elif is_one and not subject:
                VIDEO.when_free(VIDEO.commands.say, vault, unanswered=[tag.name])


def forget(box: Box) -> None:
    """Drop what the vaults' own files say of who is who. (What the owner answered on the page of the videos is theirs, and stays.)"""
    for vault, tags in _open(box):
        if tags is not None:
            VIDEO.when_free(
                VIDEO.commands.write_people, vault, [], VIDEO.commands.Back(box.name, INDEX)
            )


def waiting(box: Box) -> list[str]:
    """What an import says of the tags that wait to be answered."""
    with box.master(read_only=True) as master:
        [(many,)] = master.connection.execute(
            "SELECT count(*) FROM found_names WHERE source = ? AND status = 'pending'", (VIDEOS,)
        )
    if not many:
        return []
    waits = plural(many, "name in the videos waits", "names in the videos wait")
    return [
        f"{waits} in Names to match, for you to say who or what {'it is' if many == 1 else 'they are'}."
    ]


def tell(box: Box, found: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Found names as Names to match shows them: one from the videos says in how many it is (`items`), leads to them (`gallery`)
    and shows one of them (`still`), both from the box."""
    ours = {fold(one["name"]): one for one in found if one["source"] == VIDEOS}
    for vault, tags in _open(box) if ours else ():
        for tag in tags or ():
            for one in [ours[key] for name in tag.names if (key := fold(name)) in ours]:
                one["items"] += tag.videos
                if "gallery" not in one:
                    one["gallery"] = (
                        f"{pages.address(VIDEO, vault.name)}&{tag.link.partition('#')[2]}"
                    )
                if tag.still and not one.get("still"):
                    one["still"] = quote(f"{vault.relative_to(box.root).as_posix()}/{tag.still}")
    return found


def on_pages(box: Box) -> dict[str, list[dict[str, Any]]]:
    """`{an identity's name: their videos}`, as groups of links of their page (`chattr.pages._page_links`), one for each vault
    they are in: addresses are from the box, and nothing is copied."""
    if not VIDEO.there(box) or not VIDEO.installed:
        return {}
    found: dict[str, list[dict[str, Any]]] = {}
    try:
        names = whose(box)
    except sqlite3.Error:  # an older database
        return {}
    for vault in VIDEO.vaults(box) if names else ():
        try:
            seen = VIDEO.commands.appearances(vault)
        except (VIDEO.error, OSError):
            continue
        page, inside = pages.address(VIDEO, vault.name), vault.relative_to(box.root).as_posix()
        for one in seen:
            name = next((names[fold(name)] for name in one.names if fold(name) in names), None)
            if name is None or any(group["vault"] == vault.name for group in found.get(name, ())):
                continue  # (kept as a tag; or the vault is yet to be told who is who)
            found.setdefault(name, []).append({
                "group": "Videos",
                "vault": vault.name,
                "source": "Video",
                "linked": "Videos they are in",
                "links": [
                    {"label": plural(day.videos, "video", "videos"), "items": day.videos, "date": day.date,
                     "href": f"{page}&{day.link.partition('#')[2]}"}
                    for day in one.days
                ],
                "pictures": [
                    {"src": f"{inside}/{video.still}", "href": f"{page}&{video.link.partition('#')[2]}",
                     "label": video.title or video.caption or "", "date": video.date or "", "video": True}
                    for video in one.latest if video.still
                ],
                "all": {
                    "label": f"See all {plural(sum(day.videos for day in one.days), 'video', 'videos')}",
                    "href": f"{page}&{one.link.partition('#')[2]}",
                },
            })  # fmt: skip
    for groups in found.values():
        for group in (
            groups if len(groups) > 1 else ()
        ):  # (each vault has a page of its own, so it is said which it is)
            group["group"] = f"Videos in {group['vault']}"
            for link in group["links"]:
                link["note"] = group["vault"]
    return found


def whose(box: Box) -> dict[str, str]:
    """`{a name in the videos, folded: the name of the identity it is}`."""
    return media.whose(box, MEDIUM)


def _page(box: Box, name: str) -> Optional[str]:
    """An identity's page, from a vault; None while there is none."""
    from caixa.documents.pages import person_page

    page = person_page(name)
    return quote(f"../../{page}", safe="/()") if (box.root / page).is_file() else None


__all__ = ["answer", "follow", "forget", "on_pages", "take", "tell", "waiting", "whose", "write"]
