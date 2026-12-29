"""What another program may call (D31): everything the `qvideo` command does. Each call opens the vault, closes it again and
prints nothing. What is promised of it is written in "Using qvideo from another program"."""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence
from urllib.parse import quote

from qvideo import (
    alike,
    answers,
    describe,
    importer,
    index,
    library,
    listening,
    lookup,
    loudness,
    pages,
    playlists,
    remove,
    stills,
    undo,
    whole,
)
from qvideo import rebuild as rebuilding
from qvideo import scan as scanning
from qvideo import tags as tagging
from qvideo.alike import Pair
from qvideo.errors import Busy, QvideoError
from qvideo.film import media as media_type
from qvideo.lookup import Missing, given
from qvideo.metadata import key as tag_key
from qvideo.pages import page
from qvideo.purposes import NAMES as PURPOSES
from qvideo.reading import Cancelled, Progress, never
from qvideo.remove import Removed
from qvideo.serve import LARGEST as LARGEST_CHANGE
from qvideo.serve import OPEN, Page, Player, Server
from qvideo.tags import Back, People, Person
from qvideo.undo import Import
from qvideo.vault import FOLDER, MARK, Vault
from qvideo.whole import Copied

HERE = "missing_since IS NULL"


# --- what the command does ---


def take_in(
    root: Path | str,
    source: Path | str,
    *,
    purpose: str | None = None,
    move: bool | None = None,
    only: Iterable[Path | str] | None = None,
    dry_run: bool = False,
    workers: int | None = None,
    progress: Progress | None = None,
    cancelled: Cancelled = never,
    **settings: Any,
) -> importer.Result:
    """What `qvideo import` does; a vault is made if there is none, and then `purpose` says what for. With `only`, just these files
    of the folder."""
    root = Path(root)
    if not Vault.exists(root):
        _known(purpose)
    purpose = purpose or PURPOSES[0]
    if dry_run:
        return importer.dry_run(
            root, source, purpose=purpose, move=move, only=only, workers=workers, progress=progress, cancelled=cancelled, **settings
        )  # fmt: skip
    if not Path(source).expanduser().exists():
        raise QvideoError(f"There is no {source}.")
    with Vault.open(root) if Vault.exists(root) else Vault.create(root, purpose, **settings) as vault:  # fmt: skip
        return importer.take_in(
            vault, source, move=move, only=only, workers=workers, progress=progress, cancelled=cancelled
        )  # fmt: skip


def use_in_place(
    root: Path | str,
    *,
    purpose: str | None = None,
    workers: int | None = None,
    progress: Progress | None = None,
    cancelled: Cancelled = never,
    **settings: Any,
) -> scanning.Report:
    """What `qvideo import --in-place` does: a folder of videos becomes a vault, and nothing in it is touched."""
    root = Path(root)
    if not root.is_dir():
        raise QvideoError(f"There is no folder {root}.")
    if not Vault.exists(root):
        Vault.create(root, _known(purpose), in_place=True, **settings).close()
    return scan(root, workers=workers, progress=progress, cancelled=cancelled)


def _known(purpose: str | None) -> str:
    if purpose is None:
        raise QvideoError(
            f"This would be a new vault. Say what it is for: {' or '.join(PURPOSES)}."
        )
    return purpose


def scan(
    root: Path | str,
    *,
    workers: int | None = None,
    progress: Progress | None = None,
    cancelled: Cancelled = never,
) -> scanning.Report:
    """What `qvideo scan` does."""
    with Vault.open(root) as vault:
        return scanning.scan(vault, workers=workers, progress=progress, cancelled=cancelled)


def rebuild(
    root: Path | str,
    *,
    workers: int | None = None,
    progress: Progress | None = None,
    cancelled: Cancelled = never,
) -> scanning.Report:
    """What `qvideo rebuild` does."""
    return rebuilding.rebuild(root, workers=workers, progress=progress, cancelled=cancelled)


