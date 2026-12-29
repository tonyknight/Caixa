"""Playlists are files a person can write; no entry of one is lost."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any, Iterator

import pytest
from test_index import read as page_file
from video_family import film

from qvideo import importer, playlists, scan, telling, undo
from qvideo.errors import QvideoError
from qvideo.rebuild import rebuild
from qvideo.vault import Vault

MUSIC = [
    "[The Paper Lanterns] [Salt] [1976]", "[The Paper Lanterns] [Salt] [1981] [Live in Porto]", "[Ana Reis] [Salt] [1979]",
    "[Ana Reis & Olle Brandt] [Água] [1979]", "[Ana Reis] [Lighthouse (feat. Rui Prado)] [1979]", "[Olle Brandt] [Only One] [1990]",
    "Loose ends",
]  # fmt: skip
HOME = ["(2004-07-04) 18-30-05 [Ana Cruz]", "(2004-07-04) 18-31-00 [Ana Cruz] The pier", "(2005-01-02) 09-00-00 [Teo Cruz]"]  # fmt: skip


@pytest.fixture(scope="module")
def made(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    """Two vaults, to be copied."""
    root = tmp_path_factory.mktemp("lists")
    for purpose, all_of_it in ("entertainment", MUSIC), ("home", HOME):
        (root / f"from {purpose}").mkdir()
        for number, name in enumerate(all_of_it):
            film(root / f"from {purpose}" / f"{name}.mp4", "avc", number + (20 if purpose == "home" else 0), 1)  # fmt: skip
        with Vault.create(root / purpose, purpose) as vault:
            importer.take_in(vault, root / f"from {purpose}")
    return {purpose: root / purpose for purpose in ("entertainment", "home")}


@pytest.fixture
def vault(made: dict[str, Path], tmp_path: Path) -> Iterator[Vault]:
    with Vault.open(shutil.copytree(made["entertainment"], tmp_path / "v")) as one:
        yield one


@pytest.fixture
def home(made: dict[str, Path], tmp_path: Path) -> Iterator[Vault]:
    with Vault.open(shutil.copytree(made["home"], tmp_path / "h")) as one:
        yield one


def write(vault: Vault, name: str, *tracks: Any, **said: Any) -> Path:
    path = vault.playlists / name
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps({"playlist": {"title": path.stem, **said, "track": tracks}}))
    return path


def entries(vault: Vault, title: str) -> list[str | None]:
    """The files that a playlist's entries are."""
    return [path and Path(path).stem for (path,) in vault.database.execute(
        "SELECT v.file_path FROM cx_playlist p JOIN cx_playlist_entry USING (playlist_id) LEFT JOIN cx_video v USING (video_id)"
        " WHERE p.title = ? ORDER BY position", (title,))]  # fmt: skip


def by(title: str, creator: str = "", **more: Any) -> dict[str, Any]:
    return {"title": title, **({"creator": creator} if creator else {}), **more}


@pytest.mark.parametrize(
    "track, found",
    [
        (by("Salt", "The Paper Lanterns"), 0),
        (by("salt (LIVE)", "paper lanterns"), 1),
        (by("Salt (1981)", "The Paper Lanterns"), 1),
        (by("Salt (Official Video) [HD]", "The Paper Lanterns"), 0),
        (by("Salt (Acoustic)", "The Paper Lanterns"), None),
        (by("Salt", "Ana Reis"), 2),
        (by("Salt", "Nobody"), None),
        (by("Salt"), None),  # whose?
        (by("Ana Reis - Salt"), 2),
        (by("[The Paper Lanterns] [Salt] [1981] [Live in Porto]"), 1),
        (by("Only One"), 5),
        (by("Agua", "Ana Reis"), 3),
        (by("AGUA!", "Olle Brandt and Ana Reis"), 3),
        (by("Lighthouse", "Reis, Ana feat. Rui Prado"), 4),
        (by("Lighthouse (feat. Rui Prado)", "Ana Reis"), 4),
        (by("Lighthouse", "Rui Prado"), 4),
        (by("loose ends"), 6),
        ({"location": "../Ana Reis/[Ana Reis] [Salt] [1979].mp4"}, 2),
        ({"location": ["Ana%20Reis/%5BAna%20Reis%5D%20%5BSalt%5D%20%5B1979%5D.mp4"]}, 2),
        ({"location": "../../../elsewhere.mp4"}, None),
        ({"location": "https://example.org/Salt.mp4", "title": "Nothing"}, None),
    ],
)  # fmt: skip
def test_an_entry_is_found_by_what_it_says(vault: Vault, track: dict[str, Any], found: int | None) -> None:  # fmt: skip
    path = write(vault, "One.json", track)
    report = scan.scan(vault).playlists
    assert (report.changed, report.failed, report.lost) == (["One"], [], int(found is None))
    assert entries(vault, "One") == [None if found is None else MUSIC[found]]
    after = json.loads(path.read_text())["playlist"]["track"]
    if found is None:
        assert after == [track]
        return
    film = vault.database.execute("SELECT film_sha256 FROM cx_video WHERE file_name = ?", (f"{MUSIC[found]}.mp4",)).fetchone()[0]  # fmt: skip
    assert after == [{**track, "identifier": f"qvideo:{film}"}]
    assert not scan.scan(vault)  # nothing is left to do


def test_home_videos_are_found_by_the_names_of_their_files(home: Vault) -> None:
    write(home, "Ana.json", by(HOME[0]), by(f"{HOME[1]}.mp4"), by("The Pier"), {"location": f"2005/{HOME[2]}.mp4"}, by("Ana Cruz"))  # fmt: skip
    assert scan.scan(home).playlists.lost == 1
    assert entries(home, "Ana") == [HOME[0], HOME[1], HOME[1], HOME[2], None]


