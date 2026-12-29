"""What another program may call (D36): everything the `qaudio` command does. Each call opens the vault, closes it again and
prints nothing. What is promised of it is written in "Using qaudio from another program"."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence
from urllib.parse import quote

from qaudio import (
    answers,
    bring,
    describe,
    importer,
    library,
    listening,
    lookup,
    loudness,
    pages,
    remove,
    scan as scanning,
    undo,
    whole,
)
from qaudio import history as past
from qaudio import rebuild as rebuilding
from qaudio.answers import Back
from qaudio.bring import Pair
from qaudio.errors import Busy, QaudioError
from qaudio.lookup import Missing, found
from qaudio.pages import page
from qaudio.purposes import NAMES as PURPOSES
from qaudio.reading import Cancelled, Progress, never
from qaudio.remove import Removed
from qaudio.serve import OPEN, Page, Player, Server
from qaudio.serve import LARGEST as LARGEST_CHANGE
from qaudio.sound import media as media_type
from qaudio.undo import Import
from qaudio.vault import FOLDER, Vault
from qaudio.whole import Copied

HERE = "missing_since IS NULL"


# --- what the command does ---


def take_in(
    root: Path | str,
    source: Path | str,
    *,
    purpose: str = PURPOSES[0],
    move: bool | None = None,
    dry_run: bool = False,
    workers: int | None = None,
    progress: Progress | None = None,
    cancelled: Cancelled = never,
    **settings: Any,
) -> importer.Result:
    """What `qaudio import` does; a vault is made if there is none."""
    root = Path(root)
    if dry_run:
        return importer.dry_run(
            root, source, purpose=purpose, move=move, workers=workers, progress=progress, cancelled=cancelled, **settings
        )  # fmt: skip
    if not Path(source).expanduser().exists():
        raise QaudioError(f"There is no {source}.")
    with Vault.open(root) if Vault.exists(root) else Vault.create(root, purpose, **settings) as vault:  # fmt: skip
        return importer.take_in(
            vault, source, move=move, workers=workers, progress=progress, cancelled=cancelled
        )


def use_in_place(
    root: Path | str,
    *,
    purpose: str = PURPOSES[0],
    workers: int | None = None,
    progress: Progress | None = None,
    cancelled: Cancelled = never,
    **settings: Any,
) -> scanning.Report:
    """What `qaudio import --in-place` does: a folder of audio becomes a vault, and nothing in it is touched."""
    root = Path(root)
    if not root.is_dir():
        raise QaudioError(f"There is no folder {root}.")
    if not Vault.exists(root):
        Vault.create(root, purpose, in_place=True, **settings).close()
    return scan(root, workers=workers, progress=progress, cancelled=cancelled)


def scan(
    root: Path | str,
    *,
    workers: int | None = None,
    progress: Progress | None = None,
    cancelled: Cancelled = never,
) -> scanning.Report:
    """What `qaudio scan` does."""
    with Vault.open(root) as vault:
        return scanning.scan(vault, workers=workers, progress=progress, cancelled=cancelled)


def rebuild(
    root: Path | str,
    *,
    workers: int | None = None,
    progress: Progress | None = None,
    cancelled: Cancelled = never,
) -> scanning.Report:
    """What `qaudio rebuild` does."""
    return rebuilding.rebuild(root, workers=workers, progress=progress, cancelled=cancelled)


def measure(
    root: Path | str,
    *,
    workers: int | None = None,
    progress: Progress | None = None,
    cancelled: Cancelled = never,
) -> loudness.Report:
    """Hear how loud everything is that was not heard yet."""
    with Vault.open(root) as vault:
        return loudness.keep(vault, workers=workers, progress=progress, cancelled=cancelled)


def look_up(
    root: Path | str,
    *,
    again: bool = False,
    workers: int | None = None,
    progress: Progress | None = None,
    cancelled: Cancelled = never,
) -> lookup.Report:
    """What `qaudio lookup` does. The vault can be used by others while the sources are asked, but for a moment now and then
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


def history(root: Path | str, file: Path | str) -> past.Result:
    """What `qaudio history` does: take over what Apple Music or iTunes knows."""
    with Vault.open(root) as vault:
        return past.take(vault, Path(file).expanduser())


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
    """Bring the vault in `source` to `root`, as it is: audio, playlists, stars, plays, texts, pictures, names and settings, each file
    checked and none read again. `root` has nothing in it, and gives the vault its name. With `move` the folder is renamed, or, to
    another disk, each original deleted once its copy is checked. Stopped, it is no vault yet, and the same call goes on. With
    `dry_run`, only says what would come, and how much room it takes."""
    return whole.copy_vault(
        Path(source), Path(root), move=move, dry_run=dry_run, workers=workers, progress=progress, cancelled=cancelled
    )  # fmt: skip


