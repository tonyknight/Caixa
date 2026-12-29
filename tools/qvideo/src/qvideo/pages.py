"""The pages one opens: that of a vault, and the one above several vaults (D7). Each has the scripts it runs
beside it, so that it can be opened wherever it is taken."""

from __future__ import annotations

import html
import json
import shutil
from importlib import resources
from pathlib import Path
from typing import Any

from qvideo.files import write_bytes, write_text
from qvideo.vault import FOLDER, Vault

VERSION = 1  # of the form of what the pages read
SCRIPTS = "address store query search values sort suggest lists rows tiles grid lines carry letters queue menu asking answering stars service portrait player screen keys coming details about box dashboard views library reading".split()  # core before them, page after
# The page's own files, read as qvideo starts: it may be updated while a long look-up runs, and what a running qvideo
# writes has to be of one version.
FILES = {
    one.name: one.read_bytes()
    for one in (resources.files("qvideo") / "page").iterdir()
    if one.is_file() and not one.name.startswith(".")
}


def call(data: Any) -> str:
    """A file that hands something to the page."""
    return f"qvideo.take({json.dumps(data, ensure_ascii=False, separators=(',', ':'))});\n"


def write_vault(vault: Vault, count: int) -> int:
    """`index.html` and the scripts it runs, which are copied into the vault whole; and the note that says
    what the folder is. How many files were written."""
    title, purpose = vault.name or vault.purpose.title, vault.purpose
    one, several = purpose.words["video"]
    example = {
        "artist": "The Paper Lanterns/[The Paper Lanterns] [Night Ferry] [1981].mp4",
        "day": "2004/(2004-07-04) 18-30-05 [Ana Cruz].mp4",
    }[purpose.centre]
    said = {
        "title": html.escape(title),
        "count": f"one {one}" if count == 1 else f"{count:,} {several}",
        "example": example,
        "centre": "artist" if purpose.centre == "artist" else "year",
        "none": "Unsorted" if purpose.centre == "artist" else "Undated",
    }
    written = 0
    note = vault.folder / "README.txt"
    if not note.exists():  # (its owner may have added to it)
        text = (resources.files("qvideo") / "data" / "README.txt").read_text("utf-8")
        written += write_text(note, _filled(text, said))
    return written + _write(vault.root, "index.html", said)


def write_library(root: Path, vaults: list[Path]) -> int:
    """The page above some vaults, which it finds as `library.js` says. How many files were written."""
    names = [one.name for one in vaults]
    written = int(
        write_text(
            root / FOLDER / "library.js",
            call({"version": VERSION, "title": root.name, "vaults": names}),
        )
    )
    said = {
        "title": html.escape(root.name),
        "vaults": "\n".join(f"<li>{html.escape(name)}</li>" for name in names),
    }
    return written + _write(root, "library.html", said)


def page(root: Path) -> Path | None:
    """Where the page of a vault or a library is; None when it has none yet."""
    for path in (root / "index.html", root / "qvideo.html"):
        if path.is_file() and _ours(path):
            return path
    return None


def _write(root: Path, name: str, said: dict[str, str]) -> int:
    written = _copy(root / FOLDER / "page" / "app")
    scripts = "\n".join(
        f'<script src=".qvideo/page/app/{one}.js"></script>' for one in ("core", *SCRIPTS, "page")
    )
    path = root / "index.html"
    if path.exists() and not _ours(path):
        path = root / "qvideo.html"  # someone's own page keeps its name
    text = _filled(FILES[name].decode("utf-8"), {**said, "scripts": scripts})
    return written + write_text(path, text)


def _filled(text: str, said: dict[str, str]) -> str:
    for name, value in said.items():
        text = text.replace("{{" + name + "}}", value)
    return text


def _ours(path: Path) -> bool:
    return 'name="generator" content="qvideo"' in path.read_text("utf-8", "replace")


def _copy(folder: Path) -> int:
    app = {name: content for name, content in FILES.items() if not name.endswith(".html")}
    written = sum(write_bytes(folder / name, content) for name, content in app.items())
    for old in folder.iterdir():
        if old.name not in app:  # an earlier qvideo's
            shutil.rmtree(old) if old.is_dir() else old.unlink()
    return written