@dataclass(frozen=True)
class Prepared:
    """What was made for the page."""

    pictures: int = 0  # videos that have their still and their strip now
    measured: int = 0  # and that play at an even volume
    failed: int = 0  # videos that FFmpeg can show no picture of
    stopped: bool = False


def prepare(
    root: Path | str,
    *,
    workers: int | None = None,
    progress: Progress | None = None,
    cancelled: Cancelled = never,
) -> Prepared:
    """What the command does after each import, scan and rebuild, and takes long: the pictures of every video that has none yet, and,
    for entertainment, how loud each is."""
    with Vault.open(root) as vault:
        made = stills.keep(vault, workers=workers, progress=progress, cancelled=cancelled)
        if made.stopped:
            return Prepared(made.done - made.failed, 0, made.failed, True)
        heard = loudness.keep(vault, workers=workers, progress=progress, cancelled=cancelled)
        return Prepared(made.done - made.failed, heard.done, made.failed, heard.stopped)


def look_up(
    root: Path | str,
    *,
    again: bool = False,
    workers: int | None = None,
    progress: Progress | None = None,
    cancelled: Cancelled = never,
) -> lookup.Report:
    """What `qvideo lookup` does. The vault can be used by others while the sources are asked, but for a moment now and then
    when what was found comes onto the page."""

    def show() -> None:
        try:
            with Vault.open(root) as vault:
                describe.written(vault, workers)
        except Busy:
            pass  # an import or a scan runs, and brings it to the page

    with Vault.open(root, read_only=True) as vault:
        looking = lookup.LookingUp(vault, again=again)
        report = looking.finish(progress=progress, cancelled=cancelled, meanwhile=show)
    if looking:
        show()
    return report


def learn(root: Path | str, found_out: Iterable[Any], *, workers: int | None = None) -> int:
    """Take over what another program found out about artists, each as `qaudio.commands.found_out` gives it: a `key`, what was `said`, and the
    file of the `picture`. Only of those of whom nothing is known here yet, and who are not said to be somebody else. The sources are not
    asked about them again. Gives back how many it was."""
    some = list(found_out)
    with Vault.open(
        root, read_only=True
    ) as vault:  # (mostly there is nothing new, and then nobody has to wait)
        if not given.new(vault, some):
            return 0
    with Vault.open(root) as vault:
        many = given.take(vault, some)
        describe.written(vault, workers)
    return many


# --- a whole vault ---


def copy_vault(
    source: Path | str,
    root: Path | str,
    *,
    move: bool = False,
    dry_run: bool = False,
    workers: int | None = None,
    progress: Progress | None = None,
    cancelled: Cancelled = never,
) -> Copied:
    """Bring the vault in `source` to `root`, as it is: videos, playlists, stars, plays, texts, pictures, answers and settings, each file
    checked and none read again. `root` has nothing in it, and gives the vault its name. With `move` the folder is renamed, or, to
    another disk, each original deleted once its copy is checked. Stopped, it is no vault yet, and the same call goes on. With
    `dry_run`, only says what would come, and how much room it takes."""
    return whole.copy_vault(
        Path(source), Path(root), move=move, dry_run=dry_run, workers=workers, progress=progress, cancelled=cancelled
    )  # fmt: skip


# --- artists: who is who ---


def probable(root: Path | str) -> list[Pair]:
    """Artists that are probably one, of whom nobody has said anything yet."""
    with Vault.open(root, read_only=True) as vault:
        return alike.probable(vault)


def same(root: Path | str, shown: str, other: str) -> None:
    """These two names are one, to be shown as the first."""
    _say(root, lambda said: said.say_same(shown, other))


def different(root: Path | str, one: str, other: str) -> None:
    """These two names are not one."""
    _say(root, lambda said: said.say_different(one, other))


@dataclass(frozen=True)
class Unsure:
    """An artist of whom the sources know several: `candidates` have an `id` and what else is known."""

    name: str
    candidates: tuple[dict[str, Any], ...]


def to_check(root: Path | str) -> list[Unsure]:
    """The artists of whom only the owner can say who they are."""
    with Vault.open(root, read_only=True) as vault:
        return [Unsure(one.name, tuple(said["candidates"])) for one, said in lookup.to_check(vault)]  # fmt: skip


