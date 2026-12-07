"""Taking every PDF out of the box (a maintainer's request, 2026-12-04): the files Caixa filed under
`Documents/`, the documents' pages and data pieces, and everything the master knew of them.

It removes:

- each document's file in the box, and the pages and data pieces drawn about the documents;
- the documents in the master (their pages, facts, runs, tags, sources), the names found for their
  authors, the authors, and every tag, the starter set too;
- the identities nobody ever touched that were made for those authors (no category, no names of
  their own, nothing but documents);
- the working folder of PDFs, and the undo snapshots (an undo could bring the PDFs back).

It keeps the originals that were imported (they are never in the box), the owner, the people and
the messages and mail, every identity you sorted, named or merged, and the author lessons.
Only files the master or the pages' list say Caixa wrote are deleted; others in `Documents/` stay,
and are told.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

from caixa.box import Box


def _tidy(folder: Path, stop: Path) -> None:
    for inner in sorted((p for p in folder.rglob("*") if p.is_dir()), reverse=True):
        if not any(inner.iterdir()):
            inner.rmdir()
    if folder != stop and folder.is_dir() and not any(folder.iterdir()):
        folder.rmdir()


def clear_documents(box: Box) -> dict[str, Any]:
    """Take every PDF out of the box (see the module text); returns what went."""
    from caixa import undo
    from caixa.identities.cleanup import automatic

    root = box.root.resolve()
    done: dict[str, Any] = {"documents": 0, "files": 0, "identities": 0, "tags": 0, "left": []}
    files: set[Path] = set()
    if box.master_path.exists():
        with box.master() as master:
            db = master.connection
            items = [str(r[0]) for r in db.execute("SELECT item_id FROM documents")]
            files |= {
                (root / str(r[0])).resolve()
                for r in db.execute(
                    "SELECT i.file_path FROM documents d JOIN items i ON i.id = d.item_id"
                )
                if r[0]
            }
            made_for = [i["id"] for i in automatic(master)]  # (untouched, and only for documents)
            done["tags"] = int(db.execute("SELECT COUNT(*) FROM tags").fetchone()[0])
            done["documents"] = master.delete_items(items)
            db.execute(
                "DELETE FROM found_name_items WHERE found_name_id IN "
                "(SELECT id FROM found_names WHERE source IN ('author', 'filename_tag'))"
            )
            db.execute("DELETE FROM found_names WHERE source IN ('author', 'filename_tag') "
                       "AND status IN ('pending', 'tag')")  # (a matched name stays: the identity has it)
            db.execute("DELETE FROM document_tags")
            db.execute("DELETE FROM tags")
            db.execute("DELETE FROM authors")  # (their aliases go with them)
            for person in made_for:
                master.delete_person(int(person))
            done["identities"] = len(made_for)
            master.commit()
            from caixa import owner as owner_file

            owner_file.save(box, master)
    try:
        listed = json.loads((box.caixa_dir / "documents-pages.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        listed = []
    files |= {(root / r).resolve() for r in listed if isinstance(r, str)}
    pieces = root / ".data"
    if pieces.is_dir():
        files |= {p.resolve() for p in pieces.glob("documents-*.js")}
    for file in sorted(files):
        if file.is_relative_to(root) and ".caixa" not in file.relative_to(root).parts:
            if file.is_file() or file.is_symlink():
                file.unlink()
                done["files"] += 1
    folder = root / "Documents"
    if folder.is_dir():
        done["left"] = sorted(p.relative_to(root).as_posix() for p in folder.rglob("*") if p.is_file())
        _tidy(folder, root)
        if folder.is_dir() and not any(folder.iterdir()):
            folder.rmdir()
    if pieces.is_dir() and not any(pieces.iterdir()):
        pieces.rmdir()
    (box.caixa_dir / "documents-pages.json").unlink(missing_ok=True)
    shutil.rmtree(box.caixa_dir / "work" / "documents", ignore_errors=True)
    shutil.rmtree(undo._home(box), ignore_errors=True)  # noqa: SLF001 (the snapshots go too)
    return done


__all__ = ["clear_documents"]
