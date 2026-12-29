"""What is in a vault, for the tests that compare it: its files, its database, and what the page is given."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from qvideo.vault import Vault


def contents(folder: Path) -> dict[str, str]:
    """Every file below a folder with its fingerprint and its date, but qvideo's own."""
    return {
        path.relative_to(
            folder
        ).as_posix(): f"{hashlib.sha256(path.read_bytes()).hexdigest()} {path.stat().st_mtime_ns}"
        for path in sorted(folder.rglob("*"))
        if path.is_file() and path.relative_to(folder).parts[0] not in (".qvideo", "index.html")
    }


def rows(vault: Vault) -> list[Any]:
    """Everything the database says that does not depend on when it was written."""
    ask = vault.database.execute
    columns = [name for (name,) in ask("SELECT name FROM pragma_table_info('cx_video')")
               if name not in ("video_id", "import_id", "added_at", "last_seen_at")]  # fmt: skip
    return [
        ask(f"SELECT {', '.join(columns)} FROM cx_video ORDER BY file_path").fetchall(),
        ask("SELECT file_path, role, position, spelling, name FROM cx_credit JOIN cx_name USING (name_id) JOIN cx_video USING (video_id) ORDER BY 1, 2, 3").fetchall(),
        ask("SELECT name, sort_name FROM cx_name ORDER BY name_key").fetchall(),
        ask("SELECT spelling, uses FROM cx_spelling ORDER BY 1").fetchall(),
        ask("SELECT tag, kind, said_by FROM cx_tag ORDER BY tag_key").fetchall(),
        ask("SELECT file_path, position, tag, spelling, said_as, category FROM cx_video_tag JOIN cx_tag USING (tag_id) JOIN cx_video USING (video_id) ORDER BY 1, 2").fetchall(),
        ask("SELECT file_path, field, source_tag FROM cx_value_source JOIN cx_video USING (video_id) ORDER BY 1, 2").fetchall(),
        ask("SELECT genre FROM cx_genre ORDER BY 1").fetchall(),
    ]  # fmt: skip


def read(vault: Vault, name: str) -> Any:
    text = (vault.page / "data" / f"{name}.js").read_text("utf-8")
    assert text.startswith("qvideo.take(") and text.endswith(");\n")
    return json.loads(text[len("qvideo.take(") : -3])
