"""qfoto for other programs: what its commands do, and who is in the photos, as Python calls (D27).

These names, what they take and what they give back are promises: `docs/Using qfoto from another
program.md` says what each means and how a change would be announced. Every call takes the Master
Folder first, opens the library and closes it again, prints nothing, and raises `QfotoError` with a
sentence for the person when something is theirs to put right (`Busy` when another qfoto is at work).
"""

from __future__ import annotations

import json
from collections import defaultdict
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any
from urllib.parse import quote

from qfoto import config, copying, exiftool, giving, index, intake, keeping, live, serve, streets
from qfoto import thumbnails
from qfoto import people as people_file
from qfoto import rebuild as again
from qfoto import scan as scanning
from qfoto.copying import Copied
from qfoto.errors import Busy, QfotoError
from qfoto.faces import LIST as FACES
from qfoto.giving import Album, Film, Videos
from qfoto.intake import NO_VIDEOS, Outcome, Result
from qfoto.library import FOLDER, Library, language_found
from qfoto.nested import SEPARATOR
from qfoto.people import Back, Person
from qfoto.scan import Report
from qfoto.serve import Server

__all__ = [
    "NO_VIDEOS",
    "About", "Album", "Appearances", "Back", "Busy", "Copied", "Day", "Face", "Film", "Outcome", "Page", "Person", "Photo",
    "QfotoError", "Report", "Result", "Server", "Someone", "Videos", "about", "appearances", "change_albums", "came_in",
    "copy_library", "gallery_page", "keep", "let_go", "maps", "people", "photos_of", "put_back", "read_people", "rebuild", "scan",
    "take_in", "take_videos", "videos", "write_people",
]  # fmt: skip

Progress = Callable[[int, int, str], None]  # how many are done, of how many, and the last one
Cancelled = Callable[[], bool]  # asked after every few photos; True ends the work there
MANY = 12  # faces said of each person


def _never() -> bool:
    return False


# --- the commands ---


def take_in(
    root: Path | str,
    source: Path | str,
    *,
    move: bool | None = None,
    videos: bool | None = None,
    dry_run: bool = False,
    workers: int | None = None,
    progress: Progress | None = None,
    cancelled: Cancelled = _never,
    **settings: Any,
) -> Result:
    """`qfoto import`: take in every photo and video of a folder, each only once. `move`: remove each
    original once its copy is checked (else as the library is set). `videos`: whether videos are taken in
    too, or only the clips of Live Photos (else as the library is set; a new one is set so). `settings`
    are for a new library, made when there is none: `time_zone`, `month_language`, and the others of
    `library.yaml`."""
    if dry_run:
        return intake.dry_run(
            *(root, source),
            move=move,
            videos=videos,
            workers=workers,
            progress=progress,
            cancelled=cancelled,
            **({} if Library.exists(Path(root)) else settings),
        )
    if videos is not None:
        settings["videos"] = videos
    exiftool.find()  # before a library is made: without it there is nothing to put in one
    with _library(Path(root), settings) as library:
        return intake.take_in(
            *(library, source),
            move=move,
            videos=videos,
            workers=workers,
            progress=progress,
            cancelled=cancelled,
        )


def scan(
    root: Path | str,
    *,
    workers: int | None = None,
    progress: Progress | None = None,
    cancelled: Cancelled = _never,
    **settings: Any,
) -> Report:
    """`qfoto scan`: bring the library in step with its files. In a folder that has no library, one is
    made of the photos there, and none is moved."""
    if not Path(root).is_dir():
        raise QfotoError(f"There is no folder {root}.")
    exiftool.find()
    with _library(Path(root), settings) as library:
        return scanning.scan(library, workers=workers, progress=progress, cancelled=cancelled)


def rebuild(
    root: Path | str,
    *,
    workers: int | None = None,
    progress: Progress | None = None,
    cancelled: Cancelled = _never,
) -> Report:
    """`qfoto rebuild`: make the database again from the photos, when it is lost or broken."""
    return again.rebuild(root, workers=workers, progress=progress, cancelled=cancelled)


