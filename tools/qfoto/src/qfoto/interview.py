"""`qfoto` by itself: it asks, step by step, says what it will do, and does it (D28)."""

from __future__ import annotations

import os
import shlex
import shutil
import webbrowser
from collections import Counter
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from qfoto import cli, config, exiftool, index, intake
from qfoto import source as sources
from qfoto.errors import QfotoError
from qfoto.library import Library, has_files, language_found
from qfoto.months import MONTHS

MENU = (
    "Import photos",
    "Open the gallery",
    "Make or change albums",
    "Bring a library up to date, or make one of photos where they are",
    "Download street maps of where the photos were taken",
    "Exit",
)
THUMBNAILS = 200_000  # bytes for the two of a photo, about


def run() -> int:
    """Ask what to do until there is nothing more; the exit status."""
    print("\nqfoto: your photos, filed by date, with a gallery that opens by itself")
    print("Enter takes the answer in [brackets]. A folder can be dragged into this window.")
    asking = _Interview()
    first: int | None = 0
    try:
        while True:
            chosen = _choose("What would you like to do?", MENU, first)
            first = None
            if chosen == len(MENU) - 1:
                return 0
            try:
                (asking.take_in, asking.open, asking.albums, asking.update, asking.maps)[chosen]()
            except QfotoError as error:
                print(f"\n{error}")
    except EOFError:
        print()
        return 0


class _Interview:
    """What was answered last is the usual answer the next time."""

    root: Path | None = None
    source: Path | None = None

    # --- importing ---

    def take_in(self) -> None:
        exiftool.find()  # (or say now how to install it, not after all the questions)
        root = self._library_to_fill()
        there = Library.exists(root)
        settings = _settings_of(root) if there else config.new(month_language=_language(root))
        source, found = self._photos(root, settings)
        move = _copy_or_move(settings)
        own: dict[str, Any] = {} if there else _own_settings(settings)

        print(f"\n  Into:   {root}{'' if there else '  (a new library)'}")
        print(f"  From:   {source}")
        print(f"          {_counted(found)}")
        print(f"  How:    {'moved' if move else 'copied; the originals stay where they are'}")
        _room(root, found)
        if move:
            print(
                "\nEach original is removed once its copy is checked and recorded, and the library"
            )
            print("then holds the only copy. Photos that become JPEGs keep their originals.")

        what = "Move them now" if move else "Import them now"
        choices = (what, "Only show what would happen", "Do not import them")
        while True:
            chosen = _choose("Ready?", choices, None if move else 0)
            if chosen == 2:
                return
            if chosen == 0:
                break
            _try(root, source, move, own)
        self._import(root, source, move, own)

    def _import(self, root: Path, source: Path, move: bool, own: dict[str, Any]) -> None:
        print("\nPress Ctrl-C to stop. Run the same import again to pick up where it left off.")
        with cli.progress("photos") as (tell, cancelled):
            with Library.open(root) if Library.exists(root) else Library.create(root, **own) as to:
                result = intake.take_in(to, source, move=move, progress=tell, cancelled=cancelled)
        print(cli.said(result))
        page = index.page(root)
        if page:
            print(f"The gallery: {page}")
            if not result.stopped and _yes("Open it now?", True):
                webbrowser.open(page.as_uri())

    def _library_to_fill(self) -> Path:
        while True:
            root = _ask_path("Where should your photo library be?", self.root)
            if root is None:
                continue
            try:
                if root.is_file():
                    raise QfotoError(f"{root} is a file. The library is a folder.")
                if Library.exists(root):
                    with Library.open(root, read_only=True) as library:
                        [many] = library.database.execute(
                            "SELECT count(*) FROM cx_photo WHERE missing_since IS NULL"
                        ).fetchone()
                    print(
                        f"There is a library there, with {many:,} photos. New ones are added to it."
                    )
                else:
                    Library.check_free(root)
                    if not root.exists():
                        if not _yes(f"There is no folder {root} yet. Make it?", True):
                            continue
                    elif has_files(root):
                        print("There are files there already. They stay as they are.")
            except QfotoError as error:
                print(error)
                continue
            self.root = root
            return root

    def _photos(self, root: Path, settings: config.Config) -> tuple[Path, sources.Found]:
        while True:
            source = _ask_path("Where are the photos to import?", self.source)
            if source is None:
                continue
            if source.suffix.lower() in sources.PACKAGES:
                print(
                    "That is another program's own library, which qfoto does not take apart. Export"
                )
                print(
                    "the photos to a folder first. In Photos: File, Export, Export Unmodified Originals."
                )
                continue
            print("Looking at what is there...")
            try:
                found = sources.look(source, settings, root.resolve())
            except QfotoError as error:
                print(error)
                continue
            if not found.photos:
                print(f"There are no photos or videos in {source} that qfoto can take in.")
                continue
            self.source = source
            return source, found

    # --- the rest ---

    def _library_there(self) -> Path:
        while True:
            root = _ask_path("Where is the library?", self.root)
            if root is not None and root.is_dir():
                self.root = root
                return root
            if root is not None:
                print(f"There is no folder {root}.")

    def open(self) -> None:
        root = self._library_there()
        page = index.page(root) if Library.exists(root) else None
        if page is None:
            raise QfotoError(f"There is no qfoto library in {root}.")
        print(f"The gallery: {page}")
        webbrowser.open(page.as_uri())

    def albums(self) -> None:
        cli.main(["serve", str(self._library_there()), "--open"])

    def update(self) -> None:
        root = self._library_there()
        if not Library.exists(root):
            Library.check_free(root)
            print(
                "There is no library there yet. One is made of the photos in that folder, where they"
            )
            print("are: none is moved or renamed.")
            if not _yes("Go on?", True):
                return
        cli.main(["scan", str(root)])

    def maps(self) -> None:
        root = self._library_there()
        if not Library.exists(root):
            raise QfotoError(f"There is no qfoto library in {root}.")
        there = _settings_of(root).street_maps
        if there:
            how = _choose(
                "This library has street maps already.",
                ("Download what is missing", "Download all of them again, as they are today"),
                0,
            )
            cli.main(["maps", str(root), *(["--again"] if how else [])])
            return
        print(
            "\nThe gallery's own map shows countries, towns and main roads. Street maps are downloaded"
        )
        print("only for the places in your photos, and kept in the library, so they work offline.")
        print(
            "The map's server (Protomaps) can tell from this roughly where your photos were taken."
        )
        print("Later imports download what is missing for new places.")
        if _yes("Download them?", True):
            cli.main(["maps", str(root)])


