"""Bringing a vault into the box, and up to date (Istanbul/Obsidian, D5 to D12, R6; Rules, section 11).

`look` reads a vault and says what of it is new to the box, and writes nothing; `bring` puts it there. That happens in an order in
which it can be stopped, or killed, at any moment, and be run again:

1. What is about to be written is noted (`coming.json`), so that files which a killed import left are known as Caixa's own.
2. The files are put in place, each in one step.
3. The database is written, in one step.
4. The reader is drawn, as a whole."""

from __future__ import annotations

import json
import os
import shutil
import tempfile
from collections import Counter, defaultdict
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping, Optional

from caixa.box import Box
from caixa.collectors.base import Progress
from caixa.collectors.inputs import InputError
from caixa.vaults.names import gone as no_such
from caixa.vaults.names import wrong

from . import FOLDER, dates, reader, store, vault
from .dates import When
from .files import Mirror, Outcome, sha256, write_text
from .links import address, folded
from .store import Kept, Known, Stored, VaultRow
from .taking import Taken, Took, take_all
from .vault import Contents, Settings

COLLECTOR = store.COLLECTOR
#: The answer that a vault is one which the box has, in another place now.
IN, NEW = "in:", "new"

Tell = Callable[[Progress], None]


def quiet(_step: Progress) -> None:
    pass


# --- which vault it is ---


def rows(box: Optional[Box]) -> list[VaultRow]:
    return list(store.vaults_of(box).values()) if box is not None else []


def root(box: Box) -> Path:
    return box.root / FOLDER


def checked(box: Optional[Box], source: Path) -> Path:
    """The folder that is chosen, when it can be a vault at all."""
    source = Path(source).expanduser()
    if not source.is_dir():
        raise InputError(f"There is no folder {source}.")
    source = source.resolve()
    if box is not None:
        here = box.root.resolve()
        if source == here or here in source.parents:
            raise InputError("That is in this box already.", ["Choose a folder outside the box."])
        if source in here.parents:
            raise InputError("The box itself is in that folder.", ["Choose the vault's own folder, one that the box is not in."])
    return source


def scanned(source: Path) -> Contents:
    """What is in the folder, when it is one vault (D7)."""
    contents = vault.scan(source)
    if not (source / vault.SETTINGS).is_dir() and len(contents.vaults) > 1:
        raise InputError(
            f"There are several vaults in {source.name}: {vault.names(contents.vaults)}.", ["Choose the folder of one of them."]
        )
    if not contents.notes:
        raise InputError(f"There is no Markdown file in {source.name}.", why(contents.unreadable))
    return contents


def came_from(found: Iterable[VaultRow], source: Path) -> Optional[VaultRow]:
    """The vault of the box that came from this folder."""
    return next((one for one in found if one.source == str(source)), None)


def called(found: Iterable[VaultRow], name: str) -> Optional[VaultRow]:
    return next((one for one in found if folded(one.name) == folded(name)), None)


def unusable(name: str) -> Optional[str]:
    """Why a vault cannot be called this."""
    return "That is the name of the reader's own page." if folded(name) == "index.html" else wrong(name)


def which(found: list[VaultRow], source: Path, options: Mapping[str, Any]) -> tuple[str, Optional[VaultRow]]:
    """The vault's name in the box, and what the box has of it (D8)."""
    name, into = str(options.get("name") or "").strip(), str(options.get("into") or "").strip()
    here = came_from(found, source)
    if into.startswith(IN):
        chosen = called(found, into[len(IN) :])
        if chosen is None:
            raise no_such(into[len(IN) :])
        if here is not None and here != chosen:
            raise InputError(f"The box has this vault already, as {here.name}.")
        return chosen.name, chosen
    if here is not None:
        if name and folded(name) != folded(here.name):
            raise InputError(f"The box has this vault already, as {here.name}.", ["It keeps that name."])
        return here.name, here
    name = name or source.name
    if problem := unusable(name):
        raise InputError(problem)
    if other := called(found, name):
        raise InputError(
            f"The box has a vault that is called {other.name}, from another folder.",
            [
                f"If this is the same vault, in another place now, say so: into={IN}{other.name}.",
                "If it is another, give it a name of its own: name=…",
            ],
        )
    return name, None