def maps(
    root: Path | str,
    again: bool = False,
    source: str | None = None,
    *,
    workers: int | None = None,
    progress: Progress | None = None,
    cancelled: Cancelled = _never,
) -> streets.Report:
    """`qfoto maps`: download the street maps that are missing of where the photos were taken; with
    `again`, all of them. The library is to have them from then on (`street_maps`)."""
    with Library.open(root) as library:
        streets.want(library)
        try:
            return streets.update(
                library,
                again=again,
                source=source,
                workers=workers,
                progress=progress,
                cancelled=cancelled,
            )
        finally:
            with index.keeping(library):
                pass  # the gallery is to know of them


def _library(root: Path, settings: dict[str, Any]) -> Library:
    if Library.exists(root):
        return Library.open(root)
    if root.is_dir():
        settings.setdefault("month_language", language_found(root) or "en")
    return Library.create(root, **settings)


# --- a whole library ---


def copy_library(
    source: Path | str,
    root: Path | str,
    *,
    move: bool = False,
    dry_run: bool = False,
    workers: int | None = None,
    progress: Progress | None = None,
    cancelled: Cancelled = _never,
) -> Copied:
    """Bring the library in `source` to `root`, as it is: photos, albums, thumbnails, faces and maps, each
    file checked and none read again. `root` has nothing in it. With `move` the folder is renamed, or, to
    another disk, each original deleted once its copy is checked. Stopped, it is no library yet, and the
    same call goes on. With `dry_run`, only says what would come."""
    exiftool.find()
    return copying.copy_library(
        Path(source),
        Path(root),
        move=move,
        dry_run=dry_run,
        workers=workers,
        progress=progress,
        cancelled=cancelled,
    )


# --- videos, for a program that keeps them itself ---


def take_videos(root: Path | str, on: bool) -> None:
    """Whether the library takes videos in from now on, or only the clips of Live Photos (`videos` in
    `library.yaml`). Those that are in it stay."""
    with Library.open(root) as library:
        if library.config.videos != on:
            library.config.videos = on
            config.write(library.folder / "library.yaml", library.config)


def videos(root: Path | str) -> Videos:
    """What is known of each video, but for the clips of Live Photos, and of the albums that have some."""
    with Library.open(root, read_only=True) as library:
        return giving.videos(library)


def let_go(root: Path | str, paths: Iterable[str]) -> int:
    """After their files were moved away: forget the videos at these paths, and say how many that was.
    One whose file is still there is not forgotten. An album that had nothing else goes too."""
    with Library.open(root) as library:
        return giving.let_go(library, paths)


# --- the gallery, served by another program ---


@dataclass(frozen=True)
class Page:
    """The gallery's page, as it is to be sent."""

    file: str  # which of the Master Folder it is: `index.html`, or `qfoto.html`
    body: bytes
    policy: str  # its Content-Security-Policy; without one like it the page goes on working


def gallery_page(root: Path | str, address: str, changes: str | None = None) -> Page | None:
    """The gallery's page for a program that serves the Master Folder at `address`, such as
    `http://127.0.0.1:8000/photos/`; None when there is no gallery yet. `changes` is where that program
    takes changes of albums, which it hands to `change_albums`; without it nothing can be changed.
    """
    root = Path(root)
    page = index.page(root)
    if page is None:
        return None
    return Page(page.name, serve.marked(page, changes), serve.policy(address))


def change_albums(root: Path | str, asked: bytes) -> tuple[int, dict[str, Any]]:
    """Do what the gallery asked in the body of its request. Gives the status and the JSON to answer
    with. That the request came from the gallery's own page is the caller's to make sure of; and one
    at a time, or the others are told that the library is in use."""
    return serve.changed(Path(root), asked)


# --- an undo ---


def keep(root: Path | str, folder: Path | str) -> None:
    """Before an import: keep what the library knows in `folder`, which is the caller's and is made
    anew. The library need not exist yet."""
    keeping.keep(Path(root), Path(folder))


def came_in(root: Path | str, folder: Path | str) -> int:
    """After the import, however it ended: note in `folder` which photos it brought; says how many."""
    return keeping.came_in(Path(root), Path(folder))


def put_back(
    root: Path | str,
    folder: Path | str,
    *,
    workers: int | None = None,
    progress: Progress | None = None,
) -> int:
    """The library as it was when `folder` was kept. The photos that came in since are deleted, and
    nothing else is: not after a move, then, which leaves the only copy in the library. A library that
    was not there goes whole, unless someone has put a file of theirs in the folder."""
    return keeping.put_back(Path(root), Path(folder), workers=workers, progress=progress)


