"""Making and opening a vault, whose folder it is, and the vaults of a library."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from qaudio.errors import Busy, QaudioError
from qaudio.library import vaults
from qaudio.vault import Vault, kept_by


def everything(root: Path) -> set[str]:
    return {path.relative_to(root).as_posix() for path in root.rglob("*")}


def test_a_new_vault_is_a_folder_with_its_purpose_settings_and_database(tmp_path: Path) -> None:
    with Vault.create(tmp_path / "Audio" / "Old Time Radio", "spoken") as vault:
        assert vault.name == "Old Time Radio"
        assert (vault.purpose.centre, vault.config.handling) == ("show", "copy")
        assert vault.database.execute(
            "SELECT created_by_app, purpose FROM cx_vault"
        ).fetchone() == ("qaudio", "spoken")
    assert everything(tmp_path / "Audio" / "Old Time Radio") == {
        ".qaudio", ".qaudio/data", ".qaudio/data/qaudio.db", ".qaudio/lock", ".qaudio/names.yaml", ".qaudio/purpose.yaml",
        ".qaudio/vault.yaml",
    }  # fmt: skip


def test_it_opens_again_to_work_and_to_look(tmp_path: Path) -> None:
    Vault.create(tmp_path / "Music").close()
    with (
        Vault.open(tmp_path / "Music") as vault,
        Vault.open(tmp_path / "Music", read_only=True) as seen,
    ):
        with pytest.raises(Busy):
            Vault.open(tmp_path / "Music")
        with pytest.raises(sqlite3.OperationalError):
            seen.database.execute("DELETE FROM cx_vault")
        assert vault.config.vault_id == seen.config.vault_id
    with pytest.raises(QaudioError, match="no qaudio vault"):
        Vault.open(tmp_path)
    with pytest.raises(QaudioError, match="already a qaudio vault"):
        Vault.create(tmp_path / "Music")


@pytest.mark.parametrize(
    ("sign", "program"),
    [
        ("iTunes Library.itl", "iTunes"),
        ("Music Library.musiclibrary", "Apple Music"),
        (".qfoto", "qfoto"),
    ],
)
def test_a_folder_another_program_keeps_is_left_alone(
    tmp_path: Path, sign: str, program: str
) -> None:
    (tmp_path / sign).mkdir()
    assert kept_by(tmp_path) == program
    before = everything(tmp_path)
    with pytest.raises(QaudioError, match=f"is kept by {program}"):
        Vault.create(tmp_path)
    assert everything(tmp_path) == before


def test_apple_musics_folder_can_be_used_where_it_lies(tmp_path: Path) -> None:
    (tmp_path / "Music Library.musiclibrary").mkdir()
    with Vault.create(tmp_path, in_place=True) as vault:
        assert vault.config.in_place


def test_what_someone_else_put_in_the_folder_is_not_touched(tmp_path: Path) -> None:
    (tmp_path / ".qaudio").mkdir()
    (tmp_path / ".qaudio" / "mine.txt").write_text("mine", encoding="utf-8")
    with pytest.raises(QaudioError, match="qaudio did not make it"):
        Vault.create(tmp_path)
    assert everything(tmp_path) == {".qaudio", ".qaudio/mine.txt"}


def test_a_vault_of_another_program_is_refused_before_anything_is_written(tmp_path: Path) -> None:
    Vault.create(tmp_path / "Music").close()
    database = tmp_path / "Music" / ".qaudio" / "data" / "qaudio.db"
    with sqlite3.connect(database) as other:
        other.execute("UPDATE cx_vault SET created_by_app = 'other'")
    other.close()
    (tmp_path / "Music" / ".qaudio" / "lock").unlink()
    with pytest.raises(QaudioError, match="made by other"):
        Vault.open(tmp_path / "Music")
    assert not (tmp_path / "Music" / ".qaudio" / "lock").exists()


def test_one_that_was_only_begun_can_be_made_again(tmp_path: Path) -> None:
    Vault.create(tmp_path / "Music").close()
    (tmp_path / "Music" / ".qaudio" / "vault.yaml").unlink()  # stopped before its last step
    with Vault.create(tmp_path / "Music"):
        pass


def test_without_its_settings_or_its_purpose_it_says_so(tmp_path: Path) -> None:
    with Vault.create(tmp_path / "Music") as vault:
        vault.database.execute(
            "INSERT INTO cx_recording (file_path, file_name, file_type, file_size_bytes, file_modified_at, file_sha256,"
            " sound_sha256, sound_bytes, plays_as_it_is, added_at, last_seen_at, reader_version, sound_kind, length_seconds)"
            " VALUES ('a', 'a', 'mp3', 1, 'x', ?, ?, 1, 1, 'x', 'x', 1, 'mp3', 1.0)",
            ("a" * 64, "b" * 64),
        )
        vault.database.commit()
    (tmp_path / "Music" / ".qaudio" / "purpose.yaml").unlink()
    with pytest.raises(QaudioError, match="what this vault is for"):
        Vault.open(tmp_path / "Music")
    (tmp_path / "Music" / ".qaudio" / "vault.yaml").unlink()
    with pytest.raises(QaudioError, match="settings of the vault .* are gone"):
        Vault.create(tmp_path / "Music")


def test_a_broken_database_says_how_to_make_it_again(tmp_path: Path) -> None:
    Vault.create(tmp_path / "Music").close()
    (tmp_path / "Music" / ".qaudio" / "data" / "qaudio.db").write_bytes(b"no database" * 200)
    with pytest.raises(QaudioError, match="qaudio rebuild"):
        Vault.open(tmp_path / "Music")


def test_a_new_database_takes_the_old_ones_place_only_when_it_is_complete(tmp_path: Path) -> None:
    Vault.create(tmp_path / "Music").close()
    with Vault.open(tmp_path / "Music") as vault:
        vault.database.execute("INSERT INTO cx_genre (genre, genre_key) VALUES ('Jazz', ' jazz')")
        vault.database.commit()
    with Vault.anew(tmp_path / "Music") as vault:  # stopped
        pass
    with Vault.open(tmp_path / "Music") as vault:
        assert vault.database.execute("SELECT count(*) FROM cx_genre").fetchone() == (1,)
    with Vault.anew(tmp_path / "Music") as vault:
        vault.put_in_place()
        assert vault.database.execute("SELECT count(*) FROM cx_genre").fetchone() == (0,)
    assert {path.name for path in (tmp_path / "Music" / ".qaudio" / "data").iterdir()} == {
        "qaudio.db"
    }


def test_a_library_is_the_vaults_in_a_folder(tmp_path: Path) -> None:
    Vault.create(tmp_path / "Old Time Radio", "spoken").close()
    Vault.create(tmp_path / "Music").close()
    (tmp_path / "Pictures").mkdir()
    assert [one.name for one in vaults(tmp_path)] == ["Music", "Old Time Radio"]
    with pytest.raises(QaudioError, match="A vault cannot have another in it"):
        Vault.create(tmp_path / "Music" / "Jazz")
