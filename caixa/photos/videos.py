"""The videos of the photo library go to the home videos (Istanbul/QVideo, D40 to D44).

A box from before there was a place for videos has them in `Photos/`. `look` says what would move, and changes nothing. `run` moves:

1. what is to move is written down: which videos, what is known of them, and the albums they are in;
2. qvideo moves the files, each checked by its fingerprint, on one disk without a copy. One that the home videos have already, byte
   for byte, is taken out of the photo library. So each video is in one of the two places at every moment;
3. who is in them is known there before the photos forget it, so an identity stays who it is;
4. qfoto lets go of those that are not there any more, with their thumbnails and their places in albums;
5. each album becomes a playlist of its name, with its videos;
6. once no video is left, the photo library takes none in any more.

Stopped at any moment, the step goes on from what was written down. A video and its sidecar say the same to both tools, and so
does its name: only the albums have to be handed over. What the home videos do not know all the same is said at the end.
"""

from __future__ import annotations

import json
import os
from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable, Iterable, Optional

from caixa import photos, requirements, settings, undo
from caixa.box import Box
from caixa.collectors.base import Progress
from caixa.collectors.inputs import InputError
from caixa.collectors.photos import qfoto_errors, size
from caixa.vaults.names import gone, plural
from caixa.video import VIDEO

if TYPE_CHECKING:
    from qfoto.commands import Videos

JOB = "photos-videos"
#: What is to move, until it has: in the box's own folder.
PLAN = "videos-to-move.json"
#: The vault that is made when the box has none for home videos.
NAME = "Home Videos"
PURPOSE = "home"


@dataclass
class _Film:
    """A video of the photo library, and what is to be known of it afterwards."""

    file: str  # its fingerprint
    names: list[str]  # who and what is in it
    taken: Optional[str]
    caption: Optional[str]


@dataclass
class _Album:
    title: str
    note: str
    films: list[str]  # by their paths, in its order
    made: bool = False


@dataclass
class _Plan:
    """What was written down."""

    vault: str
    id: str = ""  # the vault's lasting mark, once it is there: it may get another name
    films: dict[str, _Film] = field(default_factory=dict)  # by their paths in the library
    albums: dict[str, _Album] = field(default_factory=dict)  # by their folders and names


def _file(box: Box) -> Path:
    return box.caixa_dir / PLAN


