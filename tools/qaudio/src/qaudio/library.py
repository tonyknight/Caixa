"""A library: a folder with vaults in it (D7). It keeps no list of them: they are found."""

from __future__ import annotations

from pathlib import Path

from qaudio.errors import QaudioError
from qaudio.vault import Vault


def vaults(root: Path | str) -> list[Path]:
    """The vaults directly inside a folder, by name."""
    root = Path(root)
    if not root.is_dir():
        raise QaudioError(f"There is no folder {root}.")
    found = [one for one in root.iterdir() if not one.name.startswith(".") and Vault.exists(one)]
    return sorted(found, key=lambda one: (one.name.casefold(), one.name))


def library_of(vault: Path | str) -> Path | None:
    """The library a vault is in: the folder around it, when it has the library's page or another vault."""
    around = Path(vault).resolve().parent
    if (around / ".qaudio" / "library.js").is_file() or len(vaults(around)) > 1:
        return around
    return None
