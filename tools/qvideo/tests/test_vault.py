"""Making and opening a vault, whose folder it is, and the vaults of a library."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from qvideo.errors import Busy, QvideoError
from qvideo.vault import Vault, kept_by, vaults_in


def everything(root: Path) -> set[str]:
    return {path.relative_to(root).as_posix() for path in root.rglob("*")}


def test_a_new_vault_is_a_folder_with_its_purpose_settings_and_database(tmp_path: Path) -> None:
    with Vault.create(tmp_path / "Video" / "Music Videos", "entertainment") as vault:
        assert vault.name == "Music Videos"
        assert (vault.purpose.centre, vault.config.handling) == ("artist", "copy")
        assert vault.database.execute(
            "SELECT created_by_app, purpose FROM cx_vault"
        ).fetchone() == ("qvideo", "entertainment")
    assert everything(tmp_path / "Video" / "Music Videos") == {
        ".qvideo", ".qvideo/data", ".qvideo/data/qvideo.db", ".qvideo/lock", ".qvideo/purpose.yaml",
        ".qvideo/vault.yaml",
    }  # fmt: skip


def test_it_opens_again_to_work_and_to_look(tmp_path: Path) -> None:
    Vault.create(tmp_path / "Home").close()
    with (
        Vault.open(tmp_path / "Home") as vault,
        Vault.open(tmp_path / "Home", read_only=True) as seen,
    ):
        with pytest.raises(Busy):
            Vault.open(tmp_path / "Home")
        with pytest.raises(sqlite3.OperationalError):
            seen.database.execute("DELETE FROM cx_vault")
        assert vault.config.vault_id == seen.config.vault_id
    with pytest.raises(QvideoError, match="no qvideo vault"):
        Vault.open(tmp_path)
    with pytest.raises(QvideoError, match="already a qvideo vault"):
        Vault.create(tmp_path / "Home")


@pytest.mark.parametrize(
    ("sign", "program"),
    [
        ("iTunes Library.itl", "iTunes"),
        ("Family.imovielibrary", "iMovie"),
        (".qaudio", "qaudio"),
        (".qfoto", "qfoto"),
    ],
)
def test_a_folder_another_program_keeps_is_left_alone(
    tmp_path: Path, sign: str, program: str
) -> None:
    (tmp_path / sign).mkdir()
    assert kept_by(tmp_path) == program
    before = everything(tmp_path)
    with pytest.raises(QvideoError, match=f"is kept by {program}"):
        Vault.create(tmp_path)
    assert everything(tmp_path) == before


def test_a_folder_of_apples_tv_can_be_used_where_it_lies(tmp_path: Path) -> None:
    (tmp_path / "TV Library.tvlibrary").mkdir()
    with Vault.create(tmp_path, in_place=True) as vault:
        assert vault.config.in_place


def test_what_someone_else_put_in_the_folder_is_not_touched(tmp_path: Path) -> None:
    (tmp_path / ".qvideo").mkdir()
    (tmp_path / ".qvideo" / "mine.txt").write_text("mine", encoding="utf-8")
    with pytest.raises(QvideoError, match="qvideo did not make it"):
        Vault.create(tmp_path)
    assert everything(tmp_path) == {".qvideo", ".qvideo/mine.txt"}


def test_a_vault_of_another_program_is_refused_before_anything_is_written(tmp_path: Path) -> None:
    Vault.create(tmp_path / "Home").close()
    database = tmp_path / "Home" / ".qvideo" / "data" / "qvideo.db"
    with sqlite3.connect(database) as other:
        other.execute("UPDATE cx_vault SET created_by_app = 'other'")
    other.close()
    (tmp_path / "Home" / ".qvideo" / "lock").unlink()
    with pytest.raises(QvideoError, match="made by other"):
        Vault.open(tmp_path / "Home")
    assert not (tmp_path / "Home" / ".qvideo" / "lock").exists()


def test_one_that_was_only_begun_can_be_made_again(tmp_path: Path) -> None:
    Vault.create(tmp_path / "Home").close()
    (tmp_path / "Home" / ".qvideo" / "vault.yaml").unlink()  # stopped before its last step
    with Vault.create(tmp_path / "Home"):
        pass


def test_without_its_settings_or_its_purpose_it_says_so(tmp_path: Path) -> None:
    with Vault.create(tmp_path / "Home") as vault:
        vault.database.execute(
            "INSERT INTO cx_video (file_path, file_name, file_type, file_size_bytes, file_modified_at, file_sha256, film_sha256, film_bytes,"
            " came_as, added_at, last_seen_at, reader_version, container, picture_kind, plays, length_seconds, width, height)"
            " VALUES ('a', 'a', 'mp4', 1, 'x', ?, ?, 1, 'a', 'x', 'x', 1, 'mp4', 'h264', 'yes', 1.0, 160, 120)",
            ("a" * 64, "b" * 64),
        )
        vault.database.commit()
    (tmp_path / "Home" / ".qvideo" / "purpose.yaml").unlink()
    with pytest.raises(QvideoError, match="what this vault is for"):
        Vault.open(tmp_path / "Home")
    (tmp_path / "Home" / ".qvideo" / "vault.yaml").unlink()
    with pytest.raises(QvideoError, match="settings of the vault .* are gone"):
        Vault.create(tmp_path / "Home")


def test_a_broken_database_says_how_to_make_it_again(tmp_path: Path) -> None:
    Vault.create(tmp_path / "Home").close()
    (tmp_path / "Home" / ".qvideo" / "data" / "qvideo.db").write_bytes(b"no database" * 200)
    with pytest.raises(QvideoError, match="qvideo rebuild"):
        Vault.open(tmp_path / "Home")


def test_a_new_database_takes_the_old_ones_place_only_when_it_is_complete(tmp_path: Path) -> None:
    Vault.create(tmp_path / "Home").close()
    with Vault.open(tmp_path / "Home") as vault:
        vault.database.execute("INSERT INTO cx_genre (genre, genre_key) VALUES ('Jazz', ' jazz')")
        vault.database.commit()
    with Vault.anew(tmp_path / "Home") as vault:  # stopped
        pass
    with Vault.open(tmp_path / "Home") as vault:
        assert vault.database.execute("SELECT count(*) FROM cx_genre").fetchone() == (1,)
    with Vault.anew(tmp_path / "Home") as vault:
        vault.put_in_place()
        assert vault.database.execute("SELECT count(*) FROM cx_genre").fetchone() == (0,)
    assert {path.name for path in (tmp_path / "Home" / ".qvideo" / "data").iterdir()} == {
        "qvideo.db"
    }


def test_a_library_is_the_vaults_in_a_folder(tmp_path: Path) -> None:
    Vault.create(tmp_path / "Music Videos", "entertainment").close()
    Vault.create(tmp_path / "Home").close()
    (tmp_path / "Pictures").mkdir()
    assert [one.name for one in vaults_in(tmp_path)] == ["Home", "Music Videos"]
    with pytest.raises(QvideoError, match="A vault cannot have another in it"):
        Vault.create(tmp_path / "Home" / "2004")