# --- what is new in it ---


@dataclass
class Compared:
    """The notes of a vault against those that the box has of it, by their paths."""

    same: list[str] = field(default_factory=list)
    new: list[str] = field(default_factory=list)
    changed: list[str] = field(default_factory=list)
    moved: dict[str, str] = field(default_factory=dict)  # the new path → the old one
    back: list[str] = field(default_factory=list)  # it was gone, and is there again
    gone: list[str] = field(default_factory=list)  # it is gone since the last time
    stay: list[str] = field(default_factory=list)  # all that are not in the vault, or cannot be read, and stay as they are


def compare(known: Mapping[str, Known], there: Mapping[str, str], unread: Iterable[str] = ()) -> Compared:
    """`there`: path → SHA-256. `unread`: notes and folders that are there and could not be read."""
    found = Compared()
    unread = tuple(unread)
    for path, now in there.items():
        if path not in known:
            found.new.append(path)
        elif known[path].sha256 != now:
            found.changed.append(path)
        else:
            (found.back if known[path].gone else found.same).append(path)
    unread_folders = tuple(f"{one}/" for one in unread)
    waiting, away = [], {}
    for path in known:
        if path not in there:
            if path in unread or path.startswith(unread_folders):
                waiting.append(path)
            else:
                away[path] = True
    for by_name in (True, False):  # (of several with the same text, the one with the same name comes first)
        old: dict[tuple[str, str], list[str]] = defaultdict(list)
        for path in away:
            old[_alike(path, known[path].sha256, by_name)].append(path)
        new, found.new = found.new, []
        for path in new:
            same = old.get(_alike(path, there[path], by_name))
            if same and (by_name or there[path] != _NOTHING):  # (every empty note has the same text)
                found.moved[path] = same.pop(0)
                del away[found.moved[path]]
            else:
                found.new.append(path)
    found.gone = [path for path in away if not known[path].gone]
    found.stay = [*waiting, *away]
    return found


_NOTHING = sha256(b"")


def _alike(path: str, text: str, by_name: bool) -> tuple[str, str]:
    return text, folded(path.rsplit("/", 1)[-1]) if by_name else ""


@dataclass
class Look:
    """A vault as it is now, and what of it is new to the box."""

    source: Path
    name: str
    row: Optional[VaultRow]
    contents: Contents
    settings: Settings
    took: Took
    known: dict[str, Known]
    compared: Compared
    unread: dict[str, str]  # path, and why

    @property
    def notes(self) -> dict[str, Taken]:
        return {one.note.path: one for one in self.took.notes}

    def written(self, one: Taken) -> tuple[When, str]:
        """When a note was written, and what says so (D23)."""
        if one.note.created is not None:
            return one.note.created, "property"
        day = dates.daily(self.settings.daily)(address(one.note.path))
        if day is not None and (when := dates.on_day(day.year, day.month, day.day)):
            return when, "name"
        file, before = When(datetime.fromtimestamp(one.modified).astimezone(), "second"), self.before(one.note.path)
        if before is not None and before.by == "file" and (before.sha256 == one.sha256 or before.written.moment < file.moment):
            return before.written, "file"  # (a file that was only copied, or edited since, is not younger)
        return file, "file"

    def changed(self, one: Taken) -> Optional[datetime]:
        before = self.before(one.note.path)
        if before is not None and before.sha256 == one.sha256:
            return before.changed
        return datetime.fromtimestamp(one.modified).astimezone()

    def before(self, path: str) -> Optional[Known]:
        """The note as the box has it, wherever it was."""
        return self.known.get(self.compared.moved.get(path, path))


def look(box: Optional[Box], source: Path, options: Mapping[str, Any], workers: Optional[int] = None, tell: Tell = quiet) -> Look:
    source = checked(box, source)
    found = rows(box)
    name, row = which(found, source, options)
    contents, settings = scanned(source), vault.settings(source)
    total = len(contents.notes)
    took = take_all(
        source, contents.notes, settings.strict, workers,
        lambda done: tell(Progress("reading", done, total, f"Reading: {done:,} of {total:,} notes")),
    )  # fmt: skip
    unread = {**contents.unreadable, **dict(took.unreadable)}
    if box is not None:
        _one_of_each_name(box, took, unread)
    if box is not None and row is not None:
        with box.master(read_only=True) as master:
            known = store.known(master, row)
    else:
        known = {}
    compared = compare(known, {one.note.path: one.sha256 for one in took.notes}, unread)
    return Look(source, name, row, contents, settings, took, known, compared, unread)