def missing(root: Path | str) -> list[Missing]:
    """The artists without a photo or without a text, by the alphabet, and why."""
    with Vault.open(root, read_only=True) as vault:
        return lookup.missing(vault)


def choose(root: Path | str, name: str, who: str | None) -> None:
    """That candidate is meant; or, with None, nobody, and nothing more is looked up about them."""
    if who is None:
        _say(root, lambda said: said.say_leave(name))
    else:
        _say(root, lambda said: said.say_link(name, lookup.page_of(who)))


def write_links(root: Path | str, links: Mapping[str, Sequence[str]]) -> None:
    """The pages elsewhere about an artist, by their name. Names that are not given keep theirs, and so does the page that says who is
    meant; an empty list takes the others away."""
    for link in (one for some in links.values() for one in some):
        if not answers.may_lead(link):
            raise QvideoError(f"{link!r} should be a web address, or a path from the vault's folder.")  # fmt: skip

    def change(said: answers.Answers) -> None:
        for name, some in links.items():
            said.say_pages(name, some)

    _say(root, change)


def _say(root: Path | str, change: Any) -> None:
    """Change `names.yaml`, and have the vault and its page follow."""
    with Vault.open(root) as vault:
        path = vault.folder / answers.FILE
        said = answers.read(path)
        change(said)
        answers.write(path, said)
        scanning.heed(vault)


# --- home videos: who and what is in them ---


@dataclass(frozen=True)
class Tag:
    """Someone or something that videos are tagged with."""

    name: str  # as it is shown
    names: tuple[str, ...]  # as the files have it, the usual one first
    kind: str | None  # "person" or "subject"; None: nobody has said it yet
    said_by: (
        str | None
    )  # "owner", "file" (a field for people or for keywords in a file) or "program"
    videos: int
    still: str | None  # of the latest of them
    link: str  # to it, on the page
    page: str | None  # elsewhere, as the people file names it


def tags(root: Path | str) -> list[Tag]:
    """Every person, every subject, and what waits for an answer, those of the most videos first."""
    with Vault.open(root, read_only=True) as vault:
        ask, at = vault.database.execute, _page(vault)
        written = _lists(ask("SELECT tag_id, spelling FROM cx_tag_spelling ORDER BY uses DESC, spelling"))  # fmt: skip
        latest = {tag: film for tag, film, _date in ask(
            f"SELECT tag_id, film_sha256, max(coalesce(cx_date, '')) FROM cx_video_tag JOIN cx_video USING (video_id) WHERE {HERE} AND still"
            " IS NOT NULL GROUP BY tag_id")}  # fmt: skip
        return [
            Tag(name, tuple(written.get(one, (name,))), kind, said_by, many, _still(latest.get(one)), f"{at}#{kind or 'tag'}={quote(name, safe='')}", link)
            for one, name, kind, said_by, link, many in ask(
                "SELECT tag_id, tag, kind, said_by, link, count(DISTINCT video_id) AS many FROM cx_tag JOIN cx_video_tag USING (tag_id)"
                f" JOIN cx_video USING (video_id) WHERE {HERE} AND kind IS NOT 'none' GROUP BY tag_id ORDER BY many DESC, tag_key")
        ]  # fmt: skip


def say(
    root: Path | str,
    *,
    people: Iterable[str] = (),
    subjects: Iterable[str] = (),
    none: Iterable[str] = (),
    same: Mapping[str, str] | None = None,
    unanswered: Iterable[str] = (),
) -> None:
    """What `qvideo tags` asks, for as many as you like: these tags are people, these are something else, and these are no tags at all.
    `same` says of a tag which other one it is; that one is called as it is here. `unanswered` takes back what was said of these.
    """
    with Vault.open(root) as vault:
        if vault.purpose.centre != "day":
            raise QvideoError(f"{vault.root} is a vault for {vault.purpose.title.lower()}: its videos have no tags.")  # fmt: skip
        path = vault.folder / tagging.FILE
        said = tagging.read_answers(path)
        for name in unanswered:
            said.unsay(name)
        for part, names in (("people", people), ("subjects", subjects), ("none", none)):
            for name in names:
                there = tagging.called(
                    vault.database, name
                )  # (as it is shown here, however it is given)
                said.say(there[0] if there else name, part)
        for name, other in (same or {}).items():
            there = tagging.called(vault.database, other)
            if there is None:
                raise QvideoError(f"Nobody and nothing here is called {other}.")
            said.say_same(name, there[0], "subjects" if there[1] == "subject" else "people")
        tagging.write(path, said)
        scanning.heed(vault)