# --- what is in a library ---


@dataclass(frozen=True)
class About:
    """What a library holds."""

    photos: int
    videos: int
    undated: int  # of both
    first: str | None  # the earliest day, or as much of it as is known: 1975, 2019-07, 2023-07-04
    last: str | None
    people: int  # as `people` counts them
    albums: int
    smart_albums: int
    street_maps: bool  # whether the library is to have them
    bytes: int  # of the photos and videos
    months: dict[str, int]  # how many are of each: 2023-07, or 1975 where no more is known
    page: str | None  # the gallery's, `index.html` or `qfoto.html`; None before there is one
    clips: int = 0  # of Live Photos: each belongs to its photo, and is not among the videos


def about(root: Path | str) -> About:
    """How many photos and videos a library has, of when, with whom, and its albums."""
    with Library.open(root, read_only=True) as library:
        ask = library.database.execute
        videos, both, undated, size, first, last = ask(
            "SELECT total(media_kind = 'video'), count(*), total(cx_date_taken IS NULL), total(file_size_bytes),"
            f" min(substr(cx_date_taken, 1, 10)), max(substr(cx_date_taken, 1, 10)) FROM cx_photo WHERE {index.SHOWN}"
        ).fetchone()
        names = ask(
            "SELECT DISTINCT person_name FROM cx_photo_person JOIN cx_person USING (person_id)"
            f" JOIN cx_photo USING (photo_id) WHERE {index.SHOWN}"
        )
        months = ask(
            f"SELECT substr(cx_date_taken, 1, 7) AS month, count(*) FROM cx_photo WHERE {index.SHOWN}"
            " AND cx_date_taken IS NOT NULL GROUP BY month ORDER BY month"
        )
        known = _by_name(library.root)
        page = index.page(library.root)
        ((albums,),) = ask("SELECT count(*) FROM cx_album WHERE album_kind = 'album'")
        ((smart,),) = ask("SELECT count(*) FROM cx_smart_album")
        ((clips,),) = ask(f"SELECT count(*) FROM cx_photo WHERE {live.THERE} AND {live.CLIP}")
        return About(
            photos=both - int(videos),
            videos=int(videos),
            undated=int(undated),
            first=first,
            last=last,
            people=len({_shown(known, name) for (name,) in names}),
            albums=albums,
            smart_albums=smart,
            street_maps=library.config.street_maps,
            bytes=int(size),
            months=dict(months),
            page=page.name if page else None,
            clips=clips,
        )


# --- who is in the photos ---


@dataclass(frozen=True)
class Face:
    """A picture of a face, cut from a photo. Paths and links here start from the Master Folder."""

    file: str
    pixels: int  # of the face in the full-size photo: how good the picture can be
    photo: str  # a link to the photo in the gallery
    mark: str  # the first 16 characters of the photo's fingerprint: they stay, whatever becomes of its name
    name: str  # as the photo has it


@dataclass(frozen=True)
class Someone:
    """A person, as the photos and the people file know them."""

    name: str  # to show
    names: tuple[str, ...]  # as the photos have them
    link: str | None  # to their page, from the people file
    tags: tuple[str, ...]  # nested ones that end in a name of theirs, the one on most photos first
    photos: int  # and videos: how many
    faces: tuple[Face, ...]  # the largest first
    gallery: str  # a link to all their photos in the gallery


@dataclass(frozen=True)
class Photo:
    """A photo or a video."""

    fingerprint: str  # its original one, which never changes: 64 characters
    path: str
    kind: str  # "photo" or "video"
    taken: str | None  # 2023-07-04T18:30:05, or as much of it as is known
    caption: str | None
    thumbnail: str | None  # up to 1080 pixels, upright
    small: str | None  # the same, up to 400 pixels
    link: str  # to it in the gallery


@dataclass(frozen=True)
class Day:
    """The photos of someone taken on one day."""

    date: str  # 2023-07-04; 2023-07 or 2023 where no more is known, and "" where nothing is
    photos: int
    videos: int
    gallery: str  # a link to them in the gallery