def _one_of_each_name(box: Box, took: Took, unread: dict[str, str]) -> None:
    """`Boat.md` and `boat.md` are one file on a disk that does not tell capitals apart: then only the first can come."""
    many = Counter(folded(one.note.path) for one in took.notes)
    if all(number == 1 for number in many.values()) or tells_capitals_apart(box.root):
        return
    seen: dict[str, str] = {}
    for one in list(took.notes):
        path = one.note.path
        first = seen.setdefault(folded(path), path)
        if first != path:
            took.notes.remove(one)
            unread[path] = f"the box's disk cannot tell its name from {first}"


def free(box: Box) -> int:
    return shutil.disk_usage(box.root).free


def tells_capitals_apart(folder: Path) -> bool:
    with tempfile.NamedTemporaryFile(prefix=".caixa-a", dir=folder) as file:
        return not os.path.exists(os.path.join(folder, os.path.basename(file.name).swapcase()))


# --- putting it into the box ---


@dataclass
class Brought:
    row: VaultRow
    stored: Stored
    files: Outcome
    lost: list[str] = field(default_factory=list)  # neither in the vault nor in the box any more


def bring(box: Box, found: Look, workers: int, tell: Tell = quiet) -> Brought:
    folder, notes, compared = root(box) / found.name, found.notes, found.compared
    part = root(box) / reader.FOLDER / "part"
    shutil.rmtree(part, ignore_errors=True)
    wanted = {path: one.sha256 for path, one in notes.items()}
    journal = _Journal(box, found.name)
    ours = {path: {one.sha256} for path, one in found.known.items()}
    for path, before in journal.read().items():
        ours.setdefault(path, set()).update(before)
    leaving = {path: ours[path] for path in ours if path not in wanted and path not in compared.stay}
    journal.add({path: now for path, now in wanted.items() if path not in found.known or found.known[path].sha256 != now})
    total = len(wanted)

    def content(path: str) -> tuple[bytes, float]:
        data = found.source.joinpath(*path.split("/")).read_bytes()
        if sha256(data) != wanted[path]:
            raise OSError("It was changed while it was being read. Import again to bring it in.")
        return data, notes[path].modified

    folder.mkdir(parents=True, exist_ok=True)
    files = Mirror(folder, part).make(
        wanted, content, ours, leaving, workers,
        lambda done: tell(Progress("importing", done, total, f"Copying: {done:,} of {total:,} notes")),
    )  # fmt: skip
    came = [one for path, one in notes.items() if path not in files.failed]
    stay = [*compared.stay, *(path for path in files.failed if path in found.known and path in wanted)]
    rest = take_all(folder, stay, found.settings.strict, workers)
    lost = [path for path, _why in rest.unreadable]
    tell(Progress("storing", message="Recording the notes in the box"))
    now = datetime.now(timezone.utc).isoformat()
    keep = [_kept(found, one) for one in came] + [_staying(found, one, now) for one in rest.notes]
    with box.master() as master:
        number = master.start_import(COLLECTOR, found.source)
        row = found.row or store.add_vault(master, found.name, "folder", str(found.source), number)
        stored = store.save(master, row, keep, number)
        row = replace(row, kind="folder", source=str(found.source), strict=found.settings.strict, daily=found.settings.daily)
        row = store.update_vault(master, row, number)
        master.finish_import(number, stored.inserted, stored.updated, stored.unchanged, stored.linked)
        master.commit()
    journal.done()
    tell(Progress("rendering", message="Drawing the notes"))
    draw(box, row, came + rest.notes)
    draw_page(box)
    shutil.rmtree(part, ignore_errors=True)
    return Brought(row, stored, files, lost)


def _kept(found: Look, one: Taken) -> Kept:
    before = found.before(one.note.path)
    written, by = found.written(one)
    return Kept(one.note, one.sha256, written, by, found.changed(one), id=before.id if before else None)


