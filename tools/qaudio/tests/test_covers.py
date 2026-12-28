"""Every recording and every album has its cover, and each picture is kept once."""

from __future__ import annotations

import io
import json
import os
from pathlib import Path

import pytest
from PIL import Image

from audio_family import BLUE, Family, F, MOSS, SAND, by_id3, cover, picture
from qaudio import commands, covers, importer, scan
from qaudio.vault import Vault

RED, GREEN = picture((160, 40, 40), 1400), picture((40, 160, 60), 500, "PNG")


def given(vault: Vault) -> dict[str, str | None]:
    return dict(
        vault.database.execute(
            "SELECT cx_title, cover FROM cx_recording WHERE missing_since IS NULL"
        )
    )


def albums(vault: Vault) -> dict[str, str | None]:
    return dict(vault.database.execute("SELECT cx_album, cover FROM cx_release"))


@pytest.fixture
def song(tmp_path: Path, family: Family):  # type: ignore[no-untyped-def]
    base = (family.music / "Loose" / "recording 14.mp3").read_bytes()

    def make(
        place: str, album: str = "", own: bytes | None = None, artist: str = "Ana Reis"
    ) -> Path:
        path = tmp_path / place
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(base[:-40] + path.stem.encode().ljust(40, b"."))
        frames = [
            F("TIT2", path.stem),
            F("TPE1", artist),
            *([F("TALB", album)] if album else []),
            *([cover(own)] if own else []),
        ]
        by_id3(*frames)(path)
        return path

    return make


def test_the_familys_covers(tmp_path: Path, family: Family) -> None:
    with Vault.create(tmp_path / "v") as vault:
        importer.take_in(vault, family.music)
        used = {
            mark
            for (mark,) in vault.database.execute(
                "SELECT cover FROM cx_recording WHERE cover IS NOT NULL"
            )
        }
        assert covers.mark(BLUE) in used and covers.mark(SAND) in used and MOSS
        there = {path.name for path in vault.covers.iterdir()}
        assert there == {f"{mark}-{size}.jpg" for mark in used for size in "sl"}
        said = (vault.page / "data" / "albums.js").read_text("utf-8")
        assert all(
            mark in said
            for (mark,) in vault.database.execute(
                "SELECT cover FROM cx_release WHERE cover IS NOT NULL"
            )
        )
        # Night Ferry says it in some songs only; the others have the picture that lay beside them.
        before = {
            path: path.stat().st_mtime_ns for path in vault.folder.rglob("*") if path.is_file()
        }
        assert not scan.scan(vault)
        after = {
            path: path.stat().st_mtime_ns for path in vault.folder.rglob("*") if path.is_file()
        }
        changed = {path.name for path in after if after[path] != before.get(path)}
        assert changed <= {"qaudio.db", "qaudio.db-wal", "qaudio.db-shm", "lock"}


def test_in_the_file_else_beside_it(tmp_path: Path, song) -> None:  # type: ignore[no-untyped-def]
    for place, album, own in (("Rain/a.mp3", "Rain", BLUE), ("Rain/b.mp3", "Rain", None), ("Rain/c.mp3", "Rain", None), ("Fog/CD 1/d.mp3", "Fog", None),
                              ("Fog/CD 2/e.mp3", "Fog", None), ("Mixed/f.mp3", "Salt", None), ("Mixed/g.mp3", "Tide", None), ("Odd/h.mp3", "Odd", b"no picture")):  # fmt: skip
        song(f"from/{place}", album, own)
    source = tmp_path / "from"
    (source / "Rain" / "Cover.JPG").write_bytes(SAND)
    (source / "Rain" / "AlbumArtSmall.jpg").write_bytes(picture((1, 2, 3), 8))
    (source / "Fog" / "folder.png").write_bytes(GREEN)
    (source / "Mixed" / "folder.jpg").write_bytes(MOSS)
    (source / "Odd" / "front.jpg").write_bytes(MOSS)
    blue, sand, green, moss = (covers.mark(one) for one in (BLUE, SAND, GREEN, MOSS))
    with Vault.create(tmp_path / "v") as vault:
        importer.take_in(vault, source)
        wanted = {
            "a": blue,
            "b": sand,
            "c": sand,
            "d": green,
            "e": green,
            "f": None,
            "g": None,
            "h": None,
        }
        assert (vault.root / "Ana Reis" / "Rain" / "cover.jpg").read_bytes() == SAND
        assert (vault.root / "Ana Reis" / "Fog" / "cover.png").read_bytes() == GREEN
        assert given(vault) == wanted
        assert albums(vault) == {
            "Rain": sand,
            "Fog": green,
            "Salt": None,
            "Tide": None,
            "Odd": None,
        }
        # One put there by hand is found, and one that is gone is forgotten.
        (vault.root / "Ana Reis" / "Odd" / "front.jpg").write_bytes(MOSS)
        (vault.root / "Ana Reis" / "Rain" / "cover.jpg").write_bytes(b"no picture any more")
        (vault.root / "Ana Reis" / "Fog" / "cover.png").unlink()
        scan.scan(vault)
        assert given(vault) == wanted | {"b": None, "c": None, "d": None, "e": None, "h": moss}
        assert albums(vault) == {"Rain": blue, "Fog": None, "Salt": None, "Tide": None, "Odd": moss}
        assert {path.name[:16] for path in vault.covers.iterdir()} == {blue, moss}
        # What is lost in `.qaudio/covers` is made again.
        for path in vault.covers.iterdir():
            path.unlink()
        scan.scan(vault)
        assert len(list(vault.covers.iterdir())) == 4 and given(vault)["a"] == blue


