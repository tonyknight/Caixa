"""The `about.md` files and pictures of a vault: written from what was found, put where they belong, and read
again whenever the vault is (D26 to D29; Rules, section 15)."""

from __future__ import annotations

import hashlib
import json
import os
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any, Iterable, Sequence

from qaudio import about, answers, covers, facts, index, names, naming, reading
from qaudio.errors import QaudioError
from qaudio.files import write_bytes, write_text
from qaudio.lookup import found
from qaudio.lookup.pictures import FOLDER as WAITING
from qaudio.parallel import Workers
from qaudio.rows import modified_at
from qaudio.source import PORTRAIT
from qaudio.vault import FOLDER, Vault

OWN = f"{FOLDER}/about"  # for whoever has no folder, and in a vault that is used where it lies
Subject = tuple[str, int]  # 'artist', 'album' or 'show', and its number


@dataclass
class Report:
    """What was written, and what could not be read."""

    written: int = 0
    failed: list[tuple[str, str]] = field(default_factory=list)  # which file, and why


@dataclass
class _File:
    path: str  # from the vault
    content: str


class _Places:
    """Which folder is whose."""

    def __init__(self, vault: Vault) -> None:
        ask = vault.database.execute
        self.vault, self.in_place = vault, vault.config.in_place
        self.said = answers.read(vault.folder / answers.FILE)
        self.kind = vault.purpose.centre
        self.by_key: dict[str, int] = {}
        self.name: dict[int, str] = {}
        keys: dict[int, set[str]] = defaultdict(set)
        for number, name, key in ask("SELECT name_id, name, name_key FROM cx_name"):
            self.name[number], self.by_key[key] = name, number
            keys[number].add(names.key(name))
        for spelling, number in ask("SELECT spelling, name_id FROM cx_spelling"):
            keys[number].add(names.key(spelling))
        counted: dict[int, Counter[str]] = defaultdict(Counter)
        many: Counter[tuple[str, int]] = Counter()
        for path, number in ask(
            "SELECT file_path, coalesce(r.show_id, a.name_id, c.name_id) FROM cx_recording r LEFT JOIN cx_release a USING (release_id)"
            " LEFT JOIN cx_credit c ON c.recording_id = r.recording_id AND c.role = 'artist' AND c.position = 1 AND r.release_id IS NULL"
            " WHERE r.missing_since IS NULL"
        ):
            first, inside, _ = path.partition("/")
            if inside and number:
                many[first, number] += 1
        for (first, number), count in many.items():
            if names.key(first) in keys[number]:
                counted[number][first] = count
        self.folder = {number: one.most_common(1)[0][0] for number, one in counted.items()}
        self.owner = {folder: number for number, folder in self.folder.items()}
        self.album: dict[int, tuple[str, str, int | None, str | None]] = {}
        self.by_release: dict[str, int] = {}
        self.by_title: dict[str, list[int]] = defaultdict(list)
        self.album_in: dict[str, int] = {}
        for number, key, title, of, folder in ask(
            "SELECT release_id, release_key, cx_album, name_id, folder FROM cx_release"
        ):
            folder = None if folder in self.owner or folder in self.album_in else folder
            self.album[number], self.by_release[key] = (key, title, of, folder), number
            self.by_title[names.key(title)].append(number)
            if folder:
                self.album_in[folder] = number

    def of(self, subject: Subject) -> str | None:
        """The folder of an artist, a show or an album."""
        if self.in_place:
            return None
        kind, number = subject
        return self.album[number][3] if kind == "album" else self.folder.get(number)

    def called(self, subject: Subject) -> str:
        """Whom, or what, a file is about that is in no folder of theirs."""
        kind, number = subject
        if kind != "album":
            return self.name[number]
        _key, title, of, _folder = self.album[number]
        return f"{self.name[of]} - {title}" if of else title

    def subject(self, fields: dict[str, Any], path: str) -> Subject | None:
        """Whom a file is about: what its fields say, else whose folder it is in."""
        said = {one: str(fields[one]) for one in about.KINDS if fields.get(one)}
        folder = PurePosixPath(path).parent.as_posix()
        if "album" in said:
            some = self.by_title.get(names.key(said["album"]), [])
            if "artist" in said:
                of = self.by_key.get(self.said.key(said["artist"]))
                many = names.key(said["artist"]) in names.MANY
                some = [one for one in some if self.album[one][2] == (None if many else of)]
            if len(some) > 1:
                some = [one for one in some if one == self.album_in.get(folder)]
            if len(some) == 1:
                return "album", some[0]
        elif said:
            kind, name = next(iter(said.items()))
            if number := self.by_key.get(self.said.key(name)):
                return kind, number
        if folder in self.album_in:
            return "album", self.album_in[folder]
        return (self.kind, self.owner[folder]) if folder in self.owner else None


