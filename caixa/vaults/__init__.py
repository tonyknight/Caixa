"""What the box's audio and its video have in common (Istanbul/Phase1-QaudioIntegration, Istanbul/QVideo).

Each is a folder in the box with vaults in it, which are called by their folders' names and have a type each, and one page above
them. A tool of its own does the work, qaudio or qvideo, and Caixa uses only what it promises other programs: the calls of its
`commands`, and the files described in its guide. The two make the same promises but for a few, so what Caixa does with
vaults is written once: here, and in the modules beside this one. `caixa.audio` and `caixa.video` say what is different.

The facts stay in each vault's own database.
"""

from __future__ import annotations

import importlib
import shutil
import time
from contextlib import contextmanager
from pathlib import Path
from typing import (
    TYPE_CHECKING,
    Any,
    Callable,
    Iterable,
    Iterator,
    Mapping,
    Optional,
    Sequence,
    TypeVar,
)

from caixa import readme, requirements
from caixa.collectors.inputs import InputError
from caixa.vaults.names import fold, listed, plural

if TYPE_CHECKING:
    from caixa.box import Box

_T = TypeVar("_T")
#: How long a job waits for a vault that something else has (seconds).
PATIENCE = 10.0
#: The box's index, from a vault's folder.
INDEX = "../../index.html"


