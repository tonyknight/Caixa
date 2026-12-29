"""The `about.md` files and pictures of the artists: written from what was found, put where they belong, and read
again whenever the vault is (Rules, section 16)."""

from __future__ import annotations

import hashlib
import json
import os
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any, Iterable

from qvideo import about, answers, facts, index, names, naming, stills
from qvideo.errors import QvideoError
from qvideo.files import write_bytes, write_text
from qvideo.lookup import found
from qvideo.lookup.pictures import FOLDER as WAITING
from qvideo.parallel import Gone, Workers
from qvideo.rows import modified_at
from qvideo.source import ABOUT, PORTRAIT
from qvideo.vault import FOLDER, MARK, Vault

OWN = f"{FOLDER}/about"  # for whoever has no folder, and in a vault that is used where it lies
STEM = "artist"  # of the picture in their folder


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
    """Which folder is whose. Artists go by their number."""

    def __init__(self, vault: Vault) -> None:
        ask = vault.database.execute
        self.in_place = vault.config.in_place
        self.said = answers.read(vault.folder / answers.FILE)
        self.by_key: dict[str, int] = {}
        self.name: dict[int, str] = {}
        keys: dict[int, set[str]] = defaultdict(set)
        for number, name, key in ask("SELECT name_id, name, name_key FROM cx_name"):
            self.name[number], self.by_key[key] = name, number
            keys[number] |= {names.key(name), names.key(naming.folder(name))}
        for spelling, number in ask("SELECT spelling, name_id FROM cx_spelling"):
            keys[number] |= {names.key(spelling), names.key(naming.folder(spelling))}
        many: dict[int, Counter[str]] = defaultdict(Counter)
        for path, number in ask(
            "SELECT file_path, name_id FROM cx_video JOIN cx_credit USING (video_id)"
            " WHERE role = 'artist' AND position = 1 AND missing_since IS NULL"
        ):
            first, inside, _ = path.partition("/")
            if inside and names.key(first) in keys[number]:
                many[number][first] += 1
        self.folder = {number: one.most_common(1)[0][0] for number, one in many.items()}
        self.owner = {folder: number for number, folder in self.folder.items()}

    def of(self, whom: int) -> str | None:
        """The folder into which something about an artist may be put."""
        return None if self.in_place else self.folder.get(whom)

    def whose(self, fields: dict[str, Any], path: str) -> int | None:
        """Whom a file is about: who its fields say, else whose folder it is in."""
        if name := fields.get(about.WHO):
            if number := self.by_key.get(self.said.key(str(name))):
                return number
        return self.owner.get(path.rpartition("/")[0])


def follow(vault: Vault, workers: Workers, seen: Iterable[Path] = ()) -> Report:
    """Bring texts and pictures in step: write what was found, and read what is there. `seen`: the `about.md`
    files that a scan came by."""
    report = Report()
    if "artist" not in vault.purpose.look_up:
        return report
    places = _Places(vault)
    texts = _read(vault, places, seen, report)
    known = {
        number: said
        for said in found.all(vault)
        if said["state"] == "found" and (number := places.by_key.get(said["key"]))
    }
    _put_pictures(vault, places, texts, known)
    _portraits(vault, places, texts, workers)
    _write(vault, places, texts, known, report)
    _keep(vault, texts, report)
    return report


def written(vault: Vault, workers: int | None = None) -> Report:
    """After looking up: put what was found into the vault, and on its page."""
    with index.keeping(vault), Workers(workers) as pool:
        return follow(vault, pool)


# --- What is there ---------------------------------------------------------------------------------------


def _read(vault: Vault, places: _Places, seen: Iterable[Path], report: Report) -> dict[int, _File]:
    """Every `about.md`, by whom it is about. Of two about the same, that in their folder is taken. What lies elsewhere, and is
    about nobody here, is somebody else's."""
    known = {
        path: (number, sha256)
        for path, number, sha256 in vault.database.execute("SELECT file_path, name_id, file_sha256 FROM cx_about ORDER BY about_id")
    }  # fmt: skip
    ours = [f"{OWN}/{one.name}" for one in sorted((vault.root / OWN).glob("*.md"))]
    elsewhere: list[str] = []
    if not places.in_place:  # (there, whatever is in the folders stays as it is)
        ours = [f"{folder}/{ABOUT}" for folder in places.owner] + ours
        elsewhere = [*known, *(naming.as_stored(path, vault.root) for path in seen)]
    there: dict[int, _File] = {}
    for path in dict.fromkeys((*ours, *elsewhere)):
        try:
            content = (vault.root / path).read_text("utf-8")
            number, sha256 = known.get(path, (None, None))
            if number is None or sha256 != _sha256(content):
                number = places.whose(about.read(content).fields, path)
        except (FileNotFoundError, NotADirectoryError):
            continue
        except (OSError, QvideoError, UnicodeDecodeError) as error:
            if path in ours:
                report.failed.append((path, str(error)))
                if number := places.whose({}, path):
                    there[number] = _File(path, "")  # it is left as it is
            continue
        if number is not None:
            there.setdefault(number, _File(path, content))
        elif path in ours:
            report.failed.append((path, "it does not say about whom here it is"))
    return there