def follow(
    vault: Vault,
    workers: Workers,
    changed: set[int] | None = None,
    seen: Iterable[Path] = (),
) -> Report:
    """Bring texts and pictures in step: write what was found, and read what is there. `seen`: the `about.md`
    files that a scan came by. To `changed` go the recordings whose cover is another now."""
    report, places = Report(), _Places(vault)
    texts = _read(vault, places, seen, report)
    all = [(subject, said) for said in found.all(vault) if (subject := _subject_of(places, said))]
    known = {subject: said for subject, said in all if said["state"] == "found"}
    covered = _put_pictures(vault, places, texts, known)
    covered |= _portraits(vault, places, texts, workers)
    _stand_ins(vault, workers, all)
    if covered:
        songs = f"SELECT recording_id FROM cx_recording WHERE release_id IN ({','.join('?' * len(covered))})"
        these = {one for (one,) in vault.database.execute(songs, sorted(covered))}
        covers.keep(vault, workers, these)
        if changed is not None:
            changed |= these
    _write(vault, places, texts, known, report)
    _keep(vault, places, texts, report)
    return report


def left_behind(vault: Vault, moved: Iterable[tuple[str, str]]) -> None:
    """What lies in the folder of a show from which a scan took every episode (`moved`: from, and to). A person's picture goes
    with them, when all went to one show that has none. qaudio's own text and picture go: they are about what this show was
    taken for. All else stays, and so does the folder then."""
    to: dict[str, set[str]] = defaultdict(set)
    for before, after in moved:
        to[before.partition("/")[0]].add(after.partition("/")[0])
    there = {path.partition("/")[0] for (path,) in vault.database.execute("SELECT file_path FROM cx_recording WHERE missing_since IS NULL")}  # fmt: skip
    known = {
        said["key"]: said.get("written", {})
        for said in found.all(vault)
        if said["kind"] == vault.purpose.centre
    }
    for folder in set(to) - there:
        old, mine = vault.root / folder, known.get(names.key(folder), {})
        for picture in [one for one in _pictures_in(old) if PORTRAIT.fullmatch(one.name)]:
            if covers.mark(picture.read_bytes()) == mine.get("picture"):
                picture.unlink()
            elif len(to[folder]) == 1:
                new = vault.root / next(iter(to[folder]))
                if not any(PORTRAIT.fullmatch(one.name) for one in _pictures_in(new)):
                    naming.place(picture, new, picture.name)
        try:
            text = about.read((old / about.FILE).read_text("utf-8"))
            if not text.notes and text.text.strip() == str(mine.get("text", "")).strip() and text.fields == mine.get("fields"):  # fmt: skip
                (old / about.FILE).unlink()
        except (OSError, QaudioError, UnicodeDecodeError):
            pass  # (there is none, or it is a person's)
        naming.tidy(old, vault.root)


def written(vault: Vault, workers: int | None = None) -> Report:
    """After looking up: put what was found into the vault, and on its page."""
    with index.keeping(vault) as changes, Workers(workers) as pool:
        return follow(vault, pool, changes.recordings)


def _subject_of(places: _Places, said: dict[str, Any]) -> Subject | None:
    table = places.by_release if said["kind"] == "album" else places.by_key
    number = table.get(said["key"])
    return (said["kind"], number) if number else None


# --- What is there ---------------------------------------------------------------------------------------


