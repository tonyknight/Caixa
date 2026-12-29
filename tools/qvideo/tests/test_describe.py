"""The texts and pictures in the vault: where they come to be, what stays the owner's, and reading them again."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from made_up_sources import MadeUp, picture
from test_index import read as piece
from test_lookup import LANTERNS, NEW, SALT, made, run  # noqa: F401  (a fixture)
from video_family import film
from video_family import picture as coloured

from qvideo import about, commands, telling
from qvideo.importer import take_in
from qvideo.lookup import LookingUp, found, missing
from qvideo.vault import Vault

SHOT = "Lanterns 1975.jpg"
LANTERN = "The Paper Lanterns"
SAND, MOSS = coloured((200, 180, 140)), coloured((90, 120, 80))


def mark(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()[:16]


@pytest.fixture
def known(made: MadeUp) -> MadeUp:  # noqa: F811
    """The Paper Lanterns with a text and a picture."""
    made.entities["Q11"]["claims"] = {"P18": [SHOT]}
    made.pictures[SHOT] = {"Artist": "Inês Lobo", "LicenseShortName": "CC BY-SA 3.0"}
    made.artists[LANTERNS].more |= {"type": "Group", "area": {"name": "Portugal"}}
    return made


@pytest.fixture
def source(tmp_path: Path) -> Path:
    """Two artists: one is found, one is not."""
    for look, name in enumerate(("[The Paper Lanterns] [Night Ferry] [1981]", "[Olle Brandt] [Rope]")):  # fmt: skip
        film(tmp_path / "from" / f"{name}.mp4", "avc", look, 1)
    return tmp_path / "from"


@pytest.fixture
def root(tmp_path: Path, known: MadeUp, source: Path) -> Path:
    assert run("import", source, "--to", tmp_path / "v", *NEW) == 0
    return tmp_path / "v"


def rows(root: Path) -> list[tuple[Any, ...]]:
    with Vault.open(root) as vault:
        ask = vault.database.execute
        return [
            *ask("SELECT name, file_path, fields, body, notes FROM cx_about JOIN cx_name USING (name_id) ORDER BY 2"),
            *ask("SELECT name, file_path, picture FROM cx_portrait JOIN cx_name USING (name_id) ORDER BY 2"),
        ]  # fmt: skip


def files(root: Path) -> dict[str, bytes]:
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_file() and path.suffix in (".md", ".jpg", ".png") and "stills" not in path.parts
    }


def page_file(root: Path, name: str) -> Any:
    with Vault.open(root, read_only=True) as vault:
        return piece(vault, name)


def of(root: Path, name: str) -> about.About:
    return about.read((root / name / "about.md").read_text())


def test_the_files_come_to_be_after_an_import(root: Path, known: MadeUp) -> None:
    there = files(root)
    assert list(there) == [f"{LANTERN}/about.md", f"{LANTERN}/artist.jpg"]
    assert there[f"{LANTERN}/artist.jpg"] == picture(SHOT.replace(" ", "_"))
    said = of(root, LANTERN)
    assert said.text == "They were a band." and said.fields["type"] == "band"
    assert (said.fields["picture_by"], said.fields["picture_licence"]) == ("Inês Lobo", "CC BY-SA 3.0")  # fmt: skip
    assert said.fields["text_licence"] == "CC BY-SA 4.0" and "wikipedia.org" in said.fields["text_from"]  # fmt: skip
    band, shown = rows(root)
    assert band[:2] == (LANTERN, f"{LANTERN}/about.md") and json.loads(band[2]) == said.fields
    name = mark(there[f"{LANTERN}/artist.jpg"])
    assert shown == (LANTERN, f"{LANTERN}/artist.jpg", name)
    assert all((root / f".qvideo/stills/{name}-{one}.jpg").exists() for one in "sl")
    assert not list((root / ".qvideo/found/pictures").iterdir())
    many = len(known.asked)
    before = rows(root)
    assert run("scan", root) == 0 and run("rebuild", root) == 0
    assert files(root) == there and rows(root) == before
    assert (root / f".qvideo/stills/{name}-l.jpg").exists() and len(known.asked) == many


def test_what_the_owner_did_stays(root: Path, known: MadeUp) -> None:
    path = root / LANTERN / "about.md"
    path.write_text(path.read_text().replace("type: band", "type: duo").replace("## Notes\n", "## Notes\n\nSeen in *Porto*.\n"))  # fmt: skip
    (root / LANTERN / "artist.jpg").write_bytes(SAND)
    known.articles["en", LANTERN] = "They were a good band."
    assert run("scan", root) == 0
    assert rows(root)[1][2] == mark(SAND)
    assert "picture_by" not in of(root, LANTERN).fields  # it is another picture now
    assert run("lookup", root, "--again") == 0
    said = of(root, LANTERN)
    assert (said.fields["type"], said.text, said.notes) == ("duo", "They were a good band.", "Seen in *Porto*.")  # fmt: skip
    assert (root / LANTERN / "artist.jpg").read_bytes() == SAND
    path.write_text(path.read_text().replace("They were a good band.", "My words."))
    known.articles["en", LANTERN] = "They were a very good band."
    known.entities["Q11"]["claims"]["P18"] = ["Lanterns 1980.jpg"]
    known.pictures["Lanterns 1980.jpg"] = {"LicenseShortName": "CC0"}
    assert run("lookup", root, "--again") == 0 and of(root, LANTERN).text == "My words."
    assert (root / LANTERN / "artist.jpg").read_bytes() == SAND
    assert run("rebuild", root) == 0 and of(root, LANTERN).text == "My words."


def test_a_picture_of_the_owner_with_another_ending_stays_the_only_one(tmp_path: Path, known: MadeUp, source: Path) -> None:  # fmt: skip
    root = tmp_path / "v"
    (root / LANTERN).mkdir(parents=True)
    (root / LANTERN / "Artist.PNG").write_bytes(MOSS)
    Vault.create(root, "entertainment").close()
    assert run("import", source, "--to", root) == 0
    assert list(files(root)) == [f"{LANTERN}/about.md"] and rows(root)[1][2] == mark(MOSS)
    assert (root / LANTERN / "Artist.PNG").read_bytes() == MOSS and not known.of("pictures")


def test_what_was_taken_away_does_not_come_back_by_itself(root: Path) -> None:
    there = files(root)
    for name in there:
        (root / name).unlink()
    assert run("scan", root) == 0 and run("lookup", root) == 0 and not files(root)
    assert run("lookup", root, "--again") == 0 and files(root) == there


def test_a_better_picture_takes_the_place_of_qvideos_own(root: Path, known: MadeUp) -> None:
    known.entities["Q11"]["claims"]["P18"] = ["Lanterns 1980.jpg"]
    known.pictures["Lanterns 1980.jpg"] = {"Artist": "Olle", "LicenseShortName": "CC0"}
    run("lookup", root, "--again")
    assert (root / LANTERN / "artist.jpg").read_bytes() == picture("Lanterns_1980.jpg")
    assert of(root, LANTERN).fields["picture_by"] == "Olle"


def test_what_the_owner_writes_of_someone_nobody_knows(root: Path, capsys: pytest.CaptureFixture[str]) -> None:  # fmt: skip
    (root / "Olle Brandt/about.md").write_text("They live next door.\n\n## Notes\n\nA friend.")
    (root / "Olle Brandt/artist.webp").write_bytes(MOSS)
    (root / "about.md").write_text("---\nartist: Nobody\n---\n")  # (it is somebody else's)
    assert run("scan", root) == 0
    some = [one for one in rows(root) if one[0] == "Olle Brandt"]
    assert some[0][3:] == ("They live next door.", "A friend.") and some[1][2] == mark(MOSS)
    capsys.readouterr()
    broken = "---\nartist: [\n---\n"
    (root / "Olle Brandt/about.md").write_text(broken)
    assert run("scan", root) == 0
    assert "Olle Brandt/about.md was left as it is: line 3" in capsys.readouterr().out
    assert (root / "Olle Brandt/about.md").read_text() == broken


def test_an_artist_whose_folder_has_another_name(root: Path) -> None:
    (root / LANTERN).rename(root / "Bands")
    assert run("scan", root) == 0
    assert rows(root)[0][:2] == (LANTERN, "Bands/about.md")
    assert not list((root / ".qvideo/about").glob("*.md"))


def test_a_vault_that_is_used_where_it_lies(tmp_path: Path, known: MadeUp) -> None:
    root = tmp_path / "own"
    film(root / LANTERN / f"[{LANTERN}] [Night Ferry] [1981].mp4", "avc", 1, 1)
    (root / LANTERN / "about.md").write_text("Mine, of something else.")
    before = {path: path.read_bytes() for path in root.rglob("*") if path.is_file()}
    assert run("import", root, "--in-place", *NEW) == 0
    here = f".qvideo/about/{LANTERN}"
    assert {f"{here}.jpg", f"{here}.md"} == set(files(root)) - {f"{LANTERN}/about.md"}
    assert {path: path.read_bytes() for path in before} == before
    there, kept = files(root), rows(root)
    assert [one[1] for one in kept] == [f"{here}.md", f"{here}.jpg"]
    assert run("rebuild", root) == 0 and rows(root) == kept
    (root / f"{here}.md").unlink()
    assert run("lookup", root, "--again") == 0 and files(root) == there
    (root / LANTERN / "artist.png").write_bytes(MOSS)  # one that lies there is shown
    assert run("scan", root) == 0 and rows(root)[1][2] == mark(MOSS)


def test_templates_of_the_vaults_own(root: Path) -> None:
    (root / ".qvideo/templates").mkdir()
    own = root / ".qvideo/templates/artist.md"
    own.write_text("---\nartist: {name}\ncountry: {from}\nmy stars:\n---\n# {name}\n\n{text}\n\n## Notes\n")  # fmt: skip
    assert run("scan", root) == 0
    fields = of(root, LANTERN).fields
    assert fields["country"] == "Portugal" and "my stars" in fields and "from" not in fields


def test_a_picture_that_does_not_answer_is_asked_for_again(tmp_path: Path, known: MadeUp, source: Path) -> None:  # fmt: skip
    known.trouble["pictures"] = 503
    root = tmp_path / "v"
    run("import", source, "--to", root, *NEW)
    assert not list(root.rglob("artist.jpg"))
    with Vault.open(root) as vault:
        [said] = [one for one in found.all(vault) if one["state"] == "found"]
    assert said["left"] == ["pictures"]
    known.trouble.clear()
    run("scan", root)
    assert len(list(root.rglob("artist.jpg"))) == 1


def test_the_page_gets_them_in_pieces(root: Path) -> None:
    data = root / ".qvideo/page/data"
    manifest, names = page_file(root, "manifest"), page_file(root, "names")
    [[number, sign]] = manifest["about"]
    [(one, said)] = page_file(root, f"about/{number}").items()
    assert said["text"] == "<p>They were a band.</p>\n" and said["notes"] == ""
    assert said["fields"]["artist"] == LANTERN and list(names["pictures"]) == [one]
    assert "data-show" in manifest["template"] and "<!--" not in manifest["template"]
    stamp = (data / f"about/{number}.js").stat().st_mtime_ns
    (root / ".qvideo/templates").mkdir()
    (root / ".qvideo/templates/artist.html").write_text('<p data-show="text"></p>')
    assert run("scan", root) == 0
    assert page_file(root, "manifest")["template"] == '<p data-show="text"></p>'
    assert (data / f"about/{number}.js").stat().st_mtime_ns == stamp  # it is as it was
    path = root / LANTERN / "about.md"
    path.write_text(path.read_text() + "\nSeen in Porto.\n")
    assert run("scan", root) == 0 and page_file(root, "manifest")["about"][0][1] != sign
    assert page_file(root, f"about/{number}")[one]["notes"] == "<p>Seen in Porto.</p>\n"
    path.unlink()
    assert run("scan", root) == 0 and page_file(root, "manifest")["about"] == []
    assert not (data / f"about/{number}.js").exists()


# --- Who has none, and why -------------------------------------------------------------------------------


def why(root: Path) -> dict[str, tuple[str | None, str | None]]:
    with Vault.open(root, read_only=True) as vault:
        return {one.name: (one.photo, one.text) for one in missing(vault)}


def test_who_has_none_and_why(root: Path, source: Path, known: MadeUp, capsys: pytest.CaptureFixture[str]) -> None:  # fmt: skip
    assert why(root) == {"Olle Brandt": ("nobody", "nobody")}
    film(source / f"[{SALT[0]}] [{SALT[1]}].mp4", "avc", 7, 1)
    with Vault.open(root) as vault:
        take_in(vault, source)
    assert why(root)["Rui Prado"] == ("waiting", "waiting")
    run("lookup", root)
    assert why(root)["Rui Prado"] == ("check", "check")
    (root / LANTERN / "artist.jpg").unlink()
    (root / ".qvideo/names.yaml").write_text("leave: [Olle Brandt]\n")
    known.entities["Q11"]["pages"] = {}
    capsys.readouterr()
    run("scan", root)
    assert why(root) == {LANTERN: ("gone", None), "Olle Brandt": ("leave", "leave"), "Rui Prado": ("check", "check")}  # fmt: skip
    # Turned off, it says so of whom nobody was asked about.
    settings = root / ".qvideo/vault.yaml"
    settings.write_text(settings.read_text("utf-8").replace("look_up: on", "look_up: off"))
    film(source / "[Ana Reis] [Hay].mp4", "avc", 8, 1)
    run("import", source, "--to", root)
    assert why(root)["Ana Reis"] == ("off", "off")
    capsys.readouterr()
    assert run("lookup", root, "--missing") == 0
    said = capsys.readouterr().out
    assert said.startswith("4 artists have no photo:") and "3 artists have no text:" in said
    assert "  Only you can say who is meant: 1\n" in said and "    Rui Prado\n" in said


def test_a_look_up_ends_with_how_many_and_where_to_read_why(root: Path, capsys: pytest.CaptureFixture[str]) -> None:  # fmt: skip
    capsys.readouterr()
    assert run("lookup", root, "--again") == 0
    said = capsys.readouterr().out
    assert "1 artist has no photo, and 1 artist has no text." in said
    assert f"Who, and why: qvideo lookup --missing {root}" in said
    assert telling.missing([], None) == "Every artist here has a photo and a text."  # type: ignore[arg-type]


def test_what_another_program_found_is_not_asked_again(
    root: Path, known: MadeUp, source: Path
) -> None:
    """`root` stands for the other program: what it found is given to a vault that knows nothing yet."""
    other = root.parent / "other"
    commands.take_in(other, source, purpose="entertainment", look_up=False)
    asked, before = len(known.asked), files(other)
    key = next(one.key for one in commands.artists(other) if one.name == LANTERN)
    said = found.read(next((root / ".qvideo/found").glob("*lantern*.json"))) or {}
    shared = {name: value for name, value in said.items() if name not in ("written", "name", "key", "asked_as")}  # fmt: skip
    given = SimpleNamespace(key=key, said=shared, picture=root / LANTERN / "artist.jpg")
    nobody = SimpleNamespace(key="nobodyhere", said=shared, picture=None)
    assert commands.learn(other, [nobody]) == 0 and files(other) == before
    assert commands.learn(other, [nobody, given, given]) == 1
    assert files(other) == files(root) and rows(other) == rows(root)
    assert commands.learn(other, [given]) == 0  # (it is known now)
    with Vault.open(other, read_only=True) as vault:
        vault.config.look_up = True
        assert [task.wanted.name for task in LookingUp(vault).tasks] == ["Olle Brandt"]
    assert len(known.asked) == asked
    # who is said to be somebody else, is
    third = root.parent / "third"
    commands.take_in(third, source, purpose="entertainment", look_up=False)
    commands.choose(third, LANTERN, "Q42")
    assert commands.learn(third, [given]) == 0