@dataclass(frozen=True)
class Appearances:
    """When someone is in the photos."""

    name: str  # to show
    names: tuple[str, ...]  # as the photos have them
    days: tuple[Day, ...]  # the first one first, and what has no date last
    latest: tuple[Photo, ...]  # their latest photos and videos, the latest first
    gallery: str  # a link to all of them in the gallery


def people(root: Path | str, faces: int | None = MANY) -> list[Someone]:
    """Everyone named in the photos, those in most photos first, each with this many of their faces
    (`None`: all of them)."""
    with Library.open(root, read_only=True) as library:
        known = _by_name(library.root)
        photos: dict[str, set[int]] = defaultdict(set)
        names: dict[str, set[str]] = defaultdict(set)
        for name, photo in library.database.execute(
            "SELECT person_name, photo_id FROM cx_photo_person JOIN cx_person USING (person_id)"
            f" JOIN cx_photo USING (photo_id) WHERE {index.SHOWN}"
        ):
            shown = _shown(known, name)
            photos[shown].add(photo)
            names[shown].add(name)
        cut = _faces(library)
        tags = _nested(library, {one for some in names.values() for one in some})
        page = _page(library.root)
        found = []
        for shown, theirs in photos.items():
            cuts = [(face, name) for name in sorted(names[shown]) for face in cut.get(name, [])]
            cuts.sort(key=lambda one: -int(one[0]["pixels"]))
            person = known.get(people_file.same(shown))
            found.append(
                Someone(
                    name=shown,
                    names=tuple(sorted(names[shown])),
                    link=person.link if person else None,
                    tags=tuple(
                        tag
                        for _, tag in sorted(
                            {one for name in names[shown] for one in tags[people_file.same(name)]}
                        )
                    ),
                    photos=len(theirs),
                    faces=tuple(
                        Face(
                            f"{FOLDER}/faces/{face['file']}",
                            face["pixels"],
                            f"{page}#photo={face['photo']}",
                            face["photo"],
                            name,
                        )
                        for face, name in cuts[:faces]
                    ),
                    gallery=f"{page}#q={_query('person', shown)}",
                )
            )
    return sorted(found, key=lambda one: (-one.photos, people_file.same(one.name)))


def photos_of(root: Path | str, name: str) -> list[Photo]:
    """The photos of a person, by any of their names, the oldest first and undated ones last."""
    with Library.open(root, read_only=True) as library:
        known = _by_name(library.root).get(people_file.same(name))
        wanted = set(known.keys) if known else {people_file.same(name)}
        ids = [
            str(id)
            for id, one in library.database.execute("SELECT person_id, person_name FROM cx_person")
            if people_file.same(one) in wanted
        ]
        theirs = f"SELECT photo_id FROM cx_photo_person WHERE person_id IN ({','.join(ids)})"
        order = "cx_date_taken IS NULL, cx_date_taken, file_path"
        return list(_photos(library, f"photo_id IN ({theirs}) ORDER BY {order}").values())


def appearances(root: Path | str, latest: int = 12) -> list[Appearances]:
    """For everyone named in the photos: the days they are on, and their `latest` photos."""
    with Library.open(root, read_only=True) as library:
        known = _by_name(library.root)
        shown = cache(lambda name: _shown(known, name))
        seen: dict[str, dict[int, tuple[str, str]]] = defaultdict(dict)
        names: dict[str, set[str]] = defaultdict(set)
        for name, photo, taken, kind in library.database.execute(
            "SELECT person_name, photo_id, cx_date_taken, media_kind FROM cx_photo_person"
            f" JOIN cx_person USING (person_id) JOIN cx_photo USING (photo_id) WHERE {index.SHOWN}"
        ):
            seen[shown(name)][photo] = (taken or "", kind)
            names[shown(name)].add(name)
        # (Of one moment, the one that came in last; `2023-07` is before every day of it.)
        last = {
            name: sorted((id for id in theirs if theirs[id][0]), key=lambda id: (theirs[id][0], id))
            for name, theirs in seen.items()
        }
        last = {name: ids[: -latest - 1 : -1] if latest > 0 else [] for name, ids in last.items()}
        wanted = {id for ids in last.values() for id in ids}
        page = _page(library.root)
        photos = _by_id(library, wanted)
        found = []
        for name, theirs in seen.items():
            days: dict[str, list[int]] = defaultdict(lambda: [0, 0])
            for taken, kind in theirs.values():
                days[taken[:10]][kind == "video"] += 1
            all_of_them = f"{page}#q={_query('person', name)}"
            found.append(
                Appearances(
                    name=name,
                    names=tuple(sorted(names[name])),
                    days=tuple(
                        Day(
                            date=day,
                            photos=days[day][0],
                            videos=days[day][1],
                            gallery=f"{all_of_them}+{f'date:{day}' if day else 'missing:date'}",
                        )
                        for day in sorted(days, key=lambda day: (not day, day))
                    ),
                    latest=tuple(photos[id] for id in last[name] if id in photos),
                    gallery=all_of_them,
                )
            )
    return sorted(found, key=lambda one: people_file.same(one.name))