def _read(
    vault: Vault, places: _Places, seen: Iterable[Path], report: Report
) -> dict[Subject, _File]:
    """Every `about.md`, by whom it is about. Of two about the same, the first is taken."""
    ask = vault.database.execute
    known = {path: rest for path, *rest in ask("SELECT file_path, kind, name_id, release_id, file_sha256 FROM cx_about ORDER BY about_id")}  # fmt: skip
    paths = dict.fromkeys(known)
    if not places.in_place:
        folders = (*places.owner, *places.album_in)
        paths |= dict.fromkeys(f"{folder}/{about.FILE}" for folder in folders)
    own = vault.root / OWN
    paths |= dict.fromkeys(f"{OWN}/{one.name}" for one in sorted(own.glob("*.md")))
    paths |= dict.fromkeys(naming.as_stored(path, vault.root) for path in seen)
    there: dict[Subject, _File] = {}
    for path in paths:
        try:
            content = (vault.root / path).read_text("utf-8")
            kind, name, album, sha256 = known.get(path, (None,) * 4)
            if sha256 == _sha256(content):
                there.setdefault((kind, name or album), _File(path, content))
                continue
            fields = about.read(content).fields
        except (FileNotFoundError, NotADirectoryError):
            continue
        except (OSError, QaudioError, UnicodeDecodeError) as error:
            report.failed.append((path, str(error)))
            if subject := places.subject({}, path):
                there[subject] = _File(path, "")  # it is left as it is
            continue
        subject = places.subject(fields, path)
        if subject is None:
            who = next((str(fields[one]) for one in reversed(about.KINDS) if fields.get(one)), "")
            report.failed.append((path, f"there is nothing here of {who}" if who else "it does not say whom it is about"))  # fmt: skip
        elif subject in there:
            report.failed.append((path, f"{there[subject].path} is about the same"))
        else:
            there[subject] = _File(path, content)
    return there


# --- Pictures --------------------------------------------------------------------------------------------


def _put_pictures(
    vault: Vault,
    places: _Places,
    texts: dict[Subject, _File],
    known: dict[Subject, dict[str, Any]],
) -> set[int]:
    """Put what was fetched in its place; the albums that have a cover now."""
    covered = set()
    for subject, said in known.items():
        changed = False
        if subject[0] != "album" and (picture := said.get("picture") or {}).get("waits"):
            _put(vault, places, texts, subject, said, picture, picture["file"])
            changed = True
        albums = [(places.by_release.get(key), one) for key, one in said.get("albums", {}).items()]
        for number, one in [(subject[1], said)] if subject[0] == "album" else albums:
            cover = one.get("cover") or {}
            if number and cover.get("waits"):
                if _put(vault, places, texts, ("album", number), one, cover, cover["which"]):
                    covered.add(number)
                changed = True
        if changed:
            found.save(vault, said)
    return covered


def _put(
    vault: Vault, places: _Places, texts: dict[Subject, _File], subject: Subject, said: dict[str, Any], picture: dict[str, Any],
    which: str,
) -> bool:  # fmt: skip
    """Move a picture that waits to where it belongs, unless there is one that is the owner's."""
    waits = found.folder(vault) / WAITING / str(picture.pop("waits"))
    mine = said.setdefault("written", {})
    folder, stem = _belongs(vault, places, texts, subject)
    to = vault.root / folder
    there = [one for one in _pictures_in(to) if one.stem.casefold() == stem.casefold()]
    try:
        for one in there:
            if covers.mark(one.read_bytes()) != mine.get("picture"):
                waits.unlink(missing_ok=True)
                return False
        content = waits.read_bytes()
        to.mkdir(parents=True, exist_ok=True)
        os.replace(waits, to / f"{stem}{waits.suffix}")
        for one in there:
            if one.name != f"{stem}{waits.suffix}":
                one.unlink()
    except OSError:
        return False  # (the next look-up tries again)
    mine |= {"picture": covers.mark(content), "which": which}
    return True


def _belongs(vault: Vault, places: _Places, texts: dict[Subject, _File], subject: Subject) -> tuple[str, str]:  # fmt: skip
    """The folder of a picture, and the name of its file without the ending."""
    if folder := places.of(subject):
        return folder, "cover" if subject[0] == "album" else subject[0]
    text = texts.get(subject)
    if text and text.path.startswith(OWN):
        return OWN, Path(text.path).stem
    return OWN, _free(vault, places.called(subject))