def _read(box: Box) -> Optional[_Plan]:
    try:
        said = json.loads(_file(box).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return _Plan(
        said["vault"],
        said["id"],
        {path: _Film(**one) for path, one in said["films"].items()},
        {key: _Album(**one) for key, one in said["albums"].items()},
    )


def _write(box: Box, plan: _Plan) -> None:
    file = _file(box)
    new = file.with_name(f"{file.name}.part")
    new.write_text(json.dumps(asdict(plan), ensure_ascii=False), encoding="utf-8")
    os.replace(new, file)


def begun(box: Box) -> bool:
    """Whether the step was stopped, and goes on."""
    return _file(box).is_file()


def forget(box: Box) -> None:
    """The photo library is gone, and what was to move with it."""
    _file(box).unlink(missing_ok=True)


# --- before it ---


def vaults(box: Box) -> list[Path]:
    """The home videos that files can be filed in."""
    found = []
    for vault in VIDEO.vaults(box) if VIDEO.installed else ():
        try:
            about = VIDEO.commands.about(vault)
        except (VIDEO.error, OSError):
            continue
        if about.purpose == PURPOSE and not about.in_place:
            found.append(vault)
    return found


def new_name(box: Optional[Box]) -> str:
    """What a vault that is made for the videos is called: nothing else in the folder is called so."""
    if box is None:
        return NAME
    names = (NAME, *(f"{NAME} {number}" for number in range(2, 1000)))
    return next(one for one in names if not os.path.lexists(VIDEO.root(box) / one))


def look(box: Box) -> dict[str, Any]:
    """What would move, and what stays. Nothing is changed, and no video is read."""
    requirements.check("move the videos", ["qfoto", VIDEO.tool])
    if not photos.there(box):
        raise InputError("This box has no photos yet.")
    held, plan = _videos(photos.root(box)), _read(box)
    from qfoto import commands

    with qfoto_errors():
        clips = commands.about(photos.root(box)).clips
    known = Counter(one.fingerprint for one in held.films)
    offered: list[dict[str, Any]] = []
    for vault in vaults(box):
        there = {one.file for one in VIDEO.commands.videos(vault)}
        offered.append({"name": vault.name, "there": sum(known[one] for one in there)})
    going_on = plan and _vault(box, plan)
    return {
        "videos": len(held.films),
        "size": size(sum(one.bytes for one in held.films)),
        "clips": clips,
        "albums": [
            {"name": title, "videos": len(one.films), "photos": one.photos}
            for one, title in zip(held.albums, _titles(held))
        ],
        "vaults": offered,
        # Where they go: into the one that the step began with, or that has most of them; or into a new one.
        "vault": (
            going_on.name
            if going_on
            else (
                max(offered, key=lambda one: int(one["there"]))["name"]
                if offered
                else new_name(box)
            )
        ),
        "new": not offered,
        "begun": plan is not None,
        "moved": sum(not (photos.root(box) / path).exists() for path in plan.films) if plan else 0,
    }


def _videos(root: Path) -> "Videos":
    from qfoto import commands

    with qfoto_errors():
        return commands.videos(root)


def _titles(held: "Videos") -> list[str]:
    """What the playlist of each album is called: as the album; when there are several of a name, with their folders."""
    names = Counter(one.name for one in held.albums)
    return [
        one.name if names[one.name] == 1 else " / ".join((*one.folders, one.name))
        for one in held.albums
    ]


# --- the step ---


def run(box: Box, name: str, progress: Callable[[Progress], None]) -> dict[str, Any]:
    """Move the videos into the vault that is called `name`, or the one that `look` says, and say what came of it."""
    from caixa.collectors.video import VideoSteps
    from caixa.photos import people as people_in_photos
    from caixa.video import people as people_in_videos

    requirements.check("move the videos", ["qfoto", VIDEO.tool])
    from qfoto import commands

    root, workers = photos.root(box), int(settings.load(box)["workers"])
    steps = VideoSteps(progress)
    steps.say(Progress("opening", message="Looking through the photo library"))
    steps.check()
    _by_no_clock(root, workers, steps)
    plan = _planned(box, name)
    # All that the library knows of who is in them is known in the box.
    people_in_photos.follow(box)
    vault = _vault(box, plan) or VIDEO.root(box) / plan.vault
    new = not VIDEO.is_vault(vault)
    try:
        with VIDEO.errors():
            found = VIDEO.when_free(
                VIDEO.commands.take_in, vault, root, purpose=PURPOSE, move=True, only=[*plan.films], workers=workers,
                progress=steps.of, cancelled=steps.stopped,
            )  # fmt: skip
    finally:  # (what has moved is there, however this ended)
        if new and VIDEO.is_vault(vault):
            VIDEO.drop_empty(vault)
        VIDEO.settle(box, [vault])
        if VIDEO.is_vault(vault):
            plan.id = VIDEO.commands.about(vault).id
            _write(box, plan)
            people_in_videos.follow(box, patient=True)
        with qfoto_errors():
            photos.when_free(commands.let_go, root, [*plan.films])
        _tidy(root, plan.films)
        moved = sum(not (root / path).exists() for path in plan.films)
        if not moved:  # (nothing has begun)
            _file(box).unlink()
    steps.check()
    if not moved:
        raise InputError("None of the videos could be moved.", _stayed(found, len(plan.films)))
    lists = _playlists(box, plan, vault)
    left = _videos(root)
    if not left.films:
        with qfoto_errors():
            photos.when_free(commands.take_videos, root, False)
    warnings = _stayed(found, len(left.films)) + _not_known(plan, vault)
    _file(box).unlink()
    steps.say(Progress("rendering", message="Writing the pages"))
    warnings += prepare(vault, workers, progress)
    return {
        "inserted": 0,
        "updated": 0,
        "unchanged": 0,
        "moved_videos": {
            "vault": vault.name,
            "videos": moved,
            "playlists": lists,
            "left": len(left.films),
        },
        "warnings": warnings,
    }


def _by_no_clock(root: Path, workers: int, steps: Any) -> None:
    """An earlier qfoto filed videos of a camera whose clock was never set under 1904. A scan gives them their names back,
    or the home videos would read that date in them."""
    from qfoto import commands

    if any(one.taken and one.taken < "1905" for one in _videos(root).films):
        with qfoto_errors():
            photos.when_free(commands.scan, root, workers=workers, cancelled=steps.stopped)
        steps.check()


def _planned(box: Box, name: str) -> _Plan:
    """What is to move, written down; or what was, with whatever the library has got since."""
    held, plan = _videos(photos.root(box)), _read(box)
    if plan is None:
        if not held.films:
            raise InputError("The photo library has no videos.")
        offered = [one.name for one in vaults(box)]
        if name and VIDEO.called(box, name) is None and offered:
            raise gone(name)
        plan = _Plan(name if name and offered else look(box)["vault"])
        if offered and plan.vault not in offered:
            raise InputError(
                f"{plan.vault} is not a vault of home videos that files can be filed in."
            )
    for one in held.films:
        nested = (tag.rpartition("|")[2] for tag in one.tags)
        names = dict.fromkeys((*one.people, *one.keywords, *nested))
        plan.films[one.path] = _Film(one.fingerprint, [*names], one.taken, one.caption)
    for album, title in zip(held.albums, _titles(held)):
        key = json.dumps((*album.folders, album.name), ensure_ascii=False)
        there = plan.albums.setdefault(key, _Album(title, album.about or "", []))
        # (What has moved is no longer in the album: it keeps its place.)
        there.films += [one for one in album.films if one not in there.films]
    _write(box, plan)
    return plan


def _vault(box: Box, plan: _Plan) -> Optional[Path]:
    return (VIDEO.same(box, plan.id) if plan.id else None) or VIDEO.called(box, plan.vault)


def _playlists(box: Box, plan: _Plan, vault: Path) -> int:
    """A playlist for each album that has videos which moved; how many there are."""
    here = {one.file: one.fingerprint for one in VIDEO.commands.videos(vault)}
    before = VIDEO.commands.by_person(vault)
    many = 0
    for album in plan.albums.values():
        moved = (plan.films[path].file for path in album.films if path in plan.films)
        films = [here[one] for one in moved if one in here]
        if films and not album.made:
            VIDEO.when_free(VIDEO.commands.add_playlist, vault, album.title, films, note=album.note)
            album.made = True
            _write(box, plan)
        many += album.made
    undo.not_by_a_person(box, VIDEO, vault, before, VIDEO.commands.by_person(vault))
    return many


def _tidy(root: Path, paths: Iterable[str]) -> None:
    """The folders of the library that had nothing but videos."""
    for folder in {(root / path).parent for path in paths}:
        while folder != root and folder.is_dir():
            if any(one.name != ".DS_Store" for one in folder.iterdir()):
                break
            (folder / ".DS_Store").unlink(missing_ok=True)
            folder.rmdir()
            folder = folder.parent


def _stayed(found: Any, left: int) -> list[str]:
    """Why some are still in the photo library."""
    from caixa.vaults.importer import listing

    if not left:
        return []
    said = [
        f"{plural(left, 'video is', 'videos are')} still in the photo library. The step can be done again."
    ]
    if failed := [f"{one.source.name} ({one.reason})" for one in found.of("failed")]:
        said.append(f"Could not be read: {listing(failed)}")
    if other := [one.source.name for one in found.of("skipped") if one.source.exists()]:
        said.append(
            f"The home videos have the same film, but in another file or with something else beside it: {listing(other)}"
        )
    return said


def _not_known(plan: _Plan, vault: Path) -> list[str]:
    """What the library knew of a video, and the home videos do not."""
    from caixa.vaults.importer import listing

    key, here = VIDEO.commands.tag_key, {one.file: one for one in VIDEO.commands.videos(vault)}
    lacking = []
    for path, film in plan.films.items():
        one = here.get(film.file)
        if one is None:
            continue  # (it is in the library, or it was changed since)
        names = {key(name) for name in (*one.people, *one.subjects, *one.tags)}
        said = [name for name in film.names if key(name) not in names]
        if film.taken and not f"{one.date or ''}T{one.time or ''}".startswith(film.taken):
            said.append(f"the date {film.taken.replace('T', ' ')}")
        if film.caption and " ".join(film.caption.split()) != " ".join((one.caption or "").split()):
            said.append("its caption")
        if said:
            lacking.append(f"{Path(path).name} ({', '.join(said)})")
    if not lacking:
        return []
    return [
        f"Of {plural(len(lacking), 'video', 'videos')} the home videos do not know all that the photo library did: {listing(lacking)}"
    ]


def prepare(vault: Path, workers: Optional[int], progress: Callable[[Progress], None]) -> list[str]:
    """The pictures of the videos that are new there."""
    from caixa.collectors.video import Video, VideoSteps

    steps = VideoSteps(progress)
    return Video().prepare(vault, workers, steps)


__all__ = ["JOB", "NAME", "begun", "forget", "look", "new_name", "run", "vaults"]
