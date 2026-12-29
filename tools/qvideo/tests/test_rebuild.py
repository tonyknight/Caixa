"""A database that is lost is made again from the files, and is the same."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from inside_vaults import contents, rows
from video_family import Family

from qvideo import answers, cli, importer, listening, loudness, scan, stills
from qvideo.answers import Answers
from qvideo.rebuild import rebuild
from qvideo.vault import Vault

LINKED = [
    "SELECT file_path, import_uuid, added_at, how, source, still FROM cx_video LEFT JOIN cx_import USING (import_id) ORDER BY 1",
    "SELECT import_uuid, started_at, finished_at, how, source, videos_added FROM cx_import ORDER BY 1",
    "SELECT file_path, field, source_tag, losing_value FROM cx_video JOIN cx_value_conflict USING (video_id) ORDER BY 1, 2, 3",
    "SELECT * FROM cx_listening ORDER BY 1",
    "SELECT * FROM cx_play ORDER BY 1",
]  # fmt: skip


def everything(root: Path) -> list[Any]:
    with Vault.open(root, read_only=True) as vault:
        columns = [name for (name,) in vault.database.execute("SELECT name FROM pragma_table_info('cx_video')")]  # fmt: skip
        when = [columns.index(one) for one in ("still_made_at", "loudness_measured_at")]
        known = rows(vault)
        skipped = [one for one in columns if one not in ("video_id", "import_id", "added_at", "last_seen_at")]  # fmt: skip
        places = [skipped.index(columns[one]) for one in when]
        known[0] = [tuple(bool(value) if k in places else value for k, value in enumerate(row)) for row in known[0]]  # fmt: skip
        return known + [vault.database.execute(one).fetchall() for one in LINKED]


@pytest.mark.parametrize("which", ["music", "home"])
def test_after_losing_the_database_everything_is_as_before(
    tmp_path: Path, family: Family, which: str
) -> None:
    root, source = tmp_path / "v", getattr(family, which)
    with Vault.create(root, {"music": "entertainment"}.get(which, "home")) as vault:
        importer.take_in(vault, source / {"music": "1980s"}.get(which, "2004"))
        importer.take_in(vault, source)
        if which == "music":
            answers.write(vault.folder / answers.FILE, Answers(same={"Marta Q.": ["Marta Quill"]}))
            (vault.root / "Unsorted/loose.avi").rename(vault.root / "Rui Prado/loose.avi")
        scan.scan(vault)
        stills.keep(vault)
        loudness.keep(vault)
        [first, second] = [film for (film,) in vault.database.execute("SELECT film_sha256 FROM cx_video ORDER BY 1 LIMIT 2")]  # fmt: skip
        listening.played(vault, [(first[:16], "2026-01-02T20:00:00Z")])
        listening.give(vault, {second[:16]: ("2026-01-02T20:00:00Z", 4.5)})
        listening.left(vault, {second[:16]: ("2026-01-02T20:00:00Z", 61.5)})
    before, files = everything(root), contents(root)
    report = rebuild(root, workers=2)  # it is still there: also how loud everything is
    assert not report.failed and everything(root) == before and contents(root) == files
    for path in (root / ".qvideo" / "data").iterdir():
        path.unlink()
    assert cli.main(["rebuild", str(root), "--workers", "2"]) == 0
    assert everything(root) == before and contents(root) == files
    with Vault.open(root) as vault:
        assert not scan.scan(vault)
        assert not list(vault.folder.glob("data/*.new.db*"))
        assert not list(vault.folder.glob("data/*.old.db*"))


def test_stopped_the_database_there_was_stays(tmp_path: Path, family: Family) -> None:
    with Vault.create(tmp_path / "v") as vault:
        importer.take_in(vault, family.home / "2004")
    before = everything(tmp_path / "v")
    assert rebuild(tmp_path / "v", cancelled=lambda: True).stopped
    assert everything(tmp_path / "v") == before