def photo(vault: Vault, whom: Subject, content: bytes, instead: str | None) -> str:
    """Make a picture that the owner gives the photo of an artist or a show, and take it up; its name. `instead`: the one
    that was seen when this one was given; when there is another now, nothing is changed. No look-up replaces it, as it is not
    qaudio's own."""
    fine = covers.given(content)
    if fine is None:
        raise QaudioError("This file cannot be read as a picture. A JPEG, a PNG or a WebP is what is wanted.")  # fmt: skip
    content, ending = fine
    ask, places = vault.database.execute, _Places(vault)
    there = ask("SELECT file_path, picture FROM cx_portrait WHERE name_id = ?", (whom[1],)).fetchone()  # fmt: skip
    if (there and there[1]) != instead:
        raise QaudioError("There is another photo now. Load the page again to see it.")
    if there:  # it takes the place of that one, wherever it is
        path = PurePosixPath(there[0])
        folder, stem = path.parent.as_posix(), path.stem
    else:
        folder, stem = _belongs(vault, places, _read(vault, places, (), Report()), whom)
    to = vault.root / folder
    write_bytes(to / f"{stem}{ending}", content)
    for one in _pictures_in(to):
        if one.stem.casefold() == stem.casefold() and one.suffix.casefold() != ending:
            one.unlink()
    written(vault, workers=1)
    now = ask("SELECT picture FROM cx_portrait WHERE name_id = ?", (whom[1],)).fetchone()
    if not now or now[0] != covers.mark(content):
        raise QaudioError(f"{folder}/{stem}{ending} is written, but another picture is taken for the photo.")  # fmt: skip
    return str(now[0])


def _pictures_in(folder: Path) -> list[Path]:
    try:
        return [
            folder / one
            for one in sorted(os.listdir(folder))
            if re.fullmatch(r".+\.(jpe?g|png|webp)", one, re.IGNORECASE)
        ]
    except OSError:
        return []


def _file_name(name: str) -> str:
    """The name of a file about one who has no folder: a `/` in it is no folder."""
    return naming.file(naming.inside(name), ".md")


def _free(vault: Vault, name: str) -> str:
    """The name of a new file about someone, that no other has."""
    for one in naming.choices(_file_name(name)):
        if not (vault.root / OWN / one).exists():
            return Path(one).stem
    raise AssertionError("not reached")


def _portraits(
    vault: Vault, places: _Places, texts: dict[Subject, _File], workers: Workers
) -> set[int]:
    """Take up the pictures of artists and shows, in two sizes as covers are; and those of albums in `about/`; the
    albums that have another now."""
    there: dict[Subject, Path] = {}
    if not places.in_place:
        for number, folder in places.folder.items():
            some = [one for one in _pictures_in(vault.root / folder) if PORTRAIT.fullmatch(one.name)]  # fmt: skip
            if some:
                there[places.kind, number] = some[0]
    beside = {one.stem: one for one in _pictures_in(vault.root / OWN)}
    whose = {Path(file.path).stem: subject for subject, file in texts.items() if file.path.startswith(OWN)}  # fmt: skip
    once: dict[str, Subject] = {}  # (the names that qaudio gave before it minded a `/`, for those who still have one)
    for subject in list(_with_files(vault, places)):
        if subject not in texts:
            name = places.called(subject)
            whose.setdefault(Path(_file_name(name)).stem, subject)
            once.setdefault(Path(naming.file(name, ".md")).stem, subject)
    for stem, picture in beside.items():
        if stem in whose:
            there.setdefault(whose[stem], picture)
    for stem, picture in beside.items():
        if stem not in whose and stem in once:
            there.setdefault(once[stem], picture)
    ask = vault.database.execute
    before = {
        path: (size, modified, mark)
        for path, size, modified, mark in ask("SELECT file_path, file_size_bytes, file_modified_at, picture FROM cx_portrait")
    }  # fmt: skip
    have = covers.in_both_sizes(vault)
    rows, tasks = {}, []
    for subject, picture in there.items():
        stat = picture.stat()
        path = naming.as_stored(picture, vault.root)
        now = stat.st_size, modified_at(stat.st_mtime_ns)
        rows[path] = subject, now
        if path not in before or before[path][:2] != now or before[path][2] not in have:
            tasks.append(covers.Task(str(picture), None, str(vault.covers)))
    made: dict[str, str | None] = {path: before[path][2] for path in rows if path in before}
    for piece, marks in workers.in_order(
        lambda some: (some, reading.one_by_one(workers, covers.make, some, lambda one: None)),
        reading.pieces(tasks, covers.PIECE),
    ):
        for task, mark in zip(piece, marks):
            made[naming.as_stored(Path(task.path), vault.root)] = mark or None
    of_albums = "SELECT release_id, picture FROM cx_portrait WHERE release_id IS NOT NULL"
    were = set(ask(of_albums))
    with vault.database:
        ask("DELETE FROM cx_portrait")
        for path, ((kind, number), now) in rows.items():
            whose_name, whose_album = (None, number) if kind == "album" else (number, None)
            ask(
                "INSERT INTO cx_portrait VALUES (?, ?, ?, ?, ?, ?)",
                (path, whose_name, whose_album, *now, made.get(path)),
            )
    return {album for album, _picture in were ^ set(ask(of_albums))}