def read_people(root: Path | str) -> People:
    """What `people.json` says: the people another program knows, and the way back to it."""
    with Vault.open(root, read_only=True) as vault:
        return tagging.read_people(vault.folder / tagging.PEOPLE)


def write_people(root: Path | str, people: Sequence[Person], back: Back | None = None) -> bool:
    """Write `people.json`: the people that your program knows, and the way back to it; whether that is something else than before."""
    with Vault.open(root) as vault:
        changed = tagging.write_people(vault.folder / tagging.PEOPLE, people, back)
        scanning.heed(vault)
        return changed


# --- what is in a vault ---


def vaults(folder: Path | str) -> list[Path]:
    """The vaults directly inside a folder."""
    return library.vaults(folder)


def page_above(folder: Path | str) -> Path | None:
    """Make the page above the vaults in a folder, or bring it up to date, and say where it is. qvideo makes it by itself once there are
    two; this makes it for one too. Without any vault left the page goes."""
    return library.write_page(Path(folder))


@dataclass(frozen=True)
class About:
    """What a vault holds."""

    id: str  # the vault's own, and that of every copy of it
    title: str
    purpose: str  # "entertainment", "home", or what a person called it
    kind: str  # that purpose, in words
    centre: str  # what everything goes by: "artist" or "day"
    words: dict[
        str, tuple[str, str]
    ]  # what a "video" and its "centre", such as an artist, are called: one, and several
    in_place: bool
    looks_up: bool  # whether the sources are asked about its artists
    videos: int
    seconds: float
    bytes: int
    artists: int  # that have a video of their own
    people: int
    subjects: int
    unanswered: int  # tags of which nobody has said what they are
    undated: int  # videos without a year
    playlists: int
    missing: int  # videos whose files were not there at the last scan
    years: tuple[int, int] | None  # the first and the last
    months: dict[str, int]  # how many are of each: 1994-06, or 1994 where no more is known
    page: Path | None


def about(root: Path | str) -> About:
    with Vault.open(root, read_only=True) as vault:
        ask, purpose = vault.database.execute, vault.purpose
        [(many, seconds, size, undated)] = ask(f"SELECT count(*), total(length_seconds), coalesce(sum(file_size_bytes), 0), count(*) - count(cx_date) FROM cx_video WHERE {HERE}")  # fmt: skip
        [(artists, lists, missing)] = ask(
            f"SELECT (SELECT count(DISTINCT name_id) FROM cx_credit JOIN cx_video USING (video_id) WHERE role = 'artist' AND {HERE}),"
            " (SELECT count(*) FROM cx_playlist), (SELECT count(*) FROM cx_video WHERE missing_since IS NOT NULL)"
        )
        tagged = dict(ask(f"SELECT coalesce(kind, ''), count(DISTINCT tag_id) FROM cx_tag JOIN cx_video_tag USING (tag_id) JOIN cx_video USING (video_id) WHERE {HERE} GROUP BY kind"))  # fmt: skip
        months = dict(ask(f"SELECT substr(cx_date, 1, 7) AS month, count(*) FROM cx_video WHERE {HERE} AND cx_date IS NOT NULL GROUP BY month ORDER BY month"))  # fmt: skip
        years = [int(month[:4]) for month in months]
        return About(
            id=vault.config.vault_id, title=vault.name, purpose=purpose.purpose, kind=purpose.title, centre=purpose.centre, words=purpose.words,
            in_place=vault.config.in_place, looks_up=vault.config.look_up and "artist" in purpose.look_up, videos=many, seconds=seconds, bytes=size,
            artists=artists, people=tagged.get("person", 0), subjects=tagged.get("subject", 0), unanswered=tagged.get("", 0), undated=undated,
            playlists=lists, missing=missing, years=(years[0], years[-1]) if years else None, months=months, page=page(vault.root),
        )  # fmt: skip