# --- who is who ---


def probable(root: Path | str) -> list[Pair]:
    """Names that are probably one, of which nobody has said anything yet."""
    with Vault.open(root, read_only=True) as vault:
        return bring.probable(vault)


def same(root: Path | str, shown: str, other: str) -> None:
    """These two names are one, to be shown as the first."""
    _say(root, lambda said: said.say_same(shown, other))


def different(root: Path | str, one: str, other: str) -> None:
    """These two names are not one."""
    _say(root, lambda said: said.say_different(one, other))


@dataclass(frozen=True)
class Unsure:
    """Someone of whom the sources know several: `candidates` have an `id` and what else is known."""

    kind: str
    name: str
    candidates: tuple[dict[str, Any], ...]


def to_check(root: Path | str) -> list[Unsure]:
    """Those of whom only the owner can say who they are."""
    with Vault.open(root, read_only=True) as vault:
        return [Unsure(one.kind, one.name, tuple(said["candidates"])) for one, said in lookup.to_check(vault)]  # fmt: skip


def missing(root: Path | str) -> list[Missing]:
    """Those without a photo or without a text, by the alphabet, and why."""
    with Vault.open(root, read_only=True) as vault:
        return lookup.missing(vault)


def choose(root: Path | str, name: str, who: str | None) -> None:
    """That candidate is meant; or, with None, nobody, and nothing more is looked up about them."""
    if who is None:
        _say(root, lambda said: said.say_leave(name))
    else:
        _say(root, lambda said: said.say_link(name, lookup.page_of(who)))


def write_links(root: Path | str, links: Mapping[str, Sequence[str]], back: Back | None) -> None:
    """The pages elsewhere about someone, by their name, and the way back. Names that are not given keep theirs, and so does the
    page that says who is meant; an empty list takes the others away."""
    for link in [*(one for some in links.values() for one in some), *([back.link] if back else [])]:
        if not answers.may_lead(link):
            raise QaudioError(f"{link!r} should be a web address, or a path from the vault's folder.")  # fmt: skip

    def change(said: answers.Answers) -> None:
        for name, some in links.items():
            said.say_pages(name, some)
        said.back = back

    _say(root, change)


def _say(root: Path | str, change: Any) -> None:
    """Change `names.yaml`, and have the vault and its page follow."""
    with Vault.open(root) as vault:
        path = vault.folder / answers.FILE
        said = answers.read(path)
        change(said)
        answers.write(path, said)
        bring.follow(vault)
        scanning.again(vault)


@dataclass(frozen=True)
class FoundOut:
    """What the sources said about an artist, for another program that would ask them the same."""

    key: str  # how the name is compared (as in `Someone`)
    said: dict[str, Any]  # as qaudio keeps it: who they are, a text, whose picture it is, and when that was
    picture: Path | None  # the picture that was fetched, while it is the one that is shown


def found_out(root: Path | str) -> list[FoundOut]:
    """Every artist whom a look-up found. Nobody is asked anything."""
    with Vault.open(root, read_only=True) as vault:
        shown = {
            key: (vault.root / path, mark)
            for key, path, mark in vault.database.execute("SELECT name_key, file_path, picture FROM cx_portrait JOIN cx_name USING (name_id)")
        }  # fmt: skip
        some = []
        for one in found.all(vault):
            if one["kind"] == "artist" and one["state"] == "found":
                path, mark = shown.get(one["key"], (None, None))
                mine = mark is not None and mark == one.get("written", {}).get("picture")
                some.append(FoundOut(one["key"], {name: value for name, value in one.items() if name in _SHARED}, path if mine else None))  # fmt: skip
        return some


#: Of what is kept of a look-up, what is as good elsewhere.
_SHARED = ("version", "asked_at", "state", "by", "musicbrainz", "wikidata", "language", "text", "picture")


# --- what is in a vault ---


def vaults(folder: Path | str) -> list[Path]:
    """The vaults directly inside a folder."""
    return library.vaults(folder)


def page_above(folder: Path | str) -> Path | None:
    """Make the page above the vaults in a folder, or bring it up to date, and say where it is. qaudio makes it by itself once there are
    two; this makes it for one too. Without any vault left the page goes."""
    return library.write_page(Path(folder))