def _stand_ins(vault: Vault, workers: Workers, all: Sequence[tuple[Subject, dict[str, Any]]]) -> None:  # fmt: skip
    """Give every artist the cover that was looked up to stand for them, in two sizes as covers are."""
    waits, have = found.folder(vault) / WAITING, covers.in_both_sizes(vault)
    ask = vault.database.execute
    before: dict[int, str] = dict(  # (a show has one of its files': `covers.py`)
        ask("SELECT name_id, cover FROM cx_name WHERE cover IS NOT NULL AND name_id NOT IN"
            " (SELECT show_id FROM cx_recording WHERE show_id IS NOT NULL)")
    )  # fmt: skip
    now = {
        number: waits / record["file"]
        for (kind, number), said in all
        if kind == "artist" and (record := said.get("record"))
    }
    new = {path: covers.Task(str(path), None, str(vault.covers)) for path in now.values() if path.stem not in have}  # fmt: skip
    for marks in workers.in_order(
        lambda some: reading.one_by_one(workers, covers.make, some, lambda one: None),
        reading.pieces(list(new.values()), covers.PIECE),
    ):
        have.update(filter(None, marks))
    given = {number: path.stem for number, path in now.items() if path.stem in have}
    with vault.database:
        for number in before.keys() | given.keys():
            if before.get(number) != given.get(number):
                ask("UPDATE cx_name SET cover = ? WHERE name_id = ?", (given.get(number), number))


def _with_files(vault: Vault, places: _Places) -> Iterable[Subject]:
    """Those whose file, or picture, is in `about/`."""
    for number in places.name:
        if places.of((places.kind, number)) is None:
            yield places.kind, number
    for number in places.album:
        if places.of(("album", number)) is None:
            yield "album", number


# --- Texts -----------------------------------------------------------------------------------------------


def _write(
    vault: Vault, places: _Places, texts: dict[Subject, _File], known: dict[Subject, dict[str, Any]], report: Report
) -> None:  # fmt: skip
    """Every file that what was found says something about."""
    made = {kind: about.template(kind, vault.folder) for kind in about.KINDS}
    pictures = {
        number: mark
        for number, mark in vault.database.execute("SELECT name_id, picture FROM cx_portrait")
    }
    broken = {path for path, _why in report.failed}
    for subject, said in known.items():
        before = json.dumps(said, sort_keys=True)
        some: list[tuple[Subject, dict[str, Any], dict[str, Any]]] = []
        kind, number = subject
        if kind == "album":
            _key, title, of, _folder = places.album[number]
            some.append((subject, said, facts.album(title, "Various Artists", said, said["asked_at"])))  # fmt: skip
        else:
            values = getattr(facts, kind)(places.name[number], said)
            if not pictures.get(number) or pictures[number] != said.get("written", {}).get(
                "picture"
            ):
                for one in ("picture_by", "picture_from", "picture_licence"):
                    values[one] = None  # it is another picture
            some.append((subject, said, values))
        for key, one in said.get("albums", {}).items() if kind == "artist" else []:
            if "musicbrainz" in one and (release := places.by_release.get(key)):
                title = places.album[release][1]
                some.append((("album", release), one, facts.album(title, places.name[number], one, said["asked_at"])))  # fmt: skip
        for whom, it, values in some:
            _write_one(vault, places, texts, broken, made[whom[0]], whom, it, values, report)
        if json.dumps(said, sort_keys=True) != before:
            found.save(vault, said)


