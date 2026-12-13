"""The library's sidecar: what the workbench knows of the folders of PDFs it was pointed at.

One SQLite file, `.caixa/work/library/library.sqlite`, in a folder only the owner can open (0700) and itself
0600. It keeps names, sizes, times, the reason a file was left over, proposals and renames: never page text.

- `folders`: a folder that was scanned;
- `files`: each PDF found in it: path, name, size, modification time (ns), the SHA-256 once it was needed,
  `status` (`ready` for the organized import, or `leftover` with its `reason`);
- `proposals`: a proposed name for a leftover, with its evidence (ticket 07);
- `renames`: what was renamed in place, to undo it (ticket 08).
"""

from __future__ import annotations

import os
import sqlite3
from datetime import datetime, timezone
from typing import Any, Optional

from caixa.box import Box

SCHEMA = """
CREATE TABLE IF NOT EXISTS folders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    path TEXT NOT NULL UNIQUE,
    scanned_at TEXT
);
CREATE TABLE IF NOT EXISTS files (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    folder_id INTEGER NOT NULL REFERENCES folders (id) ON DELETE CASCADE,
    path TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    size INTEGER NOT NULL,
    mtime_ns INTEGER NOT NULL,
    sha256 TEXT,
    status TEXT NOT NULL CHECK (status IN ('ready', 'leftover')),
    reason TEXT,
    seen_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS files_by_folder ON files (folder_id, status);
CREATE TABLE IF NOT EXISTS proposals (
    file_id INTEGER PRIMARY KEY REFERENCES files (id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    parts TEXT,
    evidence TEXT,
    confidence REAL,
    state TEXT NOT NULL DEFAULT 'proposed' CHECK (state IN ('proposed', 'accepted', 'edited', 'skipped')),
    made_at TEXT NOT NULL,
    size INTEGER,
    mtime_ns INTEGER
);
CREATE INDEX IF NOT EXISTS proposals_by_state_confidence ON proposals (state, confidence DESC);
CREATE TABLE IF NOT EXISTS renames (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    file_id INTEGER REFERENCES files (id) ON DELETE SET NULL,
    old_path TEXT NOT NULL,
    new_path TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    at TEXT NOT NULL,
    undone_at TEXT
);
"""


#: The groups of proposals, as a condition on the proposal's parts: `ready` has a date and an author, `partial` has
#: one of them, `none` has neither.
_DATE = "json_extract(p.parts, '$.date') IS NOT NULL"
_AUTHOR = "json_extract(p.parts, '$.author') IS NOT NULL"
GROUPS = {
    "ready": f"({_DATE} AND {_AUTHOR})",
    "partial": f"(({_DATE}) <> ({_AUTHOR}))",
    "none": f"(NOT {_DATE} AND NOT {_AUTHOR})",
}