@dataclass(frozen=True)
class About:
    """What a vault holds."""

    id: str  # the vault's own, and that of every copy of it
    title: str
    purpose: str  # "music", "spoken", or what a person called it
    kind: str  # that purpose, in words
    words: dict[
        str, tuple[str, str]
    ]  # what a "recording" and its "centre", such as an artist, are called: one, and several
    in_place: bool
    looks_up: bool  # whether its settings let the sources be asked
    recordings: int
    seconds: float
    bytes: int
    names: int  # artists or shows, that have something of their own
    albums: int
    playlists: int
    missing: int  # recordings whose files were not there at the last scan
    years: tuple[int, int] | None  # the first and the last
    months: dict[str, int]  # how many are of each: 1942-06, or 1976 where no more is known
    page: Path | None


def about(root: Path | str) -> About:
    with Vault.open(root, read_only=True) as vault:
        ask = vault.database.execute
        [(many, seconds, size)] = ask(
            f"SELECT count(*), total(length_seconds), coalesce(sum(file_size_bytes), 0) FROM cx_recording WHERE {HERE}"
        )
        [(names, albums, lists, missing)] = ask(
            f"SELECT (SELECT count(DISTINCT name_id) FROM cx_credit JOIN cx_recording USING (recording_id) WHERE role = ? AND {HERE}),"
            f" (SELECT count(DISTINCT release_id) FROM cx_recording WHERE {HERE}), (SELECT count(*) FROM cx_playlist),"
            " (SELECT count(*) FROM cx_recording WHERE missing_since IS NOT NULL)",
            (vault.purpose.centre,),
        )
        [years] = ask(f"SELECT min(substr(cx_date, 1, 4)), max(substr(cx_date, 1, 4)) FROM cx_recording WHERE {HERE} AND cx_date IS NOT NULL")  # fmt: skip
        months = ask(f"SELECT substr(cx_date, 1, 7) AS month, count(*) FROM cx_recording WHERE {HERE} AND cx_date IS NOT NULL GROUP BY month ORDER BY month")  # fmt: skip
        purpose = vault.purpose
        return About(
            id=vault.config.vault_id, title=vault.name, purpose=purpose.purpose, kind=purpose.title, words=purpose.words,
            years=(int(years[0]), int(years[1])) if years[0] else None, in_place=vault.config.in_place, looks_up=vault.config.look_up, recordings=many, seconds=seconds, bytes=size,
            names=names, albums=albums, playlists=lists, missing=missing, months=dict(months), page=page(vault.root),
        )  # fmt: skip


@dataclass(frozen=True)
class Someone:
    """Someone with a part in the recordings of a vault: an artist, a show, a composer, a member of a cast."""

    name: str
    names: tuple[str, ...]  # as the files have them
    roles: tuple[str, ...]  # what they did, such as "artist" or "composer"
    recordings: int
    albums: int  # of their own
    picture: str | None  # up to 1,000 pixels
    link: str  # to them, on the page
    pages: tuple[str, ...]  # elsewhere, as `names.yaml` names them
    key: str = ""  # how the name is compared: who has the same one in another vault, or in qvideo, is called the same


def everyone(root: Path | str) -> list[Someone]:
    """Everyone in a vault, those on most recordings first."""
    with Vault.open(root, read_only=True) as vault:
        ask, at = vault.database.execute, _page(vault)
        written, parts = _lists(ask("SELECT name_id, spelling FROM cx_spelling ORDER BY uses DESC, spelling")), _lists(ask("SELECT DISTINCT name_id, role FROM cx_credit ORDER BY role"))  # fmt: skip
        return [
            Someone(
                name, tuple(written.get(one, (name,))), tuple(parts.get(one, ())), many, albums, _cover(picture),
                f"{at}#{'show' if 'show' in parts.get(one, ()) else 'artist'}={quote(name, safe='')}", tuple((link or "").splitlines()), key,
            )
            for one, name, key, link, picture, many, albums in ask(
                "SELECT n.name_id, name, name_key, link, picture, many, (SELECT count(*) FROM cx_release r WHERE r.name_id = n.name_id) FROM cx_name n"
                " JOIN (SELECT name_id, count(DISTINCT recording_id) AS many FROM cx_credit JOIN cx_recording USING (recording_id)"
                f" WHERE {HERE} GROUP BY name_id) USING (name_id) LEFT JOIN cx_portrait USING (name_id) ORDER BY many DESC, name")
        ]  # fmt: skip