# --- Pictures --------------------------------------------------------------------------------------------


def _put_pictures(vault: Vault, places: _Places, texts: dict[int, _File], known: dict[int, dict[str, Any]]) -> None:  # fmt: skip
    """Put what was fetched in its place."""
    for number, said in known.items():
        if (said.get("picture") or {}).get("waits"):
            _put(vault, places, texts, number, said)
            found.save(vault, said)


def _put(vault: Vault, places: _Places, texts: dict[int, _File], whom: int, said: dict[str, Any]) -> None:  # fmt: skip
    """Move a picture that waits to where it belongs, unless there is one that is the owner's."""
    waits = found.folder(vault) / WAITING / str(said["picture"].pop("waits"))
    mine = said.setdefault("written", {})
    folder, stem = _belongs(vault, places, texts, whom)
    to = vault.root / folder
    there = [one for one in _pictures_in(to) if one.stem.casefold() == stem.casefold()]
    try:
        if any(_mark(one.read_bytes()) != mine.get("picture") for one in there):
            waits.unlink(missing_ok=True)
            return
        content = waits.read_bytes()
        to.mkdir(parents=True, exist_ok=True)
        os.replace(waits, to / f"{stem}{waits.suffix}")
        for one in there:
            if one.name != f"{stem}{waits.suffix}":
                one.unlink()
    except OSError:
        return  # (the next look-up tries again)
    mine |= {"picture": _mark(content), "which": said["picture"]["file"]}


def picture(vault: Vault, whom: int, content: bytes, instead: str | None) -> str:
    """Make a picture that the owner gives the picture of an artist, and take it up; its name. `instead`: the one that was seen when
    this one was given; when there is another now, nothing is changed. No look-up replaces it, as it is not qvideo's own.
    """
    fine = stills.given(content)
    if fine is None:
        raise QvideoError("This file cannot be read as a picture. A JPEG, a PNG or a WebP is what is wanted.")  # fmt: skip
    content, ending = fine
    ask, places = vault.database.execute, _Places(vault)
    there = ask("SELECT file_path, picture FROM cx_portrait WHERE name_id = ?", (whom,)).fetchone()
    if (there and there[1]) != instead:
        raise QvideoError("There is another picture now. Load the page again to see it.")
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
    now = ask("SELECT picture FROM cx_portrait WHERE name_id = ?", (whom,)).fetchone()
    if not now or now[0] != hashlib.sha256(content).hexdigest()[:MARK]:
        raise QvideoError(f"{folder}/{stem}{ending} is written, but another picture is taken for theirs.")  # fmt: skip
    return str(now[0])


def _belongs(vault: Vault, places: _Places, texts: dict[int, _File], whom: int) -> tuple[str, str]:
    """The folder of a picture, and the name of its file without the ending."""
    if folder := places.of(whom):
        return folder, STEM
    text = texts.get(whom)
    if text and text.path.startswith(OWN):
        return OWN, Path(text.path).stem
    return OWN, _free(vault, places.name[whom])


def _pictures_in(folder: Path) -> list[Path]:
    try:
        return [
            folder / one
            for one in sorted(os.listdir(folder))
            if re.fullmatch(r"[^.].*\.(jpe?g|png|webp)", one, re.IGNORECASE)
        ]
    except OSError:
        return []


def _free(vault: Vault, name: str) -> str:
    """The name of a new file about someone, that no other has."""
    for one in naming.choices(f"{naming.folder(name)}.md"):
        if not (vault.root / OWN / one).exists():
            return Path(one).stem
    raise AssertionError("not reached")