@dataclass(frozen=True)
class Artist:
    """An artist, or a guest of one."""

    name: str
    names: tuple[str, ...]  # as the files have them
    videos: int
    guest: int  # of those, the ones they are only a guest in
    picture: str | None  # up to 1,280 pixels
    link: str  # to them, on the page
    pages: tuple[str, ...]  # elsewhere, as `names.yaml` names them
    key: str = (
        ""  # how the name is compared: who has the same one in another vault, or in qaudio, is called the same
    )


def artists(root: Path | str) -> list[Artist]:
    """Every artist of a vault, those of the most videos first."""
    with Vault.open(root, read_only=True) as vault:
        ask, at = vault.database.execute, _page(vault)
        written = _lists(ask("SELECT name_id, spelling FROM cx_spelling ORDER BY uses DESC, spelling"))  # fmt: skip
        return [
            Artist(name, tuple(written.get(one, (name,))), many, many - own, _still(picture), f"{at}#artist={quote(name, safe='')}", tuple((link or "").splitlines()), key)
            for one, name, key, link, picture, many, own in ask(
                "SELECT name_id, name, name_key, link, picture, count(DISTINCT video_id) AS many, count(DISTINCT CASE role WHEN 'artist' THEN video_id END)"
                f" FROM cx_name JOIN cx_credit USING (name_id) JOIN cx_video USING (video_id) LEFT JOIN cx_portrait USING (name_id) WHERE {HERE}"
                " GROUP BY name_id ORDER BY many DESC, name")
        ]  # fmt: skip


@dataclass(frozen=True)
class Video:
    fingerprint: str  # of its picture and sound
    file: str  # of the whole file, which is another one once something is written into it
    path: str  # from the vault
    title: str | None  # as its name says it, or what is written in it
    note: str | None  # what else its name says, such as "Live"
    caption: str | None
    by: tuple[str, ...]  # the artists
    guests: tuple[str, ...]
    people: tuple[str, ...]
    subjects: tuple[str, ...]
    tags: tuple[str, ...]  # of which nobody has said what they are
    date: str | None  # as much as is known: "1994", "1994-07" or "1994-07-04"
    time: str | None  # where it was taken: "18:30:05"
    place: str | None  # in words
    seconds: float
    added: str  # UTC
    plays: int
    last_played: str | None  # UTC
    stars: float | None
    browser: (
        str  # "yes": every one plays it; "some": those that can; "no": none, or not to be relied on
    )
    still: str | None  # up to 1,280 pixels
    link: str  # to it, on the page


@dataclass(frozen=True)
class Day:
    """Someone's videos of one day."""

    date: str  # "2004-07-04"; "2004-07" or "2004" where no more is known, and "" where nothing is
    videos: int
    link: str  # to them, on the page


@dataclass(frozen=True)
class Appearances:
    """When someone is in the videos."""

    name: str  # as it is shown
    names: tuple[str, ...]  # as the files have it, the usual one first
    days: tuple[Day, ...]  # the first one first, and what has no date last
    latest: tuple[Video, ...]  # their latest videos, the latest first
    link: str  # to all of them, on the page