# --- the steps of an import ---


def _settings_of(root: Path) -> config.Config:
    with Library.open(root, read_only=True) as library:
        return library.config


def _language(root: Path) -> str:
    return (language_found(root) if root.is_dir() else None) or "en"


def _copy_or_move(settings: config.Config) -> bool:
    choices = (
        "Copy them. The originals stay where they are.",
        "Move them. Each original is removed once its copy is checked.",
    )
    return _choose("Copy or move?", choices, int(settings.handling == "move")) == 1


def _own_settings(usual: config.Config) -> dict[str, Any]:
    """The settings of a new library, the usual ones or others."""
    months = MONTHS[usual.month_language]
    print("\nThe usual settings of a new library:")
    print("  names          by date, such as (2023-07-04) 18-30-05 [042].JPG")
    print(f"  folders        by year and month, such as 2023/7 - {months[6]}")
    print("  doubles        a photo that is already in the library is left out")
    print(f"  time zone      {usual.time_zone}, for videos that only say the time in UTC")
    settings: dict[str, Any] = {
        "month_language": usual.month_language,
        "time_zone": usual.time_zone,
    }
    if _yes("Use them?", True):
        return settings
    names = ("By date: (2023-07-04) 18-30-05 [042].JPG", "Their own: IMG_1234.JPG")
    settings["naming"] = ("date", "original")[_choose("Names of the photos", names, 0)]
    folders = (f"2023/7 - {months[6]}", f"2023/{months[6]}")
    settings["tree_style"] = ("extended", "simple")[_choose("Folders", folders, 0)]
    print("\nLanguages: " + ", ".join(f"{one} ({MONTHS[one][0]})" for one in sorted(MONTHS)))
    for key, question in (
        ("month_language", "Language of the month folders"),
        ("time_zone", "Time zone, such as Europe/Lisbon"),
    ):
        while True:
            answer = _ask(question, settings[key])
            try:
                config.new(**{**settings, key: answer})
            except QfotoError as error:
                print(error)
                continue
            settings[key] = answer
            break
    doubles = ("Leave it out", "Take it in again")
    asked = "A photo that is already in the library"
    settings["duplicates"] = ("skip", "keep")[_choose(asked, doubles, 0)]
    return settings