def _portraits(vault: Vault, places: _Places, texts: dict[int, _File], workers: Workers) -> None:
    """Take up the pictures of the artists, in two sizes as the stills are."""
    there: dict[int, Path] = {}
    for number, folder in places.folder.items():
        some = [one for one in _pictures_in(vault.root / folder) if PORTRAIT.fullmatch(one.name)]
        if some:
            there[number] = some[0]
    whose = {Path(file.path).stem: number for number, file in texts.items() if file.path.startswith(OWN)}  # fmt: skip
    for number, name in places.name.items():
        if places.of(number) is None and number not in texts:
            whose.setdefault(naming.folder(name), number)
    for picture in _pictures_in(vault.root / OWN):
        if (one := whose.get(picture.stem)) is not None:
            there.setdefault(one, picture)
    ask = vault.database.execute
    before = {path: said for path, *said in ask("SELECT file_path, file_size_bytes, file_modified_at, picture FROM cx_portrait")}  # fmt: skip
    rows: dict[str, tuple[int, int, str]] = {}
    marks: dict[str, str | None] = {}
    new: list[tuple[str, Path]] = []
    for number, picture in there.items():
        path, stat = naming.as_stored(picture, vault.root), picture.stat()
        size, modified = stat.st_size, modified_at(stat.st_mtime_ns)
        rows[path] = number, size, modified
        said = before.get(path)
        if said and said[:2] == [size, modified] and _has_both(vault, said[2]):
            marks[path] = said[2]
        else:
            new.append((path, picture))

    def make(one: tuple[str, Path]) -> tuple[str, str | None]:
        try:
            return one[0], workers.do(stills.of_file, one[1], vault.stills)
        except (Gone, OSError):
            return one[0], None

    marks |= workers.in_order(make, new)
    with vault.database:
        ask("DELETE FROM cx_portrait")
        vault.database.executemany(
            "INSERT INTO cx_portrait (file_path, name_id, file_size_bytes, file_modified_at, picture) VALUES (?, ?, ?, ?, ?)",
            [(path, *row, marks[path]) for path, row in rows.items()],
        )


def _has_both(vault: Vault, mark: str | None) -> bool:
    return mark is not None and all((vault.stills / f"{mark}-{one}.jpg").exists() for one in "sl")


# --- Texts -----------------------------------------------------------------------------------------------


def _write(
    vault: Vault, places: _Places, texts: dict[int, _File], known: dict[int, dict[str, Any]], report: Report
) -> None:  # fmt: skip
    """The file about each of whom something was found."""
    made = about.template(vault.folder)
    pictures = dict(vault.database.execute("SELECT name_id, picture FROM cx_portrait"))
    broken = {path for path, _why in report.failed}
    for number, said in known.items():
        before = json.dumps(said, sort_keys=True)
        values = facts.artist(places.name[number], said)
        if not pictures.get(number) or pictures[number] != said.get("written", {}).get("picture"):
            for one in ("picture_by", "picture_from", "picture_licence"):
                values[one] = None  # it is another picture
        there = texts.get(number)
        if not (there and there.path in broken):
            _write_one(vault, places, texts, made, number, said, values, report)
        if json.dumps(said, sort_keys=True) != before:
            found.save(vault, said)


def _write_one(
    vault: Vault, places: _Places, texts: dict[int, _File], made: about.Template, whom: int, said: dict[str, Any],
    values: dict[str, Any], report: Report,
) -> None:  # fmt: skip
    mine, there = said.setdefault("written", {}), texts.get(whom)
    if not mine.pop("again", False) and there is None and "fields" in mine:
        return  # the owner took it away
    stamp = _stamp(made, values, there.content if there else None)
    if stamp == mine.get("stamp"):
        return  # it was all as it is now
    content, now = about.written(there.content if there else None, made, values, mine)
    if there is None:
        folder = places.of(whom)
        path = f"{folder}/{ABOUT}" if folder else f"{OWN}/{_free(vault, places.name[whom])}.md"
        there = texts[whom] = _File(path, "")
    try:
        if content != there.content:
            report.written += write_text(vault.root / there.path, content)
            there.content = content
        mine |= {**now, "stamp": _stamp(made, values, content)}
    except OSError as error:
        report.failed.append((there.path, error.strerror or str(error)))


def _stamp(made: about.Template, values: dict[str, Any], content: str | None) -> str:
    return _sha256(json.dumps([repr(made), values, content]))[:16]


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _mark(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()[:MARK]


def _keep(vault: Vault, texts: dict[int, _File], report: Report) -> None:
    """In the database, what the files say."""
    ask = vault.database.execute
    broken = {path for path, _why in report.failed}
    before = {path: (number, sha256) for path, number, sha256 in ask("SELECT file_path, name_id, file_sha256 FROM cx_about")}  # fmt: skip
    now = {file.path: (number, _sha256(file.content)) for number, file in texts.items() if file.path not in broken}  # fmt: skip
    contents = {file.path: file.content for file in texts.values()}
    with vault.database:
        for path in before:
            if before[path] != now.get(path):
                ask("DELETE FROM cx_about WHERE file_path = ?", (path,))
        for path, row in now.items():
            if before.get(path) != row:
                said = about.read(contents[path])
                ask(
                    "INSERT INTO cx_about (file_path, name_id, file_sha256, fields, body, notes) VALUES (?, ?, ?, ?, ?, ?)",
                    (path, *row, json.dumps(said.fields, ensure_ascii=False), said.text, said.notes),
                )  # fmt: skip
