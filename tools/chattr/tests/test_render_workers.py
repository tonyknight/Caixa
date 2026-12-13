"""Pages written by several worker processes are the pages one process writes, byte for byte."""

from __future__ import annotations

from pathlib import Path

import pytest

from chattr import pages
from chattr.database_manager import DatabaseManager
from chattr.render import Renderer


def _roots(archive) -> list[Path]:
    outputs = archive.root / "Output"
    return [archive.media, outputs / "Voicemail" / "Attachments",
            outputs / "GoogleVoice" / "Attachments", outputs / "Mail" / "Attachments"]  # fmt: skip


def _files(folder: Path) -> dict[str, bytes]:
    return {p.relative_to(folder).as_posix(): p.read_bytes() for p in folder.rglob("*.html")}


def test_several_workers_write_the_same_pages(full_archive, tmp_path: Path) -> None:
    one, three = tmp_path / "one", tmp_path / "three"
    seen: list[tuple[int, int]] = []
    with DatabaseManager(full_archive.database) as db:
        renderer = Renderer(db)
        assert len(renderer.pages) > 3
        pages.render_pages(renderer, one, _roots(full_archive))
        pages.render_pages(
            renderer, three, _roots(full_archive), workers=3, database=full_archive.database,
            progress=lambda done, total: seen.append((done, total)), parallel_from=0,
        )  # fmt: skip
    assert _files(one) == _files(three) and _files(one)
    total = len(renderer.pages)
    assert seen and seen[-1] == (total, total)
    assert [d for d, _ in seen] == sorted(d for d, _ in seen)


def test_a_failing_worker_leaves_the_pages_to_the_process(
    full_archive, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(*_args: object) -> object:
        raise RuntimeError("a worker fell over")

    monkeypatch.setattr(pages, "_draw_share", broken)
    with DatabaseManager(full_archive.database) as db:
        renderer = Renderer(db)
        written = pages.render_pages(
            renderer, tmp_path / "out", _roots(full_archive), workers=2,
            database=full_archive.database, parallel_from=0,
        )  # fmt: skip
    assert len(written) == len(renderer.pages) + 1 and all(p.is_file() for p in written)


def test_zero_dirty_and_below_threshold_skip_worker_pool_spawn(
    full_archive, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import concurrent.futures
    import shutil

    class _PoolSpawned(BaseException):
        pass

    db_copy = tmp_path / "archive.sqlite"
    shutil.copy2(full_archive.database, db_copy)
    out = tmp_path / "out"
    pages_list = out / "pages.json"

    with DatabaseManager(db_copy) as db:
        renderer = Renderer(db)
        pages.render_pages(
            renderer, out, _roots(full_archive), pages_list=pages_list, workers=1
        )

    def forbid_pool(*_args: object, **_kwargs: object) -> object:
        raise _PoolSpawned("ProcessPoolExecutor must not be created when dirty < parallel_from")

    with monkeypatch.context() as mp:
        mp.setattr(concurrent.futures, "ProcessPoolExecutor", forbid_pool)
        stats_zero: dict[str, object] = {}
        with DatabaseManager(db_copy) as db:
            pages.render_pages(
                Renderer(db),
                out,
                _roots(full_archive),
                pages_list=pages_list,
                workers=2,
                database=db_copy,
                parallel_from=0,
                stats=stats_zero,
            )
        assert stats_zero["workers"] == 1
        assert stats_zero["written"] == 0

    # Mutate 1 message -> only 1 dirty page, below parallel_from=3 -> still skips pool
    with DatabaseManager(db_copy) as db:
        mid = db.connection.execute(
            "SELECT m.id FROM messages m JOIN conversations c ON c.id = m.conversation_id "
            "WHERE c.type != 'group' AND c.service != 'Mail' LIMIT 1"
        ).fetchone()[0]
        db.connection.execute("UPDATE messages SET body = 'Edited once' WHERE id = ?", (mid,))
        db.commit()

    with monkeypatch.context() as mp:
        mp.setattr(concurrent.futures, "ProcessPoolExecutor", forbid_pool)
        stats_one: dict[str, object] = {}
        with DatabaseManager(db_copy) as db:
            pages.render_pages(
                Renderer(db),
                out,
                _roots(full_archive),
                pages_list=pages_list,
                workers=2,
                database=db_copy,
                parallel_from=3,
                stats=stats_one,
            )
        assert stats_one["workers"] == 1
        assert stats_one["written"] == 1


def test_workers_open_database_read_only_and_reuse_worker_renderer(
    full_archive, tmp_path: Path
) -> None:
    import os
    import shutil
    import sqlite3

    ro_dir = tmp_path / "ro"
    ro_dir.mkdir()
    ro_db = ro_dir / "chattr.sqlite"
    shutil.copy2(full_archive.database, ro_db)
    # Switch copied DB out of WAL so SQLite doesn't need -shm creation in a 0o555 folder
    with sqlite3.connect(ro_db) as conn:
        conn.execute("PRAGMA journal_mode = DELETE")
    os.chmod(ro_db, 0o444)
    os.chmod(ro_dir, 0o555)
    try:
        out_one = tmp_path / "one"
        out_two = tmp_path / "two"
        stats: dict[str, object] = {}
        with DatabaseManager(ro_db, read_only=True) as db:
            renderer = Renderer(db)
            pages.render_pages(renderer, out_one, _roots(full_archive))
            pages.render_pages(
                renderer,
                out_two,
                _roots(full_archive),
                workers=2,
                database=ro_db,
                parallel_from=0,
                stats=stats,
            )
        assert stats["workers"] == 2
        assert _files(out_one) == _files(out_two)
        assert hasattr(pages, "_init_worker")
    finally:
        os.chmod(ro_dir, 0o755)
        os.chmod(ro_db, 0o644)

    # Confirm _draw_share reuses the initialized worker without opening SQLite again
    out_direct = tmp_path / "direct"
    with DatabaseManager(full_archive.database, read_only=True) as db:
        r = Renderer(db)
        rel = pages._Relations(r)
        s = pages._Site(r, out_direct, _roots(full_archive))
        fps = [(i, spec.path, pages._page_fingerprint(s, rel, spec)) for i, spec in enumerate(r.pages)]
    pages._init_worker((
        str(full_archive.database),
        str(out_direct),
        [str(p) for p in _roots(full_archive)],
        {},
        {},
        {},
        [],
        {},
        pages.templates_fingerprint(),
    ))
    try:
        def forbid_db(*_a: object, **_k: object) -> object:
            raise AssertionError("_draw_share must not reopen SQLite")

        orig_db = pages.DatabaseManager
        pages.DatabaseManager = forbid_db  # type: ignore[misc,assignment]
        try:
            part1 = pages._draw_share(fps[:1])
            part2 = pages._draw_share(fps[1:2])
        finally:
            pages.DatabaseManager = orig_db  # type: ignore[misc]
        assert len(part1) == 1 and len(part2) == 1
    finally:
        pages._WORKER = None
