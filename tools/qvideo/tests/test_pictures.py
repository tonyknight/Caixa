"""A picture that somebody gives an artist in the served page: where one put there by hand would be, and there for good."""

from __future__ import annotations

import base64
import io
import json
from pathlib import Path
from typing import Any

import pytest
from made_up_video_client import serving
from made_up_video_sources import MadeUp
from PIL import Image
from looked_up import LANTERN, known, mark, root, source  # noqa: F401  (fixtures)
from looked_up import made, run  # noqa: F401  (a fixture)
from video_family import film

from qvideo import importer
from qvideo.changes import Keeper
from qvideo.rebuild import rebuild
from qvideo.vault import Vault


def asked(root: Path, name: str, content: bytes, instead: str | None = None) -> bytes:  # noqa: F811
    with Vault.open(root, read_only=True) as vault:
        [(number,)] = vault.database.execute("SELECT name_id FROM cx_name WHERE name = ?", (name,)).fetchall()  # fmt: skip
    image = base64.b64encode(content).decode()
    return json.dumps({"picture": {"of": number, "name": name, "image": image, "instead": instead}}).encode()  # fmt: skip


def give(root: Path, name: str, content: bytes, instead: str | None = None) -> tuple[int, dict[str, Any]]:  # noqa: F811  # fmt: skip
    return Keeper(root).do(asked(root, name, content, instead))


def shown(root: Path, name: str) -> str | None:  # noqa: F811
    with Vault.open(root, read_only=True) as vault:
        found = vault.database.execute("SELECT picture FROM cx_portrait JOIN cx_name USING (name_id) WHERE name = ?", (name,)).fetchall()  # fmt: skip
    return found[0][0] if found else None


def a_picture(kind: str, mode: str = "RGB", colour: int = 90) -> bytes:
    made = io.BytesIO()  # noqa: F811
    Image.new(mode, (300, 200), colour).save(made, kind)
    return made.getvalue()


def test_it_goes_into_the_folder_and_no_look_up_replaces_it(root: Path, known: MadeUp) -> None:  # noqa: F811  # fmt: skip
    folder, before = root / LANTERN, shown(root, LANTERN)
    assert before and (folder / "artist.jpg").is_file()  # it was looked up
    mine = a_picture("PNG")
    status, said = give(root, LANTERN, mine, before)
    assert status == 200 and said["picture"] == mark(mine) == shown(root, LANTERN)
    assert (folder / "artist.png").read_bytes() == mine and not (folder / "artist.jpg").exists()
    for size in ("s", "l"):
        assert (root / ".qvideo/stills" / f"{mark(mine)}-{size}.jpg").is_file()
    assert run("lookup", root, "--again") == 0 and run("scan", root) == 0
    assert shown(root, LANTERN) == mark(mine)
    assert (folder / "artist.png").read_bytes() == mine and not (folder / "artist.jpg").exists()
    # What the look-up wrote about its own picture is not said of this one.
    assert "picture_by" not in (folder / "about.md").read_text("utf-8")


def test_someone_without_a_folder_and_another_in_its_place(tmp_path: Path) -> None:
    film(tmp_path / "from" / "[Olle Brandt] [Rope (feat. Hal-Guest)] [1990].mp4", "avc", 1, 1)
    with Vault.create(tmp_path / "v", "entertainment") as vault:
        importer.take_in(vault, tmp_path / "from")
    at, one, two = tmp_path / "v", a_picture("JPEG", colour=1), a_picture("JPEG", colour=2)
    assert give(at, "Hal-Guest", one)[0] == 200
    assert (at / ".qvideo/about/Hal-Guest.jpg").read_bytes() == one
    # Another in its place, when the page knows which one is there.
    status, said = give(at, "Hal-Guest", two)
    assert status == 409 and "Load the page again" in said["wrong"]
    assert shown(at, "Hal-Guest") == mark(one)
    assert give(at, "Hal-Guest", two, mark(one))[0] == 200
    assert (at / ".qvideo/about/Hal-Guest.jpg").read_bytes() == two
    # The files alone say it, too.
    rebuild(at)
    assert shown(at, "Hal-Guest") == mark(two)


def test_a_name_with_signs_that_a_folder_cannot_have(tmp_path: Path) -> None:
    """Said in a file by hand: the name on the disk is another one than theirs."""
    film(tmp_path / "from" / "[Salt-Pepper] [Rope (feat. Hal-Guest)] [1991].mp4", "avc", 2, 1)
    with Vault.create(tmp_path / "v", "entertainment") as vault:
        (vault.folder / "names.yaml").write_text('same:\n  "Salt/Pepper": [Salt-Pepper]\n  "Hal/Guest": [Hal-Guest]\n')  # fmt: skip
        importer.take_in(vault, tmp_path / "from")
    at, mine = tmp_path / "v", a_picture("JPEG")
    assert give(at, "Salt/Pepper", mine)[0] == give(at, "Hal/Guest", mine)[0] == 200
    there = {one.relative_to(at).as_posix() for one in at.rglob("*.jpg") if "stills" not in one.parts}  # fmt: skip
    assert there == {"Salt-Pepper/artist.jpg", ".qvideo/about/Hal-Guest.jpg"}
    rebuild(at)
    assert shown(at, "Hal/Guest") == shown(at, "Salt/Pepper") == mark(mine)


@pytest.mark.parametrize("kind", ["GIF", "BMP", "TIFF"])
def test_what_browsers_do_not_show_becomes_a_jpeg(root: Path, kind: str) -> None:  # noqa: F811
    status, _said = give(root, "Olle Brandt", a_picture(kind, "P" if kind == "GIF" else "RGB"))
    assert status == 200
    with Image.open(root / "Olle Brandt/artist.jpg") as made:  # noqa: F811
        assert made.format == "JPEG" and made.size == (300, 200)


def test_what_is_no_picture_changes_nothing(root: Path) -> None:  # noqa: F811
    whole = a_picture("PNG")
    for content in (b"", b"GIF89a", b"<svg/>", whole[: len(whole) // 2]):
        status, said = give(root, "Olle Brandt", content)
        assert status == 409 and "cannot be read as a picture" in said["wrong"], content[:9]
    assert not list((root / "Olle Brandt").glob("artist.*"))


def test_what_makes_no_sense_changes_nothing(root: Path) -> None:  # noqa: F811
    right = json.loads(asked(root, "Olle Brandt", a_picture("PNG")))["picture"]
    for wrong in ({"of": "1"}, {"of": True}, {"image": 5}, {"image": "§"}, {"instead": "x"}, {"name": None}, {"more": 1}):  # fmt: skip
        assert Keeper(root).do(json.dumps({"picture": right | wrong}).encode())[0] == 400, wrong
    status, said = Keeper(root).do(json.dumps({"picture": right | {"name": "Someone else"}}).encode())  # fmt: skip
    assert status == 409 and "Load it again" in said["wrong"]
    assert shown(root, "Olle Brandt") is None


def test_only_the_page_itself_gives_one(root: Path) -> None:  # noqa: F811
    body = asked(root, "Olle Brandt", a_picture("PNG"))
    for read_only, more, status in ((True, {}, 403), (False, {"Origin": "http://example.com"}, 403), (False, {}, 200)):  # fmt: skip
        with serving(root, read_only=read_only) as client:
            about = {"Origin": f"http://{client.host}", "Content_Type": "application/json"} | more
            assert client.status("/.qvideo/changes", method="POST", body=body, **about) == status
    assert shown(root, "Olle Brandt")
