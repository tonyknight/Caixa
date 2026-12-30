"""A photo that somebody gives an artist in the served page: where one put there by hand would be, and there for good."""

from __future__ import annotations

import base64
import io
from pathlib import Path
from typing import Any

import pytest
from made_up_client import serving
from made_up_sources import MadeUp, picture
from PIL import Image
from test_answered import do, id_of, keeper  # noqa: F401  (a fixture)
from test_bring import source  # noqa: F401  (a fixture)
from test_describe import LANTERN, known, root  # noqa: F401  (fixtures)
from test_lookup import made, run  # noqa: F401  (a fixture)

from qaudio import commands, covers
from qaudio.changes import Keeper
from qaudio.vault import Vault


def give(keeper: Keeper, name: str, content: bytes, instead: str | None = None) -> tuple[int, dict[str, Any]]:  # noqa: F811  # fmt: skip
    _part, number, called = id_of(keeper, name)
    image = base64.b64encode(content).decode()
    return do(keeper, photo={"of": number, "name": called, "image": image, "instead": instead})


def shown(root: Path, name: str) -> str | None:  # noqa: F811
    with Vault.open(root, read_only=True) as vault:
        found = vault.database.execute("SELECT picture FROM cx_portrait JOIN cx_name USING (name_id) WHERE name = ?", (name,)).fetchall()  # fmt: skip
    return found[0][0] if found else None


def a_picture(kind: str, size: tuple[int, int] = (300, 200), mode: str = "RGB") -> bytes:
    made = io.BytesIO()
    Image.new(mode, size, 90).save(made, kind)
    return made.getvalue()


def test_it_goes_into_the_folder_and_no_look_up_replaces_it(keeper: Keeper, known: MadeUp) -> None:  # noqa: F811  # fmt: skip
    folder = keeper.root / LANTERN
    before = shown(keeper.root, LANTERN)
    assert before and (folder / "artist.jpg").is_file()  # it was looked up
    mine = a_picture("PNG")
    status, said = give(keeper, LANTERN, mine, before)
    assert status == 200 and said["picture"] == covers.mark(mine) == shown(keeper.root, LANTERN)
    assert (folder / "artist.png").read_bytes() == mine and not (folder / "artist.jpg").exists()
    for size in ("s", "l"):
        assert (keeper.root / ".qaudio/covers" / f"{covers.mark(mine)}-{size}.jpg").is_file()
    assert run("lookup", keeper.root, "--again") == 0 and run("scan", keeper.root) == 0
    assert shown(keeper.root, LANTERN) == covers.mark(mine)
    assert (folder / "artist.png").read_bytes() == mine and not (folder / "artist.jpg").exists()
    # What the look-up wrote about its own picture is not said of this one.
    assert "picture_by" not in (folder / "about.md").read_text("utf-8")


def test_someone_without_a_folder(tmp_path: Path, source: Any) -> None:  # noqa: F811
    source("Rain", "Hal Guest", "Hits", owner="Various Artists")
    root = tmp_path / "v"  # noqa: F811
    commands.take_in(root, source.folder, look_up=False)
    keeper = Keeper(root)  # noqa: F811
    one, two = picture("one"), picture("two")
    assert give(keeper, "Hal Guest", one)[0] == 200
    assert (root / ".qaudio/about/Hal Guest.jpg").read_bytes() == one
    # Another in its place, when the page knows which one is there.
    status, said = give(keeper, "Hal Guest", two)
    assert status == 409 and "Load the page again" in said["wrong"]
    assert shown(root, "Hal Guest") == covers.mark(one)
    assert give(keeper, "Hal Guest", two, covers.mark(one))[0] == 200
    assert (root / ".qaudio/about/Hal Guest.jpg").read_bytes() == two
    # The files alone say it, too.
    commands.rebuild(root)
    assert shown(root, "Hal Guest") == covers.mark(two)


def lying(folder: Path) -> Path:
    """A vault that is used where it lies: nobody in it has a folder."""
    with Vault.create(folder, in_place=True, look_up=False):
        pass
    commands.scan(folder)
    return folder / ".qaudio/about"


