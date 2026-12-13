"""Turning what a person points at (a file, a folder or a zip) into the inputs a collector reads.

A zip is unpacked into a working folder first, safely: a member whose path would land outside that
folder is refused. A folder is searched for what the collector reads (every WhatsApp `_chat.txt`,
every Meta thread, …), and so are the zips at its top (a folder of WhatsApp chats exported one zip
each, a Takeout in several parts). A plain file is used as it is.
"""

from __future__ import annotations

import hashlib
import zipfile
from collections import Counter
from collections.abc import Sequence
from pathlib import Path
from typing import Callable, Optional


class InputError(Exception):
    """The source can't be used (not found, nothing in it, an unsafe zip).

    `summary` is the one-sentence answer; `details` are further lines that help find the cause. The
    text of the error is both, one per line, so a log, a job and a screen all carry them.
    """

    def __init__(self, message: str, details: Sequence[str] = ()) -> None:
        self.summary = message
        self.details = list(details)
        super().__init__("\n".join([message, *self.details]))


def shape(name: str) -> str:
    """A file name with the person taken out: letters become x (X for capitals), digits become 9.

    What is left shows the pattern (`(9999-99-99) 99 99 99 - Xxxxx Xxxxxxx.amr`) and the type of
    file, so it can be shown and pasted without repeating anyone's name, number or date.
    """
    stem, dot, suffix = name.rpartition(".")
    if not dot or not suffix or " " in suffix:
        stem, suffix, dot = name, "", ""

    def hide(text: str) -> str:
        return "".join(
            "9" if c.isdigit() else ("X" if c.isupper() else "x") if c.isalpha() else c
            for c in text
        )

    return hide(stem) + dot + suffix.lower()


def _sha256_file(path: Path, chunk_size: int = 1 << 20) -> str:
    """Return the hex SHA-256 digest of `path`, read in fixed-size chunks."""
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def unpack(archive: Path, workdir: Path) -> Path:
    """Extract a zip into `workdir/<name>-<hash>/` (once); returns that folder."""
    digest = _sha256_file(archive)[:10]
    target = workdir / f"{archive.stem}-{digest}"
    marker = target / ".unpacked"
    if marker.exists():
        return target
    target.mkdir(parents=True, exist_ok=True)
    root = target.resolve()
    try:
        with zipfile.ZipFile(archive) as bundle:
            for member in bundle.infolist():
                destination = (target / member.filename).resolve()
                if not destination.is_relative_to(root):
                    raise InputError(
                        f"The zip {archive.name} has an unsafe path: {member.filename}"
                    )
            bundle.extractall(target)
    except zipfile.BadZipFile as error:
        raise InputError(
            f"{archive.name} is not a readable zip file.",
            [
                f"The file is {archive.stat().st_size} bytes. A real zip begins with the letters PK; "
                "this does not (a download that stopped early, or a different kind of file with a "
                ".zip name, would look like this)."
            ],
        ) from error
    marker.write_text("done\n", encoding="utf-8")
    return target


def resolve(
    source: Path,
    find: Callable[[Path], list[Path]],
    workdir: Path,
    accept_files: bool = True,
    expects: str = "",
    hints: Optional[Callable[[list[Path]], list[str]]] = None,
) -> list[Path]:
    """The concrete inputs for `source`: itself (a file), or what `find` locates inside a folder or
    an unpacked zip. Raises `InputError` when there is nothing to read; then `expects` says what was
    being looked for and `hints` (given the files that were there) may say what looks wrong."""
    if not source.exists():
        raise InputError(f"Not found: {source}", _missing(source))
    folder: Optional[Path] = None
    if source.is_file() and source.suffix.lower() == ".zip":
        folder = unpack(source, workdir)
        found = find(folder) + _inside_zips(folder, find, workdir, wrapped=True)
    elif source.is_dir():
        folder = source
        found = find(source) + _inside_zips(source, find, workdir)
    elif accept_files:
        found = [source]
    else:
        found = []
    if not found:
        raise InputError(
            f"Nothing to import was found in {source}.",
            _what_was_seen(source, folder, expects, hints),
        )
    return sorted(found)


def _top_zips(folder: Path, wrapped: bool = False) -> list[Path]:
    """The zips at the top of a folder; for an unpacked zip (`wrapped`) also inside the one folder
    it holds, since a folder that was zipped up unpacks into a folder of its own. Zips further down
    are files someone sent in a conversation, not exports, and stay closed."""
    children = [p for p in folder.iterdir() if p.name != ".unpacked" and not _is_system(p, folder)]
    if wrapped and len(children) == 1 and children[0].is_dir():
        folder = children[0]
        children = [p for p in folder.iterdir() if not _is_system(p, folder)]
    return sorted(p for p in children if p.is_file() and p.suffix.lower() == ".zip")


def _inside_zips(
    folder: Path, find: Callable[[Path], list[Path]], workdir: Path, wrapped: bool = False
) -> list[Path]:
    """What `find` locates in each zip at the top of `folder`. A zip that can't be read stops the
    import, named, rather than being left out unseen."""
    found: list[Path] = []
    for archive in _top_zips(folder, wrapped):
        found += find(unpack(archive, workdir))
    return found


def _missing(source: Path) -> list[str]:
    parent = source.parent
    if parent.is_dir():
        count = sum(1 for _ in parent.iterdir())
        return [f"Its folder is there ({parent}, {count} items) but nothing in it has that name."]
    return [f"Its folder is not there either: {parent}. Check the spelling of the whole path."]


def _is_system(path: Path, root: Path) -> bool:
    parts = path.relative_to(root).parts
    return parts[0] == "__MACOSX" or any(part.startswith(".") for part in parts)


def _what_was_seen(
    source: Path,
    folder: Optional[Path],
    expects: str,
    hints: Optional[Callable[[list[Path]], list[str]]],
) -> list[str]:
    lines: list[str] = []
    if folder is None:
        lines.append(
            f"What Caixa saw: a single file ({shape(source.name)}), but this source needs a "
            "folder or a .zip."
        )
    else:
        kind = "a zip" if source.is_file() else "a folder"
        every = sorted(p for p in folder.rglob("*") if p.is_file() and p.name != ".unpacked")
        files = [p for p in every if not _is_system(p, folder)]
        ignored = len(every) - len(files)
        if not files:
            lines.append(f"What Caixa saw: {kind} that is empty.")
        else:
            folders = len({p.parent for p in files} - {folder})
            where = f" in {folders} folder{'s' if folders != 1 else ''}" if folders else ""
            lines.append(
                f"What Caixa saw: {kind} with {len(files)} file{'s' if len(files) != 1 else ''}{where}."
            )
            types = Counter(p.suffix.lower() or "(no extension)" for p in files)
            lines.append(
                "File types: " + ", ".join(f"{n} {t}" for t, n in types.most_common(6)) + "."
            )
            examples = ", ".join(f"'{shape(p.name)}'" for p in files[:5])
            lines.append(f"Examples (letters shown as x, digits as 9): {examples}.")
        if ignored:
            lines.append(f"{ignored} hidden or Mac system files were ignored.")
        top = set(_top_zips(folder, wrapped=source.is_file()))
        inner = [p for p in files if p.suffix.lower() == ".zip"]
        if inner:
            opened = sum(1 for p in inner if p in top)
            lines.append(
                f"It holds .zip files ({len(inner)}"
                + (f"; the {opened} at its top were opened too" if opened else "")
                + "). One further down is taken as a file sent in a conversation: to import it, "
                "choose that zip itself."
            )
        if hints and files:
            lines.extend(hints(files))
    if expects:
        lines.append(f"Looking for: {expects}.")
    return lines