def _counted(found: sources.Found) -> str:
    videos = sum(one.kind.media == "video" for one in found.photos)
    convert = sum(one.kind.convert for one in found.photos)
    parts = [
        cli.count(len(found.photos) - videos, "photo") if videos < len(found.photos) else "",
        cli.count(videos, "video") if videos else "",
    ]
    said = " and ".join(part for part in parts if part)
    if convert:
        said += f"; {convert:,} of them HEIC, RAW or TIFF, which become JPEGs"
    left = Counter(why for _path, why in found.left if why not in sources.QUIET)
    left["it could not be opened"] += len(found.failed)
    for why, number in (+left).most_common():
        said += f"\n          {number:,} left where {'it is' if number == 1 else 'they are'}: {why}"
    return said


def _room(root: Path, found: sources.Found) -> None:
    """How much there is to copy, and the room for it. (A move copies first, too.)"""
    needed = len(found.photos) * THUMBNAILS
    for photo in found.photos:
        try:
            needed += photo.path.stat().st_size
        except OSError:
            pass  # (the import says so)
    place = root.absolute()
    while not place.exists():
        place = place.parent
    free = shutil.disk_usage(place).free
    print(f"  Room:   about {_size(needed)} needed, {_size(free)} free")
    if needed > free:
        print("          That may not be enough. What does not fit is left where it is.")


def _size(size: float) -> str:
    for unit in ("bytes", "KB", "MB"):
        if size < 1000:
            return f"{size:.0f} {unit}"
        size /= 1000
    return f"{size:,.1f} GB"


def _try(root: Path, source: Path, move: bool, own: dict[str, Any]) -> None:
    with cli.progress("photos") as (tell, cancelled):
        result = intake.dry_run(root, source, move=move, progress=tell, cancelled=cancelled, **own)
    done = result.of("transferred")
    print()
    for one in done[:20]:
        print(f"{one.source}  ->  {one.destination}")
    if len(done) > 20:
        print(f"and {len(done) - 20:,} more")
    print(cli.said(result))


# --- asking ---


def _ask(question: str, usual: str | None = None) -> str:
    return input(f"\n{question}{f' [{usual}]' if usual else ''} ").strip() or usual or ""


def _yes(question: str, usual: bool) -> bool:
    while True:
        answer = input(f"\n{question} [{'Y/n' if usual else 'y/N'}] ").strip().lower()
        if not answer:
            return usual
        if answer in ("y", "yes", "n", "no"):
            return answer[0] == "y"
        print("Please answer y or n.")


def _choose(question: str, choices: Sequence[str], usual: int | None) -> int:
    """One of the choices, by its number."""
    print(f"\n{question}")
    for number, choice in enumerate(choices, 1):
        print(f"  {number}. {choice}")
    brackets = f" [{usual + 1}]" if usual is not None else ""
    while True:
        answer = input(f"1-{len(choices)}{brackets}: ").strip()
        if not answer and usual is not None:
            return usual
        if answer.isdecimal() and 1 <= int(answer) <= len(choices):
            return int(answer) - 1
        print(f"Please give a number from 1 to {len(choices)}.")


def _ask_path(question: str, usual: Path | None) -> Path | None:
    answer = _ask(question, str(usual) if usual else None)
    return _path(answer) if answer else None


def _path(answer: str) -> Path:
    """A path as it was typed, in quotes, or dragged into the window, which writes `\\ ` for a space."""
    path = Path(answer).expanduser()
    if not path.exists() and os.name != "nt":
        try:
            words = shlex.split(answer)
        except ValueError:  # (an apostrophe in a name)
            words = []
        if len(words) == 1:
            path = Path(words[0]).expanduser()
    elif not path.exists():
        path = Path(answer.strip('"')).expanduser()
    return path.absolute()
