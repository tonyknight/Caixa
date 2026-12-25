"""`qaudio` by itself: it asks, step by step, says what it will do, and does it (R18)."""

from __future__ import annotations

import os
import shlex
import shutil
import webbrowser
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

from qaudio import cli, importer, library, pages, purposes, reading, telling
from qaudio import source as sources
from qaudio.errors import QaudioError
from qaudio.parallel import Workers
from qaudio.vault import FOLDER, Vault, vaults_in

MENU = (
    "Import music or spoken word",
    "Open the player",
    "Bring a vault up to date with its files",
    "Who is who: names that may be one, and artists of whom several are known",
    "Take over what Apple Music or iTunes knows: plays, stars, playlists",
    "Exit",
)
COPY, MOVE, HERE = range(3)
HOW = (
    "Copy it into a vault. The originals stay where they are.",
    "Move it into a vault. Each original is removed once its copy is checked.",
    "Use it where it is. Nothing is moved, renamed or changed: for a folder that Apple Music, or you, keep in order.",
)
STATS = 200  # files a worker looks up at a time


def run() -> int:
    """Ask what to do until there is nothing more; the exit status."""
    print(
        "\nqaudio: music and spoken word in folders that last, with a player that opens by itself"
    )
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
                (asking.take_in, asking.open, asking.update, asking.who, asking.history)[chosen]()
            except QaudioError as error:
                print(f"\n{error}")
    except EOFError:
        print()
        return 0


@dataclass
class _Audio:
    """What there is to take in."""

    folder: Path
    files: int
    size: int
    failed: int  # folders that could not be opened


class _Interview:
    """What was answered last is the usual answer the next time."""

    root: Path | None = None  # the vault
    source: Path | None = None
    purpose: str = purposes.NAMES[0]

    # --- importing ---

    def take_in(self) -> None:
        kinds = ("Music", "Spoken word, such as old radio shows")
        self.purpose = purposes.NAMES[
            _choose("What is it?", kinds, purposes.NAMES.index(self.purpose))
        ]
        audio = self._audio()
        how = _choose("What shall be done with it?", HOW, COPY)
        if how == HERE:
            return self._where_it_lies(audio)
        root = self._vault_to_fill(audio)
        there = Vault.exists(root)
        what = purposes.known(self.purpose).title.lower()
        print(f"\n  Into:   {root}{'' if there else f'  (a new vault for {what})'}")
        print(f"  From:   {audio.folder}")
        print(f"          {_counted(audio)}")
        print(
            f"  How:    {'moved' if how == MOVE else 'copied; the originals stay where they are'}"
        )
        _room(root, audio)
        if how == MOVE:
            print(
                "\nEach original is removed once its copy is checked and recorded, and the vault then"
            )
            print("holds the only copy. What has to be converted keeps its original.")
        now = "Move it now" if how == MOVE else "Import it now"
        choices = (now, "Only show what would happen", "Do not import it")
        while True:
            chosen = _choose("Ready?", choices, None if how == MOVE else 0)
            if chosen == 2:
                return
            if chosen == 0:
                break
            _try(root, audio.folder, self.purpose, how == MOVE)
        print("\nPress Ctrl-C to stop. The same import again goes on from there.")
        with cli.open_or_make(root, self.purpose) as vault:
            cli.taken_in(vault, audio.folder, how == MOVE, then=_listen)

    def _where_it_lies(self, audio: _Audio) -> None:
        root = audio.folder
        if not root.is_dir():
            raise QaudioError("Only a folder can be used where it is.")
        if not Vault.exists(root):
            Vault.check_free(root, in_place=True)
            print(f"\n  Folder: {root}")
            print(f"          {_counted(audio)}")
            print(
                f"\nqaudio adds a page, index.html, and a folder of its own, {FOLDER}. Nothing else in it is touched."
            )
            if not _yes("Go on?", True):
                return
        self.root = root
        print("\nPress Ctrl-C to stop. It goes on from there the next time.")
        with cli.open_or_make(root, self.purpose, in_place=True) as vault:
            cli.scanned(vault, then=_listen)

    def _audio(self) -> _Audio:
        while True:
            source = _ask_path("Where is it? A folder, or one file.", self.source)
            if source is None:
                continue
            if source.suffix.lower() in sources.PACKAGES:
                print(
                    "That is another program's own file. The music itself is in a folder: in Music, look under"
                )
                print("Settings, Files; it is mostly in Music/Music/Media, in your home folder.")
                continue
            print("Looking at what is there...")
            try:
                found = sources.look(source)
            except QaudioError as error:
                print(error)
                continue
            audio = [one for one in found.files if sources.named_audio(one)]
            if not audio:
                print(f"There is no audio in {source}.")
                continue
            self.source = source
            return _Audio(source, len(audio), _size_of(audio), len(found.failed))

    def _vault_to_fill(self, audio: _Audio) -> Path:
        what = purposes.known(self.purpose).title.lower()
        while True:
            root = _ask_path(f"In which folder should your {what} be? It can be a new one.", self._usual())  # fmt: skip
            if root is None:
                continue
            try:
                if root.is_file():
                    raise QaudioError(f"{root} is a file. A vault is a folder.")
                if root == audio.folder:
                    raise QaudioError(
                        "That is where it is now. Choose another folder, or use it where it is."
                    )
                if Vault.exists(root):
                    self._fits(root)
                else:
                    Vault.check_free(root)
                    if not root.exists():
                        if not _yes(f"There is no folder {root} yet. Make it?", True):
                            continue
                    elif any(not one.name.startswith(".") for one in root.iterdir()):
                        print(f"There is something in {root} already. It stays as it is, but audio in it becomes part")  # fmt: skip
                        print("of the vault at the next scan.")
                        if not _yes("Use this folder all the same?", False):
                            continue
            except (QaudioError, OSError) as error:
                print(error)
                continue
            self.root = root
            return root

    def _usual(self) -> Path | None:
        """The last vault, when it is one for this."""
        fits = (
            self.root
            and Vault.exists(self.root)
            and _about(self.root)[0].purpose.purpose == self.purpose
        )
        return self.root if fits else None

    def _fits(self, root: Path) -> None:
        vault, many = _about(root)
        words, title = vault.purpose.words["recording"], vault.purpose.title.lower()
        if vault.purpose.purpose != self.purpose:
            raise QaudioError(
                f"The vault there is for {title}. Choose another folder: each has a vault of its own."
            )
        if vault.config.in_place:
            raise QaudioError(
                "The files of that vault are used where they are, and qaudio puts none there. Put them there yourself, and"
                " bring the vault up to date."
            )
        print(f"There is a vault there, with {telling.count(many, words)}. New ones are added.")

    # --- the rest ---

    def _vault_there(self) -> Path:
        """A vault, or a folder with several."""
        while True:
            root = _ask_path("Where is the vault?", self.root)
            if root is None:
                continue
            if Vault.exists(root) or vaults_in(root):
                self.root = root
                return root
            print(f"There is no vault in {root}." if root.is_dir() else f"There is no folder {root}.")  # fmt: skip

    def open(self) -> None:
        root = self._vault_there()
        ways = (
            "With everything: playlists, stars and notes are kept in the vault. It runs until you press Ctrl-C.",
            "Only the page. Nothing has to run for it.",
        )
        if _choose("How?", ways, 0) == 0:
            cli.main(["serve", str(root), "--open"])
        elif page := pages.page(root):
            print(f"The page: {page}")
            webbrowser.open(page.as_uri())
        else:
            raise QaudioError(f"{root} has no page yet. Bring it up to date, and it has.")

    def update(self) -> None:
        cli.main(["scan", str(self._vault_there())])

    def who(self) -> None:
        root = self._vault_there()
        for one in [root] if Vault.exists(root) else library.vaults(root):
            print(f"\n{one.name}")
            cli.main(["names", str(one)])
            cli.main(["lookup", str(one), "--check"])

    def history(self) -> None:
        print("\nIn Music or iTunes, choose File, Library, Export Library. That makes one file,")
        print("Library.xml, which qaudio reads and does not change.")
        file = None
        while file is None or not file.is_file():
            if file is not None:
                print(f"There is no file {file}.")
            file = _ask_path("Where is that file?", None)
        root = self._vault_there()
        if not Vault.exists(root):
            raise QaudioError(f"{root} has several vaults. Say which of them the music is in.")
        cli.main(["history", str(file), "--to", str(root)])


