"""The pictures of videos: from beside them, from inside, never of a single colour when there is another; and all of them, going on where it stopped."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest
import video_family as made
from PIL import Image
from inside_vaults import read
from video_family import Family

from qvideo import afterwards, film, importer, stills, undo
from qvideo.vault import Vault


def wanted(path: Path, *beside: Path) -> stills.Wanted:
    inside = film.look(path)
    assert inside is not None
    return stills.Wanted(1, path, "0" * 16, inside.seconds, inside.width, inside.height, beside)


def size(folder: Path, kind: str) -> tuple[int, int]:
    with Image.open(folder / f"{'0' * 16}-{kind}.jpg") as image:
        return image.size


def test_a_black_beginning_is_not_taken(tmp_path: Path, family: Family) -> None:
    [dark] = [one for one in made.MUSIC if one.dark]
    one = wanted(family.music / dark.path)
    assert stills.make(one, tmp_path) == stills.Made("video", 10)
    with Image.open(tmp_path / f"{one.mark}-s.jpg") as image:
        assert image.size == (160, 120) and not stills.is_even(image)
    with Image.open(tmp_path / f"{one.mark}-strip.jpg") as strip:
        assert strip.size == (1600, 120)
        assert stills.is_even(strip.crop((0, 0, 160, 120))) and not stills.is_even(strip.crop((1440, 0, 1600, 120)))  # fmt: skip


def test_the_picture_beside_it_comes_first(tmp_path: Path, family: Family) -> None:
    first = family.music / made.MUSIC[0].path
    made_of = stills.make(wanted(first, first.with_suffix(".jpg")), tmp_path)
    assert made_of == stills.Made(first.with_suffix(".jpg").name, 0)  # (too short for a strip)
    with Image.open(tmp_path / f"{'0' * 16}-l.jpg") as image:
        colour = image.convert("RGB").getpixel((3, 3))
        assert isinstance(colour, tuple) and abs(colour[0] - 160) < 8 and abs(colour[2] - 40) < 8
    # one that is no picture is passed by
    broken = tmp_path / "broken.jpg"
    broken.write_bytes(b"nothing")
    assert stills.make(wanted(first, broken), tmp_path).still == "video"


@pytest.mark.parametrize(
    "path", ["phone/upright.mp4", "2004/(2004-07-04) [Rui Prado] [Lake House] The boat.avi"]
)
def test_as_it_is_shown(tmp_path: Path, family: Family, path: str) -> None:
    """Upright, though it is kept lying; and with the width of its pixels."""
    one = wanted(family.home / path)
    assert stills.make(one, tmp_path).still == "video"
    width, height = size(tmp_path, "s")
    assert abs(width / height - one.width / one.height) < 0.02 and max(width, height) <= 480
    assert (width < height) == path.startswith("phone")


def test_large_ones_are_made_smaller_and_a_strip_moves(tmp_path: Path) -> None:
    path = tmp_path / "large.mp4"
    made.film(path, "avc", 5, 4.0)
    large = tmp_path / "larger.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-vf", "scale=1920:1080,setsar=1", "-c:v", "libx264", "-preset", "ultrafast", "-g", "999", str(large)], check=True)  # fmt: skip
    assert stills.make(wanted(large), tmp_path) == stills.Made("video", 10)
    assert size(tmp_path, "l") == (1280, 720) and size(tmp_path, "s") == (480, 270)
    with Image.open(tmp_path / f"{'0' * 16}-strip.jpg") as strip:
        assert strip.size == (1600, 90)
        # one picture of it stands by itself, and yet the ten are not the same
        tiles = [strip.crop((k * 160, 0, k * 160 + 160, 90)).tobytes() for k in range(10)]
        assert len(set(tiles)) == 10


def test_all_of_them_and_onto_the_page(tmp_path: Path, own_family: Family) -> None:
    with Vault.create(tmp_path / "v", "entertainment") as vault:
        importer.take_in(vault, own_family.music)
        many = len(stills.waiting(vault))
        assert many == 14 and not list(vault.stills.glob("*"))
        done = 0

        def tell(what: str, total: int, now: int, name: str) -> None:
            nonlocal done
            done = now

        first = stills.keep(vault, workers=1, progress=tell, cancelled=lambda: done >= 1)
        assert first.stopped and 0 < first.done < many
        assert len(stills.waiting(vault)) == many - first.done
        report = stills.keep(vault, workers=3)
        assert (report.done, report.failed, report.stopped) == (many - first.done, 0, False)
        assert not stills.waiting(vault) and not stills.keep(vault).done
        videos = read(vault, "videos/0")
        assert min(videos["pictures"]) >= 1
        beside = vault.database.execute("SELECT still FROM cx_video WHERE still <> 'video'").fetchall()  # fmt: skip
        assert beside == [("[The Paper Lanterns] [Night Ferry] [1981].jpg",)]
        # pictures of what is not there any more go
        vault.database.execute("INSERT INTO cx_portrait VALUES ('a.jpg', 1, 1, 'x', 'aaaa')")
        vault.database.commit()
        (vault.stills / "aaaa-s.jpg").write_bytes(b"")
        [one] = undo.imports(vault)
        held = len(list(vault.stills.glob("*")))
        undo.take_back(vault, one.number, tmp_path / "out")
        assert held > many and [path.name for path in vault.stills.glob("*")] == []


def test_what_cannot_be_decoded_is_noted(tmp_path: Path, own_family: Family) -> None:
    with Vault.create(tmp_path / "v") as vault:
        shutil.copy2(own_family.home / "clip.mp4", tmp_path / "a.mp4")
        importer.take_in(vault, tmp_path / "a.mp4")
        file = vault.root / "Undated/a.mp4"
        data = file.read_bytes()
        at = data.index(b"mdat") + 4
        end = data.find(b"moov", at)
        file.write_bytes(data[:at] + bytes((end if end > 0 else len(data)) - at) + (data[end:] if end > 0 else b""))  # fmt: skip
        report = stills.keep(vault)
        assert (report.done, report.failed) == (1, 1) and not stills.waiting(vault)
        assert read(vault, "videos/0")["pictures"] == [0]


def test_the_page_has_them_bit_by_bit(
    tmp_path: Path, family: Family, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(afterwards, "OFTEN", 0.0)
    with Vault.create(tmp_path / "v", "entertainment") as vault:
        importer.take_in(vault, family.music)
        page = vault.page / "data" / "videos" / "0.js"
        seen = set()
        stills.keep(vault, workers=2, progress=lambda *far: seen.add(page.read_text("utf-8")))
        assert len(seen) > 3


def test_a_vault_that_was_moved(tmp_path: Path, family: Family) -> None:
    """Nothing in what is kept says where the vault lies."""
    with Vault.create(tmp_path / "v", "entertainment") as vault:
        importer.take_in(vault, family.music)
        stills.keep(vault)
        for beside, still in vault.database.execute("SELECT beside, still FROM cx_video"):
            assert str(tmp_path) not in beside + still and isinstance(json.loads(beside), list)
