"""The texts and pictures in the vault: where they come to be, what stays the owner's, and reading them again."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from audio_family import MOSS, SAND
from made_up_sources import MadeUp, picture
from test_bring import source  # noqa: F401  (a fixture)
from test_lookup import LANTERNS, made, run  # noqa: F401  (a fixture)

from qaudio import about, commands, covers
from qaudio.lookup import found
from qaudio.vault import Vault

SHOT = "Lanterns 1975.jpg"
FERRY = "Night Ferry"


@pytest.fixture
def known(made: MadeUp) -> MadeUp:  # noqa: F811
    """The Paper Lanterns with a text, a picture and a cover of their album."""
    made.entities["Q11"]["claims"] = {"P18": [SHOT]}
    made.pictures[SHOT] = {"Artist": "Inês Lobo", "LicenseShortName": "CC BY-SA 3.0"}
    made.covers.add(made.artists[LANTERNS].albums[0]["id"])
    made.artists[LANTERNS].more |= {"type": "Group", "area": {"name": "Portugal"}}
    return made


@pytest.fixture
def root(tmp_path: Path, known: MadeUp, source: Any) -> Path:  # noqa: F811
    """A vault with two artists: one is found, one is not."""
    source("Rain", "The Paper Lanterns", FERRY)
    source("Fog", "Olle Brandt", "Rope")
    assert run("import", source.folder, "--to", tmp_path / "v") == 0
    return tmp_path / "v"


def rows(root: Path) -> list[tuple[Any, ...]]:
    with Vault.open(root) as vault:
        ask = vault.database.execute
        said = ask(
            "SELECT a.kind, coalesce(name, cx_album), file_path, fields, body, a.notes FROM cx_about a LEFT JOIN cx_name USING (name_id)"
            " LEFT JOIN cx_release USING (release_id) ORDER BY file_path"
        ).fetchall()
        shown = ask("SELECT file_path, name, picture FROM cx_portrait LEFT JOIN cx_name USING (name_id) ORDER BY 1").fetchall()  # fmt: skip
        return [*said, *shown, *ask("SELECT cx_album, cover FROM cx_release ORDER BY 1")]


def files(root: Path) -> dict[str, bytes]:
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_file() and path.suffix in (".md", ".jpg", ".png") and "covers" not in path.parts
    }


def of(root: Path, name: str) -> about.About:
    return about.read((root / name).read_text())


LANTERN, ALBUM = "The Paper Lanterns", f"The Paper Lanterns/{FERRY}"


def test_the_files_come_to_be_after_an_import(root: Path, known: MadeUp) -> None:
    there = files(root)
    assert list(there) == [f"{ALBUM}/about.md", f"{ALBUM}/cover.jpg", f"{LANTERN}/about.md", f"{LANTERN}/artist.jpg"]  # fmt: skip
    assert there[f"{LANTERN}/artist.jpg"] == picture(SHOT.replace(" ", "_"))
    said = of(root, f"{LANTERN}/about.md")
    assert said.text == "They were a band." and said.fields["type"] == "band"
    assert (said.fields["picture_by"], said.fields["picture_licence"]) == ("Inês Lobo", "CC BY-SA 3.0")  # fmt: skip
    assert said.fields["text_licence"] == "CC BY-SA 4.0" and "wikipedia.org" in said.fields["text_from"]  # fmt: skip
    album = of(root, f"{ALBUM}/about.md").fields
    assert (album["album"], album["artist"], album["released"]) == (FERRY, LANTERN, "1976")
    assert album["cover_from"].startswith("https://musicbrainz.org/release-group/")
    band, _album = sorted((one for one in rows(root) if one[0] in about.KINDS), reverse=True)
    assert band[:3] == ("artist", LANTERN, f"{LANTERN}/about.md") and json.loads(band[3]) == said.fields  # fmt: skip
    marks = [covers.mark(there[one]) for one in (f"{LANTERN}/artist.jpg", f"{ALBUM}/cover.jpg")]
    assert (f"{LANTERN}/artist.jpg", LANTERN, marks[0]) in rows(root)
    assert (FERRY, marks[1]) in rows(root) and ("Rope", None) in rows(root)
    assert all((root / f".qaudio/covers/{mark}-l.jpg").exists() or list((root / ".qaudio/covers").glob(f"{mark}-*")) for mark in marks)  # fmt: skip
    assert not list((root / ".qaudio/found/pictures").iterdir())
    many = len(known.asked)
    before = rows(root)
    assert run("scan", root) == 0 and run("rebuild", root) == 0
    assert files(root) == there and rows(root) == before
    assert not [one for one in known.asked[many:] if "Brandt" not in str(one.given)]


def test_what_the_owner_did_stays(root: Path, known: MadeUp) -> None:
    path = root / LANTERN / "about.md"
    path.write_text(path.read_text().replace("type: band", "type: duo").replace("## Notes\n", "## Notes\n\nSeen in *Porto*.\n"))  # fmt: skip
    (root / LANTERN / "artist.jpg").write_bytes(SAND)
    (root / ALBUM / "cover.jpg").unlink()
    (root / ALBUM / "about.md").unlink()
    known.articles["en", LANTERN] = "They were a good band."
    assert run("scan", root) == 0
    assert (LANTERN, covers.mark(SAND)) in [one[1:] for one in rows(root)]
    assert not (
        root / ALBUM / "about.md"
    ).exists()  # what was taken away does not come back by itself
    assert "picture_by" not in of(root, f"{LANTERN}/about.md").fields  # it is another picture now
    assert run("lookup", root, "--again") == 0
    said = of(root, f"{LANTERN}/about.md")
    assert (said.fields["type"], said.text, said.notes) == ("duo", "They were a good band.", "Seen in *Porto*.")  # fmt: skip
    assert (root / LANTERN / "artist.jpg").read_bytes() == SAND
    assert (root / ALBUM / "cover.jpg").exists() and (root / ALBUM / "about.md").exists()
    path.write_text(path.read_text().replace("They were a good band.", "My words."))
    known.articles["en", LANTERN] = "They were a very good band."
    assert run("lookup", root, "--again") == 0 and of(root, f"{LANTERN}/about.md").text == "My words."  # fmt: skip


def test_a_better_picture_takes_the_place_of_qaudios_own(root: Path, known: MadeUp) -> None:
    known.entities["Q11"]["claims"]["P18"] = ["Lanterns 1980.jpg"]
    known.pictures["Lanterns 1980.jpg"] = {"Artist": "Olle", "LicenseShortName": "CC0"}
    run("lookup", root, "--again")
    assert (root / LANTERN / "artist.jpg").read_bytes() == picture("Lanterns_1980.jpg")
    assert of(root, f"{LANTERN}/about.md").fields["picture_by"] == "Olle"


def test_what_the_owner_writes_of_someone_nobody_knows(
    root: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (root / "Olle Brandt/about.md").write_text("They live next door.\n\n## Notes\n\nA friend.")
    (root / "Olle Brandt/Artist.PNG").write_bytes(MOSS)
    (root / "Olle Brandt/Rope/about.md").write_text("---\nalbum: [\n---\n")
    (root / "about.md").write_text("---\nartist: Nobody\n---\n")
    capsys.readouterr()
    assert run("scan", root) == 1
    said = capsys.readouterr().out
    assert "Olle Brandt/Rope/about.md" in said
    kept = [one for one in rows(root) if one[1] == "Olle Brandt"]
    assert kept[0][4:] == ("They live next door.", "A friend.") and kept[1][2] == covers.mark(MOSS)
    assert (root / "Olle Brandt/Rope/about.md").read_text() == "---\nalbum: [\n---\n"


def test_a_vault_that_is_used_where_it_lies(
    tmp_path: Path, known: MadeUp, source: Any
) -> None:  # noqa: F811
    place = source("Rain", LANTERN, FERRY)
    before = {path: path.read_bytes() for path in source.folder.rglob("*") if path.is_file()}
    with Vault.create(source.folder, in_place=True):
        pass
    assert run("scan", source.folder) == 0
    there = files(source.folder)
    here = ".qaudio/about"
    assert sorted(there) == [f"{here}/{LANTERN} - {FERRY}.jpg", f"{here}/{LANTERN} - {FERRY}.md", f"{here}/{LANTERN}.jpg", f"{here}/{LANTERN}.md"]  # fmt: skip
    assert {path: path.read_bytes() for path in before} == before and place in before
    assert not list(source.folder.glob("*.md")) and not list(place.parent.glob("*.jpg"))
    mark = covers.mark(there[f"{here}/{LANTERN} - {FERRY}.jpg"])
    assert (FERRY, mark) in rows(source.folder)
    kept = rows(source.folder)
    assert run("rebuild", source.folder) == 0 and rows(source.folder) == kept
    (source.folder / here / f"{LANTERN}.md").unlink()
    assert run("lookup", source.folder, "--again") == 0 and files(source.folder) == there


def test_templates_of_the_vaults_own(root: Path) -> None:
    (root / ".qaudio/templates").mkdir()
    own = root / ".qaudio/templates/artist.md"
    own.write_text(
        "---\nartist: {name}\ncountry: {from}\nmy stars:\n---\n# {name}\n\n{text}\n\n## Notes\n"
    )
    assert run("scan", root) == 0
    fields = of(root, f"{LANTERN}/about.md").fields
    assert fields["country"] == "Portugal" and "my stars" in fields and "from" not in fields


def test_pictures_that_do_not_answer_are_asked_for_again(
    tmp_path: Path, known: MadeUp, source: Any  # noqa: F811
) -> None:
    known.trouble["pictures"] = known.trouble["Cover Art Archive"] = 503
    source("Rain", LANTERN, FERRY)
    root = tmp_path / "v"
    run("import", source.folder, "--to", root)
    assert not list(root.rglob("artist.jpg")) and not list(root.rglob("cover.jpg"))
    with Vault.open(root) as vault:
        [said] = found.all(vault)
    assert said["left"] == ["pictures", "Cover Art Archive"]
    known.trouble.clear()
    run("scan", root)
    assert len(list(root.rglob("artist.jpg"))) == len(list(root.rglob("cover.jpg"))) == 1
    known.covers.clear()
    source("Boat", LANTERN, "Low Tide")
    run("import", source.folder, "--to", root)
    asked = len(known.of("Cover Art Archive"))
    run("scan", root)
    assert (
        len(known.of("Cover Art Archive")) == asked
    )  # once told that there is none, it is not asked again


def test_the_page_gets_them_in_pieces(root: Path) -> None:
    data = root / ".qaudio/page/data"

    def read(name: str) -> Any:
        return json.loads((data / f"{name}.js").read_text()[len("qaudio.take(") : -len(");\n")])

    manifest, names = read("manifest"), read("names")
    assert {part: len(some) for part, some in manifest["about"].items()} == {"names": 1, "albums": 1}  # fmt: skip
    [number, mark] = manifest["about"]["names"][0]
    [(one, said)] = read(f"about/names-{number}").items()
    assert said["kind"] == "artist" and said["text"] == "<p>They were a band.</p>\n"
    assert said["fields"]["artist"] == LANTERN and said["notes"] == ""
    assert list(names["pictures"]) == [one]
    assert "data-show" in manifest["templates"]["artist"] and "<!--" not in manifest["templates"]["artist"]  # fmt: skip
    stamp = (data / f"about/names-{number}.js").stat().st_mtime_ns
    (root / ".qaudio/templates").mkdir()
    (root / ".qaudio/templates/artist.html").write_text('<p data-show="text"></p>')
    assert run("scan", root) == 0
    assert read("manifest")["templates"]["artist"] == '<p data-show="text"></p>'
    assert (data / f"about/names-{number}.js").stat().st_mtime_ns == stamp  # it is as it was
    path = root / LANTERN / "about.md"
    path.write_text(path.read_text() + "\nSeen in Porto.\n")
    assert run("scan", root) == 0 and read("manifest")["about"]["names"][0][1] != mark
    assert read(f"about/names-{number}")[one]["notes"] == "<p>Seen in Porto.</p>\n"
    path.unlink()
    assert run("scan", root) == 0 and read("manifest")["about"]["names"] == []
    assert not (data / f"about/names-{number}.js").exists()


def test_what_was_found_can_be_handed_over(root: Path, known: MadeUp) -> None:
    [one] = commands.found_out(root)
    assert one.key == next(
        someone.key for someone in commands.everyone(root) if someone.name == LANTERN
    )
    assert one.said["text"]["text"] == "They were a band." and one.said["state"] == "found"
    assert (
        not {"albums", "written", "name", "key", "kind"} & one.said.keys()
    )  # (what is this vault's own)
    assert one.picture == root / LANTERN / "artist.jpg"
    # a photo that the owner put there is theirs, and not what was found
    one.picture.write_bytes(SAND)
    assert run("scan", root) == 0
    assert commands.found_out(root)[0].picture is None