def _listen(vault: Vault) -> None:
    page = pages.page(vault.root)
    if page and _yes("Open it now?", True):
        webbrowser.open(page.as_uri())


def _about(root: Path) -> tuple[Vault, int]:
    """A vault, closed again, and how many recordings it has."""
    with Vault.open(root, read_only=True) as vault:
        [(many,)] = vault.database.execute(
            "SELECT count(*) FROM cx_recording WHERE missing_since IS NULL"
        )
    return vault, many


def _counted(audio: _Audio) -> str:
    said = f"{telling.count(audio.files)}, {_size(audio.size)}"
    if audio.failed:
        said += f"\n          {telling.count(audio.failed, ('folder', 'folders'))} in it cannot be opened, and is left out"
    return said


def _size_of(files: Sequence[Path]) -> int:
    def sizes(some: Sequence[Path]) -> int:
        size = 0
        for one in some:
            try:
                size += one.stat().st_size
            except OSError:
                pass  # (the import says so)
        return size

    with Workers(None) as workers:
        return sum(workers.in_order(sizes, reading.pieces(files, STATS)))


def _room(root: Path, audio: _Audio) -> None:
    place = root
    while not place.exists():
        place = place.parent
    free = shutil.disk_usage(place).free
    print(f"  Room:   {_size(audio.size)} needed, {_size(free)} free")
    if audio.size > free:
        print("          That may not be enough.")


def _size(size: float) -> str:
    for unit in ("bytes", "KB", "MB"):
        if size < 1000:
            return f"{size:.0f} {unit}"
        size /= 1000
    return f"{size:,.1f} GB"


def _try(root: Path, source: Path, purpose: str, move: bool) -> None:
    with cli.progress() as (tell, cancelled):
        result = importer.dry_run(
            root, source, purpose=purpose, move=move, progress=tell, cancelled=cancelled
        )
    done = result.of("transferred")
    print()
    for one in done[:20]:
        print(f"{one.source.name}  ->  {one.destination}")
    if len(done) > 20:
        print(f"and {len(done) - 20:,} more")
    print(telling.imported(result, purposes.known(purpose)))


# --- asking ---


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
    answer = input(f"\n{question}{f' [{usual}]' if usual else ''} ").strip()
    return _path(answer) if answer else usual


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