def _by_id(library: Library, wanted: set[int]) -> dict[int, Photo]:
    """These photos, some hundreds at a time."""
    ids = sorted(wanted)
    found: dict[int, Photo] = {}
    for start in range(0, len(ids), 500):
        listed = ",".join(map(str, ids[start : start + 500]))
        found |= _photos(library, f"photo_id IN ({listed}) ORDER BY photo_id")
    return found


def _photos(library: Library, which: str) -> dict[int, Photo]:
    page = _page(library.root)
    found = {}
    for id, original, path, kind, taken, caption, named, failed in library.database.execute(
        "SELECT photo_id, original_sha256, file_path, media_kind, cx_date_taken, cx_caption,"
        " thumbnail_path_override, thumbnail_status IS NOT 'ok' FROM cx_photo"
        f" LEFT JOIN cx_photo_status USING (photo_id) WHERE {index.SHOWN} AND {which}"
    ):
        picture = named or thumbnails.name_of(path, id)[0]
        found[id] = Photo(
            fingerprint=original,
            path=path,
            kind=kind,
            taken=taken,
            caption=caption,
            thumbnail=None if failed else f"{FOLDER}/thumbs/large/{picture}",
            small=None if failed else f"{FOLDER}/thumbs/small/{picture}",
            link=f"{page}#photo={original[: index.MARK]}",
        )
    return found


def read_people(root: Path | str) -> tuple[tuple[Person, ...], Back | None]:
    """What the library's people file says now, as `write_people` would take it."""
    said = people_file.read(Path(root))
    return said.people, said.back


def write_people(root: Path | str, people: Sequence[Person], back: Back | None = None) -> None:
    """Say which names are one person, where each one's page is, and where the gallery's way back
    leads: `.qfoto/people.yaml`, whole, in the place of the one there was. The gallery shows it from
    the next time it is opened."""
    with Library.open(root) as library:
        people_file.write(library.root, people, back)
        index.write(library, ())


def _by_name(root: Path) -> dict[str, Person]:
    return {key: one for one in people_file.read(root).people for key in one.keys}


def _shown(known: dict[str, Person], name: str) -> str:
    person = known.get(people_file.same(name))
    return person.name if person else name


def _faces(library: Library) -> dict[str, list[dict[str, Any]]]:
    try:
        said = json.loads((library.faces / FACES).read_text("utf-8"))
    except FileNotFoundError:
        return {}
    return dict(said)


def _nested(library: Library, names: set[str]) -> dict[str, list[tuple[int, str]]]:
    """The nested tags that end in each of these names, with minus how many photos have each."""
    wanted = {people_file.same(name) for name in names}
    found: dict[str, list[tuple[int, str]]] = defaultdict(list)
    for tag, count in library.database.execute(
        "SELECT tag_path, count(DISTINCT photo_id) FROM cx_photo_tag JOIN cx_tag USING (tag_id)"
        f" JOIN cx_photo USING (photo_id) WHERE {index.SHOWN} GROUP BY tag_path"
    ):
        above, _, last = tag.rpartition(SEPARATOR)
        if above and people_file.same(last) in wanted:
            found[people_file.same(last)].append((-count, tag))
    return found


def _page(root: Path) -> str:
    """The gallery's page: `index.html`, unless the folder had one of its own."""
    page = index.page(root)
    return page.name if page else "index.html"


def _query(field: str, value: str) -> str:
    """`field:"value"` as the gallery has it in its address."""
    said = value.replace("\\", "\\\\").replace('"', '\\"')
    return quote(f'{field}:"{said}"', safe=":/,").replace("%20", "+")