def appearances(root: Path | str, latest: int = 12) -> list[Appearances]:
    """For every person in the videos of a vault: the days they are on, and their `latest` videos."""
    with Vault.open(root, read_only=True) as vault:
        ask, at = vault.database.execute, _page(vault)
        written = _lists(ask("SELECT tag_id, spelling FROM cx_tag_spelling ORDER BY uses DESC, spelling"))  # fmt: skip
        theirs: dict[tuple[int, str], dict[int, str]] = {}
        for tag, name, one, date in ask(
            "SELECT tag_id, tag, video_id, coalesce(cx_date, '') FROM cx_video_tag JOIN cx_tag USING (tag_id) JOIN cx_video USING (video_id)"
            f" WHERE kind = 'person' AND {HERE} ORDER BY cx_date IS NULL, cx_date, cx_time, file_path"):  # fmt: skip
            theirs.setdefault((tag, name), {})[one] = date
        last = {tag: [one for one, date in all.items() if date][::-1][: max(latest, 0)] for (tag, _), all in theirs.items()}  # fmt: skip
        wanted = sorted({one for some in last.values() for one in some})
        shown = _videos(vault, "video_id IN (SELECT value FROM json_each(?))", [json.dumps(wanted)])
        found = []
        for (tag, name), all in theirs.items():
            them = name.replace("\\", "\\\\").replace('"', '\\"')  # (as the page reads a search)
            days = []
            for day, many in Counter(all.values()).items():
                asked = f'with:"{them}" ' + (f"date:{day}" if day else "missing:date")
                days.append(Day(day, many, f"{at}#q={quote(asked, safe='')}"))
            names, link = tuple(written.get(tag, (name,))), f"{at}#person={quote(name, safe='')}"
            found.append(
                Appearances(name, names, tuple(days), tuple(shown[one] for one in last[tag]), link)
            )
        return sorted(found, key=lambda one: one.name.casefold())


def videos(root: Path | str, *, by: str | None = None, tag: str | None = None) -> list[Video]:
    """All videos of a vault, by their dates; with `by`, those that an artist has a part in, and with `tag`, those of a person or a
    subject. Both are found as names are compared."""
    with Vault.open(root, read_only=True) as vault:
        some, given = HERE, list[object]()
        if by is not None:
            some += " AND video_id IN (SELECT video_id FROM cx_credit JOIN cx_name USING (name_id) WHERE name_key = ?)"
            given.append(answers.read(vault.folder / answers.FILE).key(by))
        if tag is not None:
            some += " AND video_id IN (SELECT video_id FROM cx_video_tag JOIN cx_tag USING (tag_id) WHERE tag_key = ? AND kind IS NOT 'none')"
            given.append(tagging.followed(vault.database).key(tag))
        return list(_videos(vault, some, given).values())


def _videos(vault: Vault, some: str, given: Sequence[object] = ()) -> dict[int, Video]:
    """The videos of which `some` is true, by their dates, each with its number."""
    ask, at, parts = vault.database.execute, _page(vault), _Parts()
    who = f"video_id IN (SELECT video_id FROM cx_video WHERE {some})"
    for role, one, name in ask(f"SELECT role, video_id, name FROM cx_credit JOIN cx_name USING (name_id) WHERE {who} ORDER BY video_id, position", given):  # fmt: skip
        parts.add(role, one, name)
    for kind, one, name in ask(f"SELECT kind, video_id, tag FROM cx_video_tag JOIN cx_tag USING (tag_id) WHERE kind IS NOT 'none' AND {who} ORDER BY video_id, position", given):  # fmt: skip
        parts.add(kind or "tag", one, name)
    played, found = listening.counted(vault), dict[int, Video]()
    for one, film, file, path, title, note, caption, date, time, place, seconds, added, browser, still in ask(
        "SELECT video_id, film_sha256, file_sha256, file_path, cx_title, cx_note, cx_caption, cx_date, cx_time, cx_place, length_seconds, added_at, plays,"
        f" still FROM cx_video WHERE {some} ORDER BY cx_date IS NULL, cx_date, cx_time, file_path", given):  # fmt: skip
        plays, last, stars = played.get(film, (0, None, None))
        found[one] = Video(
            fingerprint=film, file=file, path=path, title=title, note=note, caption=caption,
            by=parts.of("artist", one), guests=parts.of("guest", one), people=parts.of("person", one), subjects=parts.of("subject", one), tags=parts.of("tag", one),
            date=date, time=time, place=place, seconds=seconds, added=added, plays=plays, last_played=last, stars=stars, browser=browser,
            still=_still(film if still else None), link=f"{at}#video={film[:MARK]}",
        )  # fmt: skip
    return found