def _staying(found: Look, one: Taken, now: str) -> Kept:
    """A note that stays as the box has it: it is gone from the vault, or could not be read this time."""
    before = found.known[one.note.path]
    gone = before.gone or (now if one.note.path in found.compared.gone else None)
    return Kept(one.note, one.sha256, before.written, before.by, before.changed, before.versions, gone, before.id)


class _Journal:
    """What an import is about to write, so that the next one knows it if this one does not reach its end."""

    def __init__(self, box: Box, name: str) -> None:
        self.at = box.work_dir("obsidian") / "coming.json"
        self.name = name

    def _all(self) -> dict[str, dict[str, list[str]]]:
        try:
            said = json.loads(self.at.read_text("utf-8"))
        except (OSError, ValueError):
            return {}
        return said if isinstance(said, dict) else {}

    def _write(self, said: dict[str, dict[str, list[str]]]) -> None:
        if said:
            write_text(self.at, json.dumps(said, ensure_ascii=False))
        else:
            self.at.unlink(missing_ok=True)

    def read(self) -> dict[str, list[str]]:
        return self._all().get(self.name, {})

    def add(self, coming: Mapping[str, str]) -> None:
        said = self._all()
        mine = said.setdefault(self.name, {})
        for path, now in coming.items():
            mine[path] = sorted({*mine.get(path, []), now})
        if mine:
            self._write(said)

    def done(self) -> None:
        said = self._all()
        if said.pop(self.name, None) is not None:
            self._write(said)


# --- the reader ---


def draw(box: Box, row: VaultRow, notes: Iterable[Taken]) -> None:
    """The reader's data of a vault, from its notes as they were read, and what the database says of them."""
    with box.master(read_only=True) as master:
        known = store.known(master, row)
    shown = [
        reader.Shown(one.note, one.html, now.written, now.by == "file", now.changed, now.versions, now.gone is not None)
        for one in notes
        if (now := known.get(one.note.path)) is not None
    ]
    reader.write_vault(root(box), about(row, len(shown)), shown)


def redraw(box: Box, workers: Optional[int] = None, tell: Tell = quiet) -> tuple[int, list[str]]:
    """Draw the reader again from the box alone, or take it out when there is no vault any more. How many notes it has, and those that
    are not in the box's folder."""
    vaults, missing, many = store.vaults_of(box), [], 0
    if not vaults:
        if (root(box) / reader.FOLDER).is_dir():
            shutil.rmtree(root(box) / reader.FOLDER)
            (root(box) / "index.html").unlink(missing_ok=True)
            if not any(root(box).iterdir()):
                root(box).rmdir()
        return 0, []
    for row in vaults.values():
        with box.master(read_only=True) as master:
            paths = list(store.known(master, row))

        def far(done: int, name: str = row.name, total: int = len(paths)) -> None:
            tell(Progress("rendering", done, total, f"{name}: {done:,} of {total:,} notes"))

        took = take_all(root(box) / row.name, paths, row.strict, workers, far)
        draw(box, row, took.notes)
        many += len(took.notes)
        missing += [f"{row.name}/{path}" for path, _why in took.unreadable]
    draw_page(box)
    return many, missing


def about(row: VaultRow, notes: int) -> reader.Vault:
    return reader.Vault(f"v{row.id}", row.name, {"notes": notes, "kind": row.kind, "updated": row.updated_at})


def draw_page(box: Box) -> None:
    """The page around all vaults."""
    with box.master(read_only=True) as master:
        many = store.counts(master)
        all_ = [about(row, many[row.name]) for row in store.vaults(master)]
    reader.write_page(root(box), all_, box.name)


def why(unread: Mapping[str, str], most: int = 5) -> list[str]:
    """Some of what could not be read, each with its reason."""
    said = [
        f"{path}: {reason}." if not reason.endswith(".") else f"{path}: {reason}" for path, reason in list(unread.items())[:most]
    ]
    return said + ([f"And {len(unread) - most:,} more."] if len(unread) > most else [])


__all__ = ["Brought", "Compared", "Look", "bring", "compare", "draw", "draw_page", "look", "redraw", "root", "rows", "which"]