def _write_one(
    vault: Vault, places: _Places, texts: dict[Subject, _File], broken: set[str], made: about.Template, whom: Subject,
    said: dict[str, Any], values: dict[str, Any], report: Report,
) -> None:  # fmt: skip
    mine = said.setdefault("written", {})
    there = texts.get(whom)
    if there and there.path in broken:
        return
    if not mine.pop("again", False) and there is None and "fields" in mine:
        return  # the owner took it away
    stamp = _stamp(made, values, there.content if there else None)
    if stamp == mine.get("stamp"):
        return  # it was all as it is now
    content, now = about.written(there.content if there else None, made, values, mine)
    if there is None:
        there = texts[whom] = _File(_path(vault, places, whom), "")
    try:
        if content != there.content:
            report.written += write_text(vault.root / there.path, content)
            there.content = content
        mine |= {**now, "stamp": _stamp(made, values, content)}
    except OSError as error:
        report.failed.append((there.path, error.strerror or str(error)))


def _path(vault: Vault, places: _Places, whom: Subject) -> str:
    """Where a new file about someone belongs."""
    folder = places.of(whom)
    return f"{folder}/{about.FILE}" if folder else f"{OWN}/{_free(vault, places.called(whom))}.md"


def note(vault: Vault, whom: Subject, text: str, before: str) -> None:
    """Write someone's notes into the file about them, or into a new one. `before`: the notes that were seen when these were written;
    when there are others now, nothing is written."""
    ask, places = vault.database.execute, _Places(vault)
    kind, number = whom
    ids = (None, number) if kind == "album" else (number, None)
    known = ask("SELECT file_path FROM cx_about WHERE name_id IS ? AND release_id IS ? ORDER BY about_id", ids).fetchone()  # fmt: skip
    path = known[0] if known else _path(vault, places, whom)
    try:
        there = _content(vault.root / path)
        if there is not None:
            said = about.read(there)
            subject = places.subject(said.fields, path)
            if subject is None or (subject[0] == "album", subject[1]) != (kind == "album", number):
                raise QaudioError("it is about something else")
            if said.notes != before.strip():
                raise QaudioError(
                    "its notes were changed meanwhile. Load the page again to see them"
                )
    except (QaudioError, UnicodeDecodeError) as error:
        raise QaudioError(f"Nothing was written into {path}: {error}.") from error
    if kind == "album":
        _key, title, of, _folder = places.album[number]
        values = {"name": title, "artist": places.name[of] if of else "Various Artists"}
    else:
        values = {"name": places.name[number]}
    content = about.noted(there, about.template(kind, vault.folder), values, text)
    write_text(vault.root / path, content)
    with vault.database:
        _remember(vault, path, [kind, *ids, _sha256(content)], content)


def _content(path: Path) -> str | None:
    try:
        return path.read_text("utf-8")
    except FileNotFoundError:
        return None


def _stamp(made: about.Template, values: dict[str, Any], content: str | None) -> str:
    return _sha256(json.dumps([repr(made), values, content]))[:16]


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _keep(vault: Vault, places: _Places, texts: dict[Subject, _File], report: Report) -> None:
    """In the database, what the files say."""
    ask = vault.database.execute
    before = {path: rest for path, *rest in ask("SELECT file_path, kind, name_id, release_id, file_sha256 FROM cx_about")}  # fmt: skip
    broken = {path for path, _why in report.failed}
    rows = {}
    for (kind, number), file in texts.items():
        if file.path not in broken:
            ids = (None, number) if kind == "album" else (number, None)
            sha256 = _sha256(file.content)
            rows[file.path] = [kind, *ids, sha256], file.content
    with vault.database:
        for path in set(before) - set(rows):
            ask("DELETE FROM cx_about WHERE file_path = ?", (path,))
        for path, (row, content) in rows.items():
            if before.get(path) != row:
                _remember(vault, path, row, content)


def _remember(vault: Vault, path: str, row: list[Any], content: str) -> None:
    """What one file says. `row`: its kind, whom it is about, and its fingerprint."""
    said, ask = about.read(content), vault.database.execute
    ask("DELETE FROM cx_about WHERE file_path = ?", (path,))
    ask(
        "INSERT INTO cx_about (file_path, kind, name_id, release_id, file_sha256, fields, body, notes) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (path, *row, json.dumps(said.fields, ensure_ascii=False), said.text, said.notes),
    )
