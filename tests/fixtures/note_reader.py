"""The reader of a made-up vault, without a box, for the tests in a browser: `python note_reader.py <where> small|hostile|nested|large …`.

`small` is there twice, as two vaults, when it is asked for twice."""

from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

from note_vaults import NESTED, folder, hostile, large, write

from caixa.obsidian.dates import When
from caixa.obsidian.reader import Shown, Vault, write_page, write_vault
from caixa.obsidian.taking import take_all
from caixa.obsidian.vault import scan


def build(at: Path, kinds: list[str]) -> Path:
    made, root = [], at / "Obsidian"
    for number, kind in enumerate(kinds, 1):
        name = {"small": "My Vault", "hostile": "Hostile", "large": "Large", "nested": "Nested"}[kind] + (
            f" {number}" if kinds.count(kind) > 1 else ""
        )
        vault = root / name
        {"small": folder, "hostile": lambda to: hostile(to)[0], "large": large, "nested": lambda to: write(to, NESTED)}[kind](
            vault
        )
        took = take_all(vault, scan(vault).notes)
        shown = []
        for one in took.notes:
            changed = datetime.fromtimestamp(one.modified, timezone.utc)
            shown.append(Shown(one.note, one.html, one.note.created or When(changed, "day"), one.note.created is None, changed))
        made.append(Vault(f"v{number}", name, {"notes": len(shown), "kind": "folder"}))
        write_vault(root, made[-1], shown)
    write_page(root, made, "Maria's box")
    (at / "index.html").write_text("<!DOCTYPE html><title>The box</title><h1>The box</h1>")
    return root


if __name__ == "__main__":
    build(Path(sys.argv[1]), sys.argv[2:])