def test_a_renamed_or_a_moved_file_loses_no_entry(vault: Vault, tmp_path: Path) -> None:
    write(vault, "Kept.json", by("Only One", "Olle Brandt"), by("Salt", "Ana Reis"))
    scan.scan(vault)
    (vault.root / "Olle Brandt" / f"{MUSIC[5]}.mp4").rename(vault.root / "Olle Brandt/[Olle Brandt] [Another] [1991].mp4")  # fmt: skip
    (vault.root / "Ana Reis" / f"{MUSIC[2]}.mp4").rename(vault.root / "salt.mp4")
    scan.scan(vault)
    there = ["[Olle Brandt] [Another] [1991]", "salt"]
    assert entries(vault, "Kept") == there
    copy = shutil.copytree(vault.root, tmp_path / "copy")
    assert rebuild(copy).playlists.changed == ["Kept"]
    with Vault.open(copy) as again:
        assert entries(again, "Kept") == there


def test_what_is_not_there_is_found_once_it_is(vault: Vault, tmp_path: Path) -> None:
    write(vault, "Later.json", by("Not Yet", "Olle Brandt"), by("Only One", "Olle Brandt"))
    assert scan.scan(vault).playlists.lost == 1
    more = "[Olle Brandt] [Not Yet] [1992]"
    (tmp_path / "more").mkdir()
    film(tmp_path / "more" / f"{more}.mp4", "avc", 30, 1)
    result = importer.take_in(vault, tmp_path / "more")
    assert (result.playlists.changed, result.playlists.lost) == (["Later"], 0)
    assert "1 playlist new or changed." in telling.imported(result, vault.purpose)
    assert entries(vault, "Later")[0] == more
    lists = page_file(vault, "playlists")["lists"]
    assert [one["title"] for one in lists] == ["Later"] and min(lists[0]["of"]) > 0
    # a video that is gone for a while keeps its place
    path = vault.root / "Olle Brandt" / f"{more}.mp4"
    path.rename(tmp_path / "away.mp4")
    scan.scan(vault)
    [said] = page_file(vault, "playlists")["lists"]
    assert said["of"][0] == -1 and said["lost"] == [["Not Yet", "Olle Brandt"]]
    (tmp_path / "away.mp4").rename(path)
    scan.scan(vault)
    assert entries(vault, "Later")[0] == more
    assert min(page_file(vault, "playlists")["lists"][0]["of"]) > 0
    # and one whose import is taken back is named again

    undo.take_back(vault, undo.imports(vault)[-1].number, tmp_path / "back")
    assert page_file(vault, "playlists")["lists"][0]["lost"] == [["Not Yet", "Olle Brandt"]]


def test_the_file_stays_a_persons_own(vault: Vault) -> None:
    path = write(vault, "Mine.json", by("Salt", "Ana Reis", image="x.jpg", identifier="isrc:ZZABC7600001"), by("Gone", "Nobody"), creator="Me", annotation="For Porto", license="none")  # fmt: skip
    scan.scan(vault)
    said = path.read_text("utf-8")
    inner = json.loads(said)["playlist"]
    assert list(inner) == ["title", "creator", "annotation", "license", "track"]
    assert inner["track"][0]["image"] == "x.jpg"
    assert inner["track"][0]["identifier"][0] == "isrc:ZZABC7600001"
    assert inner["track"][1] == by("Gone", "Nobody")
    assert sum(one.startswith("    {") for one in said.splitlines()) == 2  # a line for each video
    [one] = page_file(vault, "playlists")["lists"]
    assert (one["title"], one["creator"], one["note"], one["lost"]) == ("Mine", "Me", "For Porto", [["Gone", "Nobody"]])  # fmt: skip
    assert one["file"] == "Playlists/Mine.json" and len(one["mark"]) == 16


def test_a_query_is_a_playlist(vault: Vault) -> None:
    write(vault, "By hand.json", query="artist:Ana")
    (vault.playlists / "Saved.jspf").write_text(json.dumps({"playlist": {"title": "Saved", "extension": {playlists.APP: [{"query": "year:1979", "sort": "-title"}]}}}))  # fmt: skip
    assert sorted(scan.scan(vault).playlists.changed) == ["By hand", "Saved"]
    said = page_file(vault, "playlists")["lists"]
    assert [(one["title"], one["query"], one.get("sort"), one["of"]) for one in said] == [("By hand", "artist:Ana", None, []), ("Saved", "year:1979", "-title", [])]  # fmt: skip


def test_a_playlist_that_is_removed_or_wrong(vault: Vault) -> None:
    path = write(vault, "One.json", by("Only One"))
    scan.scan(vault)
    path.unlink()
    (vault.playlists / "Broken.json").write_text('{"playlist": {"title": "x", "track": [}}')
    (vault.playlists / "Other.json").write_text("[1, 2]")
    report = scan.scan(vault)
    assert report.playlists.gone == ["One"] and page_file(vault, "playlists")["lists"] == []
    assert [name for name, _why in report.playlists.failed] == ["Playlists/Broken.json", "Playlists/Other.json"]  # fmt: skip
    said = telling.scanned(report, vault.purpose)
    assert "1 playlist removed." in said and "Playlists/Broken.json: it is no JSON: " in said


@pytest.mark.parametrize("content", [b"\xff\xfe", b"{}", b'{"playlist": []}', b'{"playlist": {}}', b'{"playlist": {"track": {}}}', b'{"playlist": {"track": [1]}}'])  # fmt: skip
def test_what_is_no_playlist_says_why(content: bytes) -> None:
    with pytest.raises(QvideoError):
        playlists.read(content)