@dataclass
class _Parts:
    """Who and what is in each video, by the part they have."""

    there: dict[tuple[str, int], list[str]] = field(default_factory=dict)

    def add(self, part: str, video: int, name: str) -> None:
        some = self.there.setdefault((part, video), [])
        if name not in some:  # (it may be written there in two ways)
            some.append(name)

    def of(self, part: str, video: int) -> tuple[str, ...]:
        return tuple(self.there.get((part, video), ()))


# --- playlists ---


def add_playlist(root: Path | str, title: str, videos: Iterable[str], *, note: str = "") -> str:
    """Make a playlist of these videos, by their fingerprints, in their order; its file, from the vault. One that is there already,
    just like this, is not made again."""
    title = " ".join(title.split())
    if not title:
        raise QvideoError("A playlist needs a name.")
    with Vault.open(root) as vault:
        wanted, finder = list(videos), playlists.Finder(vault)
        if any(finder.by_mark(one) is None for one in wanted):
            raise QvideoError("One of these videos is not in this vault.")
        with index.touching(vault) as touched:
            touched.lists = True
            return playlists.put(vault, playlists.Asked(title, " ".join(note.split()), items=[*wanted]))  # fmt: skip


# --- undoing an import ---


def imports(root: Path | str) -> list[Import]:
    """Every import of which something is in the vault, the first one first."""
    with Vault.open(root, read_only=True) as vault:
        return undo.imports(vault)


def take_back(
    root: Path | str,
    number: str,
    to: Path | str,
    *,
    workers: int | None = None,
    progress: Progress | None = None,
    cancelled: Cancelled = never,
) -> undo.Report:
    """Take what an import brought out of the vault again, into a folder. Nothing is deleted."""
    with Vault.open(root) as vault:
        return undo.take_back(
            vault, number, to, workers=workers, progress=progress, cancelled=cancelled
        )


def remove_vault(root: Path | str, files: Iterable[str], imports: Iterable[str] = ()) -> Removed:
    """Delete a vault that this program brought in: the `files` that came with it, as paths from its folder, every video of these
    `imports`, and what qvideo made for it. What anyone put there themselves stays, and is said."""
    return remove.remove_vault(Path(root), files, imports)


def by_person(root: Path | str) -> dict[str, str]:
    """What a person did in a vault: a mark for `plays`, `stars`, `playlists`, `names` (who the artists are), `tags` (who and what is in the
    videos) and `notes`, each of which changes once they do more. To tell someone, before a vault goes, that it was used.
    """
    with Vault.open(root, read_only=True) as vault:
        return remove.by_person(vault)


def _lists(rows: Iterable[tuple[int, str]]) -> dict[int, list[str]]:
    found: dict[int, list[str]] = {}
    for one, value in rows:
        found.setdefault(one, []).append(value)
    return found


def _page(vault: Vault) -> str:
    there = pages.page(vault.root)
    return there.name if there else "index.html"


def _still(film: str | None) -> str | None:
    return film and f"{FOLDER}/stills/{film[:MARK]}-l.jpg"


__all__ = [
    "LARGEST_CHANGE", "OPEN", "PURPOSES", "Page", "Player", "media_type",
    "About", "Appearances", "Artist", "Back", "Busy", "Copied", "Day", "Import", "Missing", "Pair", "People", "Person", "Prepared", "QvideoError", "Removed", "Server", "Tag", "Unsure", "Video",
    "about", "add_playlist", "appearances", "artists", "by_person", "choose", "copy_vault", "different", "imports", "learn", "look_up", "missing", "page", "page_above", "prepare", "probable", "read_people", "rebuild",
    "remove_vault", "same", "say", "scan", "tag_key", "tags", "take_back", "take_in", "to_check", "use_in_place", "vaults", "videos", "write_links", "write_people",
]  # fmt: skip
