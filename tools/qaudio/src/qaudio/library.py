"""A library: a folder with vaults in it (D7). It keeps no list of them: they are found. Above them stands a page
that shows all of them in one player."""

from __future__ import annotations

import shutil
from pathlib import Path

from qaudio import pages
from qaudio.errors import QaudioError
from qaudio.vault import FOLDER, Vault, kept_by, vaults_in


def vaults(root: Path | str) -> list[Path]:
    """The vaults directly inside a folder, by name."""
    root = Path(root)
    if not root.is_dir():
        raise QaudioError(f"There is no folder {root}.")
    return vaults_in(root)


def library_of(vault: Path | str) -> Path | None:
    """The library a vault is in: the folder around it, when it has the library's page or another vault. A home folder
    is none, nor is one where another program keeps its library: nothing is written there."""
    around = Path(vault).resolve().parent
    if around == Path.home().resolve():
        return None
    if has_page(around) or (len(vaults_in(around)) > 1 and not kept_by(around)):
        return around
    return None


def has_page(root: Path) -> bool:
    """Whether a folder is a library already."""
    return (root / FOLDER / "library.js").is_file()


def write_page(root: Path) -> Path | None:
    """The page above the vaults in a folder, made or brought up to date, also when there is only one; and where it is.
    Without any vault left it goes, with what it runs."""
    some = vaults(root)
    if some:
        pages.write_library(root, some)
        return pages.page(root)
    if has_page(root):
        old = pages.page(root)
        if old:
            old.unlink()
        shutil.rmtree(root / FOLDER)
    return None


def write(vault: Vault) -> int:
    """Bring the page above a vault up to date, if there is to be one; how many files were written."""
    try:
        around = library_of(vault.root)
        return pages.write_library(around, vaults_in(around)) if around else 0
    except OSError:  # the folder is not to be written in, such as one that only holds disks
        return 0