class Vaults:
    """The vaults of one tool in the box."""

    #: The folder in the box.
    folder: str
    #: The package that keeps the vaults. Its own folder, in each vault and beside them, is called after it.
    tool: str
    #: What the importer is called, and the box's pages, for its colour; the jobs begin with it.
    key: str
    #: What is in there, as in "look after the audio".
    things: str
    #: What one of them is called in the tool's calls: `commands.recordings(vault)`, `about.recordings`, `about.words["recording"]`.
    item: str
    #: The types that a new vault can have, in Caixa's words, as in "a vault of music". One may have a type that a person described.
    types: dict[str, str]
    #: And what is in one of these, as the tool's own description of them has it: one, and several.
    words: dict[str, dict[str, tuple[str, str]]]
    #: What a person does in one, by the tool's name for it, as in "Someone gave stars".
    did: dict[str, str]
    #: Whom the tool asks its sources about, and how a box is without their answers.
    asked_about: str
    play_on: str
    #: What the page needs of a vault's own folder, and of the one beside them; the rest is private.
    open: tuple[str, ...]
    open_above = ("page", "library.js")
    #: What a box's README says of it, and how the paragraphs begin that stand after this one.
    readme: str
    readme_before: tuple[str, ...] = ()

    @property
    def own(self) -> str:
        return f".{self.tool}"

    @property
    def commands(self) -> Any:
        """What the tool promises other programs."""
        return importlib.import_module(f"{self.tool}.commands")

    @property
    def error(self) -> type[Exception]:
        """What the tool raises when it says something that a person can put right."""
        found: type[Exception] = getattr(self.commands, f"{self.tool.capitalize()}Error")
        return found

    @contextmanager
    def errors(self) -> Iterator[None]:
        """What the tool says a person can put right, as Caixa's importers say it."""
        try:
            yield
        except self.error as error:
            first, *rest = str(error).splitlines()
            raise InputError(first, rest) from error

    @property
    def installed(self) -> bool:
        return not requirements.missing([self.tool])

    # --- the folder ---

    def root(self, box: "Box") -> Path:
        """The folder of the box's vaults, whether it is there yet or not."""
        return box.root / self.folder

    def is_vault(self, folder: Path) -> bool:
        """Whether a folder is a vault of this tool: one of this box or any other."""
        return (folder / self.own / "vault.yaml").is_file()

    def vaults(self, box: "Box") -> list[Path]:
        """The box's vaults, by name."""
        return self.within(self.root(box))

    def within(self, folder: Path) -> list[Path]:
        """The vaults directly inside a folder, by name."""
        try:
            found = [
                one
                for one in folder.iterdir()
                if not one.name.startswith(".") and self.is_vault(one)
            ]
        except OSError:
            return []
        return sorted(found, key=lambda one: (one.name.casefold(), one.name))

    def there(self, box: "Box") -> bool:
        """Whether the box has any."""
        return bool(self.vaults(box))

    def called(self, box: "Box", name: str) -> Optional[Path]:
        """The vault of the box with this name, in capitals or not."""
        return next((one for one in self.vaults(box) if fold(one.name) == fold(name)), None)

    def same(self, box: "Box", number: str) -> Optional[Path]:
        """The vault of the box that is this very one, by its lasting mark."""
        for one in self.vaults(box):
            try:
                if self.commands.about(one).id == number:
                    return one
            except (self.error, OSError):
                continue  # (its database is broken: Settings says so, and can rebuild it)
        return None

    def drop_empty(self, folder: Path) -> bool:
        """Take away a vault in which there is nothing: one that was made for files of which none came."""
        if self.count(self.commands.about(folder)):
            return False
        page = self.commands.page(folder)
        if [
            one
            for one in folder.iterdir()
            if one.name != self.own and one != page and one.name != ".DS_Store"
        ]:
            return False
        shutil.rmtree(folder)
        return True

    def settle(self, box: "Box", came: Sequence[Path] = ()) -> None:
        """The page above the vaults, which is there from the first one on, and the README's paragraph. With the last
        vault the page goes, and so does the folder when nothing else is in it. The vaults that `came` lead back to the
        box."""
        folder = self.root(box)
        if not folder.is_dir():
            return
        self.lead_back(box, came)
        self.commands.page_above(folder)
        if self.there(box):
            self.tell_readme(box)
        elif all(one.name == ".DS_Store" for one in folder.iterdir()):
            shutil.rmtree(folder)

    def lead_back(self, box: "Box", vaults: Iterable[Path]) -> None:
        """Have the page of these vaults show the box's name, and lead to its index. Part of the import that brings them,
        so that its undo does not take it for something a person did."""
        for vault in filter(self.is_vault, vaults):
            try:
                self.when_free(self.write_back, box, vault, self.commands.Back(box.name, INDEX))
            except (self.error, OSError):
                continue  # (it cannot be read: Settings says so)

    def write_back(self, box: "Box", vault: Path, back: Any) -> None:
        """Write the way back into the file that is for it."""
        raise NotImplementedError

    def artists(self, vault: Path) -> list[Any]:
        """The artists of a vault: each with a `name`, the `key` it is compared by, a `link` and the `pages` elsewhere."""
        raise NotImplementedError

    def write_links(self, box: "Box", vault: Path, links: Mapping[str, Sequence[str]]) -> None:
        """Say which pages elsewhere are about these artists."""
        raise NotImplementedError

    def is_private(self, parts: Sequence[str]) -> bool:
        """Whether a path in the box, as its parts, is the tool's own and nobody's to see: a vault's database, its
        settings and its logs."""
        said = [part.casefold() for part in parts[:4]]  # (some disks do not tell capitals apart)
        if said[:1] != [self.folder.casefold()]:
            return False
        if said[1:2] == [self.own]:
            return len(said) > 2 and said[2] not in self.open_above
        return said[2:3] == [self.own] and len(said) > 3 and said[3] not in self.open

    # --- a vault ---

    def count(self, about: Any) -> int:
        """How many songs, episodes or videos a vault has, by what `commands.about` says of it."""
        return int(getattr(about, f"{self.item}s"))

    def counted(self, about: Any, count: Optional[int] = None) -> str:
        """So many of what the vault has: "6,104 songs", "1 episode"."""
        return plural(self.count(about) if count is None else count, *about.words[self.item])

    def asks(self, about: Any) -> bool:
        """Whether there is anybody in a vault to ask about, by what `commands.about` says of it."""
        return True

    def kind(self, about: Any) -> str:
        """The type of a vault, as in "a vault of music"."""
        return self.types.get(about.purpose, about.kind)

    def holds(self, about: Any, playlists: bool = True) -> str:
        """What is in a vault: "312 artists, 540 albums, 6,104 songs and 12 playlists"."""
        parts = [*self.parts(about)]
        if about.playlists and playlists:
            parts.append(plural(about.playlists, "playlist", "playlists"))
        return listed(parts)

    def parts(self, about: Any) -> list[str]:
        """What is in it but playlists, each with how many."""
        raise NotImplementedError

    def when_free(self, work: Callable[..., _T], *of: Any, **how: Any) -> _T:
        """Do a job's work with a vault. A tool lets one at a time change it, and says so to the next: what has it is mostly
        done in a moment (a star, a song on a playlist), so a job tries again for a while."""
        until = time.monotonic() + PATIENCE
        while True:
            try:
                return work(*of, **how)
            except self.commands.Busy:
                if time.monotonic() > until:
                    raise
                time.sleep(0.1)

    # --- the README ---

    def tell_readme(self, box: "Box") -> None:
        """Add the paragraph about it to the README of a box made before there was any."""
        readme.tell(box, self.folder, self.readme, before=self.readme_before)

    def untell_readme(self, box: "Box") -> None:
        readme.untell(box, self.readme)


__all__ = ["INDEX", "PATIENCE", "Vaults"]