def test_the_whole_name_of_someone_without_a_folder(tmp_path: Path, source: Any) -> None:  # noqa: F811
    """A name with a slash, beside someone who has the name of what comes after it."""
    source("Rain", "One/Two", "Rope: Salt")
    source("Fog", "Two", "Rope")
    here, mine, theirs = lying(source.folder), picture("one"), picture("two")
    keeper = Keeper(source.folder)  # noqa: F811
    assert give(keeper, "One/Two", mine)[0] == 200 and shown(source.folder, "Two") is None
    assert give(keeper, "Two", theirs)[0] == 200
    assert sorted(one.name for one in here.iterdir()) == ["One-Two.jpg", "Two.jpg"]
    assert shown(source.folder, "One/Two") == covers.mark(mine)
    assert shown(source.folder, "Two") == covers.mark(theirs)


def test_a_picture_under_the_short_name_it_once_got_is_still_found(tmp_path: Path, source: Any) -> None:  # noqa: F811  # fmt: skip
    source("Rain", "One/Two", "Rope")
    here, old, new = lying(source.folder), picture("one"), picture("two")
    here.mkdir(parents=True, exist_ok=True)
    (here / "Two.jpg").write_bytes(old)
    commands.scan(source.folder)
    assert shown(source.folder, "One/Two") == covers.mark(old)
    (here / "One-Two.jpg").write_bytes(new)  # the whole name comes first
    commands.scan(source.folder)
    assert shown(source.folder, "One/Two") == covers.mark(new)
    source("Fog", "Two", "Salt")  # and somebody of just that name before one who only once had it
    commands.scan(source.folder)
    assert shown(source.folder, "Two") == covers.mark(old)


def test_a_photo_of_a_show(tmp_path: Path, own_family: Any) -> None:
    root = tmp_path / "Radio"  # noqa: F811
    commands.take_in(root, own_family.radio, purpose="spoken", look_up=False)
    name = next(one.name for one in commands.everyone(root) if "show" in one.roles)
    assert give(Keeper(root), name, picture("one"))[0] == 200
    [file] = root.glob("*/show.jpg")
    assert file.read_bytes() == picture("one") and shown(root, name) == covers.mark(picture("one"))


@pytest.mark.parametrize("kind", ["GIF", "TIFF", "BMP"])
def test_what_browsers_do_not_show_becomes_a_jpeg(keeper: Keeper, kind: str) -> None:  # noqa: F811
    status, said = give(keeper, LANTERN, a_picture(kind), shown(keeper.root, LANTERN))
    assert status == 200 and said["picture"]
    with Image.open(keeper.root / LANTERN / "artist.jpg") as image:
        assert image.format == "JPEG" and image.size == (300, 200)


@pytest.mark.parametrize("content", [b"", b"%PDF-1.7 no picture", picture("one")[:300]], ids=["nothing", "a document", "cut off"])  # fmt: skip
def test_what_is_no_picture_changes_nothing(keeper: Keeper, content: bytes) -> None:  # noqa: F811
    before = shown(keeper.root, LANTERN)
    files = sorted((keeper.root / LANTERN).iterdir())
    status, said = give(keeper, LANTERN, content, before)
    assert status == 409 and "cannot be read as a picture" in said["wrong"]
    assert shown(keeper.root, LANTERN) == before
    assert sorted((keeper.root / LANTERN).iterdir()) == files


def test_what_makes_no_sense_changes_nothing(keeper: Keeper) -> None:  # noqa: F811
    _part, number, name = id_of(keeper, LANTERN)
    image = base64.b64encode(picture("one")).decode()
    fine = {"of": number, "name": name, "image": image, "instead": None}
    for wrong in ({"image": "ä"}, {"image": 1}, {"of": "1"}, {"of": True}, {"instead": 5}, {"to": "../x"}):  # fmt: skip
        assert do(keeper, photo={**fine, **wrong})[0] == 400, wrong
    assert do(keeper, photo={**fine, "name": "Somebody else"})[0] == 409


def test_only_the_player_itself_gives_one(keeper: Keeper) -> None:  # noqa: F811
    with serving(keeper.root) as client:
        body = b'{"photo": {}}'
        about = {"Content_Type": "application/json", "Origin": "http://elsewhere.example"}
        assert client.ask("/.qaudio/changes", "POST", body, **about)[0] == 403
        about["Origin"] = f"http://{client.host}"
        assert client.ask("/.qaudio/changes", "POST", body, **about)[0] == 400