def test_a_corrected_cover_is_taken(tmp_path: Path, song) -> None:  # type: ignore[no-untyped-def]
    song("from/a.mp3", "Rain", BLUE)
    with Vault.create(tmp_path / "v") as vault:
        importer.take_in(vault, tmp_path / "from")
        [path] = vault.root.glob("Ana Reis/Rain/*.mp3")
        os.replace(song("new/a.mp3", "Rain", RED), path)
        assert len(scan.scan(vault).changed) == 1
        assert given(vault) == {"a": covers.mark(RED)}
        assert {one.name[:16] for one in vault.covers.iterdir()} == {covers.mark(RED)}


def test_two_sizes(tmp_path: Path) -> None:
    def sizes(name: str | None) -> list[tuple[int, int]]:
        return [Image.open(tmp_path / f"{name}-{one}.jpg").size for one in "sl"]

    assert sizes(covers.put(RED, tmp_path)) == [(320, 320), (1000, 1000)]
    assert sizes(covers.put(GREEN, tmp_path)) == [(320, 320), (500, 500)]  # none is made larger
    assert sizes(covers.put(BLUE, tmp_path)) == [(40, 40), (40, 40)]
    out = io.BytesIO()
    Image.new("RGBA", (20, 10), (0, 0, 0, 0)).save(out, "PNG")
    clear = Image.open(tmp_path / f"{covers.put(out.getvalue(), tmp_path)}-s.jpg")
    assert clear.mode == "RGB" and clear.getpixel((5, 5)) == (255, 255, 255)
    for mode in ("CMYK", "L", "P", "I;16"):
        out = io.BytesIO()
        Image.new(mode, (20, 10)).save(out, "TIFF" if mode in ("CMYK", "I;16") else "PNG")
        assert covers.put(out.getvalue(), tmp_path)
    turned = Image.new("RGB", (30, 10))
    exif = turned.getexif()
    exif[0x0112] = 6
    out = io.BytesIO()
    turned.save(out, "JPEG", exif=exif)
    assert sizes(covers.put(out.getvalue(), tmp_path))[0] == (10, 30)
    assert covers.put(b"", tmp_path) is None and covers.put(RED[:900], tmp_path) is None


# --- Shows ---


def icons(vault: Vault) -> dict[str, str | None]:
    """The picture that stands for each show."""
    return dict(
        vault.database.execute(
            "SELECT name, cover FROM cx_name WHERE name_id IN (SELECT show_id FROM cx_recording)"
        )
    )


@pytest.fixture
def episodes(tmp_path: Path, song):  # type: ignore[no-untyped-def]
    """Five of a show, whose files have three pictures, and one of a show without any."""
    for place, own in (("a", BLUE), ("b", MOSS), ("c", None), ("d", SAND), ("e", MOSS)):
        song(f"from/Harbour Watch/{place}.mp3", "Mystery Hour", own, "Harbour Watch")
    song("from/A Kitchen/bread.mp3", artist="A Kitchen")
    return tmp_path / "from"


def test_a_show_has_the_picture_that_most_of_its_files_have(tmp_path: Path, episodes: Path) -> None:
    with Vault.create(tmp_path / "v", "spoken") as vault:
        importer.take_in(vault, episodes)
        assert icons(vault) == {"Harbour Watch": covers.mark(MOSS), "A Kitchen": None}
        for size in covers.SIZES:
            assert (vault.covers / f"{covers.mark(MOSS)}-{size}.jpg").is_file()
        for (
            name
        ) in "be":  # two that had it are gone: of those that are left, the first by date and title
            next(vault.root.rglob(f"{name}.mp3")).unlink()
        scan.scan(vault)
        assert icons(vault)["Harbour Watch"] == covers.mark(BLUE)


def test_the_picture_of_a_show_is_on_the_page(tmp_path: Path, episodes: Path) -> None:
    root = tmp_path / "v"
    commands.take_in(root, episodes, purpose="spoken")
    with Vault.open(root) as vault:
        [(show,)] = vault.database.execute("SELECT name_id FROM cx_name WHERE name = 'Harbour Watch'")  # fmt: skip
    data = root / ".qaudio/page/data"
    assert f'"stands":{{"{show}":"{covers.mark(MOSS)}"}}' in (data / "names.js").read_text("utf-8")
    # The one without a picture has its show's, whatever the album has that it came in.
    said = json.loads((data / "songs/0.js").read_text("utf-8").partition("(")[2].rpartition(")")[0])
    row = said["title"].split("\n").index("c")
    assert said["coverOf"][said["coverOf"].index(row) + 1] == ""
