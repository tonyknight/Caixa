"""What the tests of vaults in a box ask of it (Istanbul/Obsidian)."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from note_vaults import Repository, large, repository

from caixa.box import Box
from caixa.collectors.obsidian import Obsidian
from caixa.obsidian import git

GIT = ".git/"


def bring(box: Box, vault: Path, **options: Any) -> Any:
    return Obsidian().run(box, vault, {"workers": 2, **options}, lambda _step: None)


def files(at: Path) -> dict[str, bytes]:
    return {p.relative_to(at).as_posix(): p.read_bytes() for p in at.rglob("*") if p.is_file() and not p.is_symlink()}


def with_dates(at: Path) -> dict[str, tuple[bytes, float]]:
    return {path: (data, (at / path).stat().st_mtime) for path, data in files(at).items()}


def its_notes(box: Box, name: str = "My Vault") -> dict[str, bytes]:
    """The files of a vault in the box, without its repository."""
    return {path: data for path, data in files(box.root / "Obsidian" / name).items() if not path.startswith(GIT)}


def in_box(box: Box, name: str = "My Vault") -> Repository:
    return Repository(box.root / "Obsidian" / name)


def rows(box: Box, sql: str) -> list[tuple[Any, ...]]:
    with box.master(read_only=True) as master:
        return [tuple(row) for row in master.connection.execute(sql)]


def notes(box: Box) -> dict[str, dict[str, Any]]:
    said = "SELECT n.path, i.id, i.timestamp_utc, i.time_precision, n.written_by, n.changed_at, n.gone_at, n.versions FROM notes n JOIN items i ON i.id = n.item_id"
    return {
        row[0]: dict(zip(("id", "when", "precision", "by", "changed", "gone", "versions"), row[1:])) for row in rows(box, said)
    }


def commits(made: Repository) -> list[str]:
    """Every commit that touched a note: who, when, and its message."""
    form = "%an|%ae|%ad|%cn|%cd|%s"
    said = made.git(
        "log", "--full-history", "--simplify-merges", "--topo-order", f"--format={form}", "--date=raw", "--", *git._NOTES
    )
    return said.splitlines()


def tree(made: Repository, commit: str = "HEAD") -> dict[str, str]:
    return git.Repository(made.at).notes(commit)[0]


def _whole(where: Path, *known: str) -> None:
    """A box with two vaults and a chat, and all its pages. `known`: identities that it has besides."""
    sys.path.insert(0, "tools/chattr/tests")
    from fixtures import build_all, family

    from caixa.service import Service

    service = Service(roots=[where])
    service.box_create(str(where / "box"), name="Maria's box", owner=family.OWNER.name)
    with service._require_box().master() as master:
        for name in known:
            master.add_person(name)
        master.commit()
    chat = build_all(where / "from" / "family").paths["whatsapp"] / "WhatsApp Chat - Ana Costa" / "_chat.txt"
    vaults = [repository(where / "from" / "My Vault").at, large(where / "from" / "Large", 400)]
    for collector, source in [("whatsapp", chat), *(("obsidian", vault) for vault in vaults)]:
        done = service.wait(service.import_start(collector, str(source), {})["id"], 120)
        assert done["status"] == "done", done["error"]
    service.close()


# For the tests in a browser. `python note_box.py <where>`: a box with a vault that is a repository; `… whole` and names: see `_whole`.
if __name__ == "__main__":
    where = Path(sys.argv[1])
    if sys.argv[2:3] == ["whole"]:
        _whole(where, *sys.argv[3:])
    else:
        bring(Box.create(where / "box", "Maria's box"), repository(where / "from" / "My Vault").at)