@dataclass(frozen=True)
class Album:
    title: str
    by: str | None  # whose it is; None when it is of many, or not known
    year: int | None  # when it first came out
    recordings: int
    cover: str | None  # up to 1,000 pixels
    link: str  # to it, on the page


def albums(root: Path | str) -> list[Album]:
    """All albums of a vault, by whose they are, then by year."""
    with Vault.open(root, read_only=True) as vault:
        at = _page(vault)
        rows = vault.database.execute(
            "SELECT cx_album, album_key, name, a.cx_year, many, a.cover FROM cx_release a LEFT JOIN cx_name USING (name_id)"
            f" JOIN (SELECT release_id, count(*) AS many FROM cx_recording WHERE {HERE} GROUP BY release_id) USING (release_id)"
            " ORDER BY sort_name IS NULL, sort_name, a.cx_year, cx_album"
        ).fetchall()
    alike = Counter(
        (key, by) for _, key, by, *_ in rows
    )  # (told apart by their years, as the page does it)
    found = []
    for title, key, by, year, many, cover in rows:
        says = [("album", title), ("artist", by), ("year", year if alike[key, by] > 1 else None)]
        link = "&".join(f"{name}={quote(str(value), safe='')}" for name, value in says if value)
        found.append(Album(title, by, year, many, _cover(cover), f"{at}#{link}"))
    return found


@dataclass(frozen=True)
class Recording:
    fingerprint: str  # of its sound
    path: str  # from the vault
    title: str
    by: tuple[str, ...]  # the artists, or the show
    album: str | None
    date: str | None  # as much as is known: "1976", "1976-04" or "1976-04-02"
    seconds: float
    added: str  # UTC
    plays: int
    last_played: str | None  # UTC
    stars: float | None
    cover: str | None  # up to 1,000 pixels
    link: str  # to it, on the page


def recordings(root: Path | str, name: str | None = None) -> list[Recording]:
    """All recordings of a vault, by their dates; with a name, those that they have a part in."""
    with Vault.open(root, read_only=True) as vault:
        ask, at = vault.database.execute, _page(vault)
        some, given = HERE, list[str]()
        if name is not None:
            key = answers.read(vault.folder / answers.FILE).key(name)
            some += " AND r.recording_id IN (SELECT recording_id FROM cx_credit JOIN cx_name USING (name_id) WHERE name_key = ?)"
            given = [key]
        by = _lists(ask("SELECT recording_id, name FROM cx_credit JOIN cx_name USING (name_id) WHERE role = ? ORDER BY recording_id, position", (vault.purpose.centre,)))  # fmt: skip
        played = listening.counted(vault)
        return [
            Recording(
                sound, path, title or Path(path).stem, tuple(by.get(one, ())), album, date, seconds, added,
                *played.get(sound, (0, None, None)), _cover(cover), f"{at}#recording={sound[:16]}",
            )
            for one, sound, path, title, album, date, seconds, added, cover in ask(
                "SELECT recording_id, sound_sha256, file_path, cx_title, cx_album, r.cx_date, length_seconds, added_at, r.cover FROM"
                f" cx_recording r LEFT JOIN cx_release a USING (release_id) WHERE {some} ORDER BY r.cx_date, file_path", given)
        ]  # fmt: skip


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
    """Delete a vault that this program brought in: the `files` that came with it, as paths from its folder, every recording of these
    `imports`, and what qaudio made for it. What anyone put there themselves stays, and is said."""
    return remove.remove_vault(Path(root), files, imports)


def by_person(root: Path | str) -> dict[str, str]:
    """What a person did in a vault: a mark for `plays`, `stars`, `playlists`, `names` (who is who) and `notes`, each of which changes
    once they do more. To tell someone, before a vault goes, that it was used."""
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


def _cover(mark: str | None) -> str | None:
    return mark and f"{FOLDER}/covers/{mark}-l.jpg"


__all__ = [
    "LARGEST_CHANGE", "OPEN", "Page", "Player", "media_type",
    "About", "Album", "Back", "Busy", "Copied", "FoundOut", "Import", "Missing", "Pair", "QaudioError", "Recording", "Removed", "Server", "Someone", "Unsure",
    "about", "albums", "by_person", "choose", "copy_vault", "different", "everyone", "found_out", "history", "imports", "look_up", "measure", "missing", "page", "page_above", "probable", "rebuild",
    "recordings", "remove_vault", "same", "scan", "take_back", "take_in", "to_check", "use_in_place", "vaults", "write_links",
]  # fmt: skip