#: How proposals can be put in order (a name, then what the SQL sorts by); the file's path settles a tie.
SORTS = {
    "name": "f.path",
    "confidence": "p.confidence DESC, f.path",
    "confidence_asc": "p.confidence ASC, f.path",
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class Library:
    """The sidecar, open. Use `Library.open(box)` as a context manager."""

    def __init__(self, db: sqlite3.Connection) -> None:
        self.db = db

    @classmethod
    def exists(cls, box: Box) -> bool:
        """Whether the box has a sidecar yet (asking for the status of none makes none)."""
        return (box.caixa_dir / "work" / "library" / "library.sqlite").is_file()

    @classmethod
    def open(cls, box: Box, read_only: bool = False) -> "Library":
        if read_only:  # (a box open read-only is only looked at: nothing is made or changed)
            sidecar = (box.caixa_dir / "work" / "library" / "library.sqlite").resolve()
            db = sqlite3.connect(f"{sidecar.as_uri()}?mode=ro", uri=True, timeout=30)
            db.row_factory = sqlite3.Row
            return cls(db)
        folder = box.work_dir("library")
        try:
            folder.chmod(0o700)
        except OSError:  # (a file system without permissions)
            pass
        path = folder / "library.sqlite"
        handle = os.open(path, os.O_RDWR | os.O_CREAT, 0o600)  # (never created wider than its owner)
        os.close(handle)
        try:
            path.chmod(0o600)
        except OSError:
            pass
        db = sqlite3.connect(path, timeout=30)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        db.execute("PRAGMA journal_mode = WAL")
        db.executescript(SCHEMA)
        columns = {r["name"] for r in db.execute("PRAGMA table_info(proposals)")}
        for column in ("size", "mtime_ns"):  # (a sidecar made before proposals knew which file they were of)
            if column not in columns:
                db.execute(f"ALTER TABLE proposals ADD COLUMN {column} INTEGER")
        return cls(db)

    def __enter__(self) -> "Library":
        return self

    def __exit__(self, *_: Any) -> None:
        self.db.commit()
        self.db.close()

    # --- Folders ---------------------------------------------------------------------------------

    def folder(self, path: str) -> int:
        """The id of the folder with this path, made if it is new."""
        row = self.db.execute("SELECT id FROM folders WHERE path = ?", (path,)).fetchone()
        if row:
            return int(row["id"])
        return int(self.db.execute("INSERT INTO folders (path) VALUES (?)", (path,)).lastrowid or 0)

    def folders(self) -> list[dict[str, Any]]:
        return [dict(r) for r in self.db.execute("SELECT id, path, scanned_at FROM folders ORDER BY path")]

    def scanned(self, folder: int) -> None:
        self.db.execute("UPDATE folders SET scanned_at = ? WHERE id = ?", (_now(), folder))

    # --- Files -----------------------------------------------------------------------------------

    def put_file(
        self, folder: int, path: str, name: str, size: int, mtime_ns: int, status: str, reason: Optional[str]
    ) -> None:
        """Record a file as it is now (a changed file keeps its record, and loses its hash)."""
        self.db.execute(
            "INSERT INTO files (folder_id, path, name, size, mtime_ns, status, reason, seen_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT (path) DO UPDATE SET folder_id = excluded.folder_id, name = excluded.name, "
            "size = excluded.size, mtime_ns = excluded.mtime_ns, sha256 = CASE WHEN files.size = excluded.size "
            "AND files.mtime_ns = excluded.mtime_ns THEN files.sha256 ELSE NULL END, "
            "status = excluded.status, reason = excluded.reason, seen_at = excluded.seen_at",
            (folder, path, name, size, mtime_ns, status, reason, _now()),
        )

    def known(self, folder: int) -> dict[str, tuple[int, int]]:
        """Every file of the folder as last seen: path to (size, mtime_ns)."""
        return {
            str(r["path"]): (int(r["size"]), int(r["mtime_ns"]))
            for r in self.db.execute("SELECT path, size, mtime_ns FROM files WHERE folder_id = ?", (folder,))
        }

    def mark_gone(self, folder: int, keep: set[str]) -> int:
        """Forget the files of the folder that are not in `keep` (they are no longer there); how many."""
        gone = [p for p in self.known(folder) if p not in keep]
        for path in gone:
            self.db.execute("DELETE FROM files WHERE path = ?", (path,))
        return len(gone)

    def files(
        self, folder: int, status: Optional[str] = None, reason: Optional[str] = None, limit: int = 200, offset: int = 0
    ) -> list[dict[str, Any]]:
        where, args = ["folder_id = ?"], [folder]  # type: list[str], list[Any]
        if status:
            where.append("status = ?")
            args.append(status)
        if reason:
            where.append("reason = ?")
            args.append(reason)
        rows = self.db.execute(
            f"SELECT id, path, name, size, mtime_ns, sha256, status, reason FROM files WHERE {' AND '.join(where)} "
            "ORDER BY path LIMIT ? OFFSET ?",
            (*args, int(limit), int(offset)),
        )
        return [dict(r) for r in rows]

    def counts(self, folder: int) -> dict[str, Any]:
        """How many files are `ready`, how many `leftover`, and the leftovers by `reason`."""
        found = {"ready": 0, "leftover": 0, "reasons": {}}  # type: dict[str, Any]
        for row in self.db.execute(
            "SELECT status, reason, COUNT(*) AS n FROM files WHERE folder_id = ? GROUP BY status, reason", (folder,)
        ):
            found[str(row["status"])] += int(row["n"])
            if row["status"] == "leftover":
                found["reasons"][str(row["reason"])] = int(row["n"])
        return found


    # --- Proposals -------------------------------------------------------------------------------

    def set_hash(self, file_id: int, sha256: str) -> None:
        self.db.execute("UPDATE files SET sha256 = ? WHERE id = ?", (sha256, file_id))

    def to_analyze(self, folder: Optional[int] = None, redo: bool = False) -> list[dict[str, Any]]:
        """The leftovers that have no proposal yet, or one made of the file before it changed (with `redo`, those
        only proposed too: what a person accepted, edited or skipped is left), in path order."""
        where = ["f.status = 'leftover'"]
        args: list[Any] = []
        if folder is not None:
            where.append("f.folder_id = ?")
            args.append(folder)
        stale = "p.file_id IS NULL OR p.size IS NOT f.size OR p.mtime_ns IS NOT f.mtime_ns"
        # (`redo` reads again what is only proposed: what a person accepted, edited or skipped is theirs)
        where.append(f"({stale} OR p.state = 'proposed')" if redo else f"({stale})")
        rows = self.db.execute(
            "SELECT f.id, f.path, f.name, f.size, f.mtime_ns FROM files f LEFT JOIN proposals p ON p.file_id = f.id "
            f"WHERE {' AND '.join(where)} ORDER BY f.path",
            args,
        )
        return [dict(r) for r in rows]

    def put_proposal(self, file_id: int, proposal: dict[str, Any], size: int, mtime_ns: int) -> None:
        """Record a proposal for a file as it is now (an earlier one, whatever its state, is replaced)."""
        import json

        self.db.execute(
            "INSERT INTO proposals (file_id, name, parts, evidence, confidence, state, made_at, size, mtime_ns) "
            "VALUES (?, ?, ?, ?, ?, 'proposed', ?, ?, ?) ON CONFLICT (file_id) DO UPDATE SET name = excluded.name, "
            "parts = excluded.parts, evidence = excluded.evidence, confidence = excluded.confidence, "
            "state = 'proposed', made_at = excluded.made_at, size = excluded.size, mtime_ns = excluded.mtime_ns",
            (
                file_id, proposal["name"], json.dumps(proposal["parts"], ensure_ascii=False),
                json.dumps(proposal["evidence"], ensure_ascii=False), proposal["confidence"], _now(), size, mtime_ns,
            ),
        )  # fmt: skip


    def proposals(
        self, folder: int, state: Optional[str] = None, min_confidence: Optional[float] = None, limit: int = 200,
        offset: int = 0, group: Optional[str] = None, sort: str = "name",
    ) -> list[dict[str, Any]]:
        """The proposals for the folder's files (in `sort` order: `name` is the folder's own order, `confidence` the
        surest first, `confidence_asc` the least sure first; cut to a page after sorting): the file's `name` and `path`, and the `proposed` name,
        its `parts`, `evidence`, `confidence`, `missing` (what no source gave) and `state`."""
        import json

        where, args = ["f.folder_id = ?", "f.status = 'leftover'"], [folder]  # type: list[str], list[Any]
        if state:
            where.append("p.state = ?")
            args.append(state)
        if min_confidence is not None:
            where.append("p.confidence >= ?")
            args.append(float(min_confidence))
        if group:
            where.append(GROUPS[group])
        rows = self.db.execute(
            "SELECT f.id AS file_id, f.path, f.name, f.sha256, p.name AS proposed, p.parts, p.evidence, p.confidence, "
            f"p.state, p.made_at FROM proposals p JOIN files f ON f.id = p.file_id WHERE {' AND '.join(where)} "
            f"ORDER BY {SORTS[sort]} LIMIT ? OFFSET ?",
            (*args, int(limit), int(offset)),
        )
        found = []
        for row in rows:
            one = dict(row)
            one["parts"] = json.loads(one["parts"] or "{}")
            one["evidence"] = json.loads(one["evidence"] or "[]")
            one["missing"] = [part for part in ("date", "author") if not one["parts"].get(part)]
            one["group"] = "ready" if not one["missing"] else "none" if len(one["missing"]) == 2 else "partial"
            found.append(one)
        return found

    def proposal_counts(self, folder: int) -> dict[str, int]:
        """How many proposals are in each state, and how many leftovers are `waiting` for one (none, or a stale one)."""
        found = {"proposed": 0, "accepted": 0, "edited": 0, "skipped": 0, "waiting": 0}
        for row in self.db.execute(
            "SELECT p.state, COUNT(*) AS n FROM proposals p JOIN files f ON f.id = p.file_id "
            "WHERE f.folder_id = ? AND f.status = 'leftover' AND p.size IS f.size AND p.mtime_ns IS f.mtime_ns "
            "GROUP BY p.state",
            (folder,),
        ):
            found[str(row["state"])] = int(row["n"])
        found["waiting"] = len(self.to_analyze(folder))
        return found

    def forget(self, folder: int) -> int:
        """Drop every proposal (and the decision on it) for the folder's files; how many. The files, the scan and the
        renames made stay: this only lets a later look start fresh."""
        done = self.db.execute(
            "DELETE FROM proposals WHERE file_id IN (SELECT id FROM files WHERE folder_id = ?)", (int(folder),)
        )
        return int(done.rowcount or 0)

    def proposal_groups(self, folder: int) -> dict[str, int]:
        """How many of the folder's current proposals are `ready` (a date and an author), `partial` or `none`."""
        found: dict[str, int] = {}
        for name, condition in GROUPS.items():
            (found[name],) = self.db.execute(
                "SELECT COUNT(*) FROM proposals p JOIN files f ON f.id = p.file_id WHERE f.folder_id = ? AND "
                f"f.status = 'leftover' AND p.size IS f.size AND p.mtime_ns IS f.mtime_ns AND {condition}",
                (folder,),
            ).fetchone()
        return found


__all__ = ["Library"]
