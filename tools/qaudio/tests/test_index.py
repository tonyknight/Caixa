"""The page's data files: what is in them, and that only what changed is written."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Iterator

import large_vault
import pytest

from qaudio import index, pages, playlists
from qaudio.vault import Vault


def read(vault: Vault, name: str) -> Any:
    text = (vault.page / "data" / f"{name}.js").read_text("utf-8")
    assert text.startswith("qaudio.take(") and text.endswith(");\n")
    return json.loads(text[len("qaudio.take(") : -3])


def unrun(runs: list[int]) -> list[int]:
    return [first + k for first, many in zip(runs[::2], runs[1::2]) for k in range(many)]


@pytest.fixture
def vault(tmp_path: Path) -> Iterator[Vault]:
    with Vault.open(large_vault.build(tmp_path, recordings=300, artists=20)) as opened:
        yield opened


def written(vault: Vault) -> set[str]:
    return {path.relative_to(vault.root).as_posix() for path in (vault.page / "data").rglob("*.js")}


def test_what_the_page_gets_is_what_the_database_has(vault: Vault) -> None:
    index.write(vault)
    manifest, names, albums, songs = (
        read(vault, one) for one in ("manifest", "names", "albums", "songs/0")
    )
    assert manifest["count"] == songs["n"] == 300
    assert manifest["words"]["centre"] == ["artist", "artists"]
    ids, name_of = unrun(songs["ids"]), dict(zip(unrun(names["ids"]), names["name"].split("\n")))
    album_of = dict(zip(unrun(albums["ids"]), albums["title"].split("\n")))
    folder_of = dict(zip(unrun(albums["ids"]), albums["folder"].split("\n")))
    titles, files = songs["title"].split("\n"), songs["file"].split("\n")
    at = 0
    for row, one in enumerate(ids):
        path, sound, title, album, year, artist, track = vault.database.execute(
            "SELECT file_path, sound_sha256, cx_title, cx_album, r.cx_year, (SELECT name FROM cx_credit c JOIN cx_name USING (name_id)"
            " WHERE c.recording_id = r.recording_id AND role = 'artist'), cx_track_number FROM cx_recording r JOIN cx_release"
            " USING (release_id) WHERE recording_id = ?",
            (one,),
        ).fetchone()
        assert (titles[row], album_of[songs["album"][row]], songs["track"][row]) == (
            title,
            album,
            track,
        )
        assert folder_of[songs["album"][row]] + "/" + files[row].replace("\t", title) == path
        assert songs["mark"][row * 16 : row * 16 + 16] == sound[:16]
        assert songs["date"][row] == year * 10000
        parts = songs["who"][at : at + songs["parts"][row]]
        at += len(parts)
        assert name_of[parts[0] // 8] == artist and index.ROLES[parts[0] % 8] == "artist"
    [first] = [n for n, one in enumerate(names["name"].split("\n")) if one == name_of[1]]
    counted = vault.database.execute(
        "SELECT count(*) FROM cx_credit WHERE name_id = 1 AND role = 'artist'"
    ).fetchone()
    assert (names["songs"][first],) == counted


def test_the_rest_is_in_pieces_of_its_own(vault: Vault) -> None:
    vault.database.execute(
        "INSERT INTO cx_credit VALUES (5, 'performer', 1, 2, 'Someone', 'cello')"
    )
    vault.database.execute(
        "UPDATE cx_recording SET cx_comment = 'From the quay', cx_bpm = 96 WHERE recording_id = 5"
    )
    vault.database.execute("INSERT INTO cx_value_source VALUES (5, 'cx_date', 'TDRC')")
    vault.database.execute("INSERT INTO cx_value_conflict VALUES (5, 'cx_date', 'TYER', '1999')")
    index.write(vault)
    credits = read(vault, "credits/0")
    assert [number for number, _ in read(vault, "manifest")["credits"]] == [0]
    assert (credits["parts"][4], sum(credits["parts"])) == (1, 1)
    assert (credits["who"][0] // 16, index.OTHERS[credits["who"][0] % 16]) == (2, "performer")
    assert (credits["detailOf"], credits["details"]) == ([0, 0], ["cello"])
    said = read(vault, "details/0")["5"]
    assert (said["cx_comment"], said["cx_bpm"]) == ("From the quay", 96.0)
    assert (said["conflicts"], said["sources"]) == (
        [["cx_date", "TYER", "1999"]],
        {"cx_date": "TDRC"},
    )
    assert set(read(vault, "lyrics/0")) == {str(one) for one in range(10, 301, 10)}


def test_only_what_changed_is_written(vault: Vault) -> None:
    first = index.write(vault)
    assert first > 5 and index.write(vault) == 0
    vault.database.execute("UPDATE cx_recording SET cx_title = 'Another' WHERE recording_id = 150")
    before = {path: path.stat().st_mtime_ns for path in vault.root.rglob("*.js")}
    index.write(vault, [150])
    changed = {
        path.name
        for path in vault.root.rglob("*.js")
        if before.get(path) != path.stat().st_mtime_ns
    }
    assert changed == {
        "0.js",
        "manifest.js",
    }  # (the piece of songs; its details do not say the title)
    assert "Another" in read(vault, "songs/0")["title"].split("\n")


def test_what_is_missing_is_not_shown(vault: Vault) -> None:
    index.write(vault)
    there = written(vault)
    vault.database.execute("UPDATE cx_recording SET missing_since = 'x' WHERE recording_id >= 200")
    index.write(vault, range(200, 301))
    assert read(vault, "manifest")["count"] == 199
    assert there - written(vault) == {
        ".qaudio/page/data/details/2.js",
        ".qaudio/page/data/details/3.js",
    }


def test_the_files_follow_when_a_change_was_cut_off(vault: Vault) -> None:
    index.write(vault)
    with pytest.raises(KeyboardInterrupt), index.keeping(vault) as changes:
        vault.database.execute("UPDATE cx_recording SET cx_title = 'Noted' WHERE recording_id = 7")
        changes.recordings.add(7)
        raise KeyboardInterrupt
    assert "Noted" in read(vault, "songs/0")["title"]
    (vault.page / "unfinished").touch()  # as a power cut leaves it
    vault.database.execute("UPDATE cx_recording SET cx_title = 'Unnoted' WHERE recording_id = 8")
    with index.keeping(vault) as changes:
        assert changes.whole
    assert "Unnoted" in read(vault, "songs/0")["title"]


def test_the_page_says_what_the_folder_is_without_scripts(vault: Vault) -> None:
    index.write(vault)
    text = (vault.root / "index.html").read_text("utf-8")
    assert "{{" not in text and "300 songs" in text and "A folder for each artist" in text
    note = (vault.folder / "README.txt").read_text("utf-8")
    assert note.startswith("Music\n") and "{{" not in note


def test_someones_own_page_keeps_its_name(vault: Vault) -> None:
    (vault.root / "index.html").write_text("<p>mine", encoding="utf-8")
    index.write(vault)
    assert (vault.root / "index.html").read_text("utf-8") == "<p>mine"
    assert pages.page(vault.root) == vault.root / "qaudio.html"


def test_playlists_with_what_is_lost_in_them(vault: Vault) -> None:
    mark = [sound for (sound,) in vault.database.execute("SELECT sound_sha256 FROM cx_recording ORDER BY recording_id LIMIT 2")]  # fmt: skip
    vault.playlists.mkdir()
    tracks = [{"identifier": f"qaudio:{mark[1]}"}, {"title": "Gone", "creator": "Nobody"}, {"identifier": f"qaudio:{mark[0]}", "title": "Salt"}]  # fmt: skip
    (vault.playlists / "Boat.json").write_text(json.dumps({"playlist": {"title": "Boat", "annotation": "x", "track": tracks}}))  # fmt: skip
    (vault.playlists / "Old.json").write_text(json.dumps({"playlist": {"title": "Old", "query": "year:..1980", "sort": "-year"}}))  # fmt: skip
    playlists.keep(vault)
    index.write(vault)
    marks = read(vault, "manifest")["playlists"]
    begins = {path.stem: hashlib.sha256(path.read_bytes()).hexdigest()[:16] for path in vault.playlists.iterdir()}  # fmt: skip
    assert read(vault, "playlists") == {
        "lists": [
            {"file": "Playlists/Boat.json", "mark": begins["Boat"], "title": "Boat", "note": "x", "of": [2, -1, 1], "lost": [["Gone", "Nobody", ""]]},
            {"file": "Playlists/Old.json", "mark": begins["Old"], "title": "Old", "query": "year:..1980", "sort": "-year", "of": [], "lost": []},
        ]
    }  # fmt: skip
    with vault.database:  # what is missing is named, too
        vault.database.execute("UPDATE cx_recording SET missing_since = '2026-01-01T00:00:00Z' WHERE recording_id = 1")  # fmt: skip
    index.write(vault, [1])
    [boat, _old] = read(vault, "playlists")["lists"]
    assert (boat["of"], boat["lost"][1]) == ([2, -1, -2], ["Salt", "", ""])
    assert read(vault, "manifest")["playlists"] != marks


def test_what_was_done_with_a_recording(vault: Vault) -> None:
    marks = [sound for (sound,) in vault.database.execute("SELECT sound_sha256 FROM cx_recording ORDER BY recording_id LIMIT 3")]  # fmt: skip
    with vault.database as database:
        database.execute("DELETE FROM cx_listening")
        database.execute("UPDATE cx_recording SET added_at = '2026-05-01T00:00:00Z'")
        index.write(vault)
        assert read(vault, "manifest")["listening"] == []
        assert not (vault.page / "data" / "listening" / "0.js").exists()
        database.execute("INSERT INTO cx_listening (sound_sha256, plays, last_played_at, stars, added_at) VALUES (?, 5, '2020-01-01T00:01:59Z', 4.5, '2004-02-03T10:00:00Z')", (marks[1],))  # fmt: skip
        database.executemany("INSERT INTO cx_play VALUES (?, ?)", [(marks[1], "2000-01-02T00:00:00.000Z"), (marks[1], "2026-01-01T00:00:00Z"), (marks[2], "2000-01-01T01:00:00Z")])  # fmt: skip
        database.execute("UPDATE cx_recording SET cx_stars = 2 WHERE recording_id IN (1, 2)")
    index.write(vault, [1, 2, 3])
    said = read(vault, "listening/0")
    assert (said["plays"][:3], said["stars"][:3], said["last"][2]) == ([0, 7, 1], [20, 45, 0], 60)
    assert said["before"] == [1, 1440, 1, 10519201] and "heard" not in said
    assert [one for one, _ in read(vault, "manifest")["listening"]] == [0]
    songs = read(vault, "songs/0")
    assert [songs["days"][songs["added"][row]] for row in (0, 1)] == [20260501, 20040203]


def test_where_an_episode_was_left(tmp_path: Path) -> None:
    root = large_vault.build_shows(tmp_path, 20, 2, 4)
    with Vault.open(root) as vault:
        index.write(vault)
        said = read(vault, "listening/0")
        songs = read(vault, "songs/0")
    first, second, third, *others = said["heard"]
    assert second - first == 1440 and third == 0 and not any(others)
    assert said["place"][:4] == [0, 0, 2, 0] and said["left"][2] - second == 1440
    assert songs["n"] == 20 and "plays" not in said


UPDATED = """
import sys
from pathlib import Path
from qaudio.vault import Vault
from qaudio import index

package, root = Path(sys.argv[1]), Path(sys.argv[2])
page = package / "page"  # an update: a script changed, one is new, one is gone, and so is the page itself
(page / "core.js").write_text("the new one")
(page / "new.js").write_text("new")
(page / "query.js").unlink()
(page / "index.html").write_text("the new page{{scripts}}")
(package / "data" / "templates" / "artist.html").write_text("the new template")
with Vault.create(root) as made:
    index.write(made)
"""


def test_updated_while_it_runs_it_writes_its_own_page(tmp_path: Path) -> None:
    """A look-up runs for hours, and qaudio may be updated meanwhile: all of the page is still of one version."""
    package = Path(index.__file__).parent
    copy = shutil.copytree(package, tmp_path / "src" / "qaudio", ignore=shutil.ignore_patterns("__pycache__"))  # fmt: skip
    root = tmp_path / "Music"
    environment = os.environ | {"PYTHONPATH": str(copy.parent)}
    subprocess.run([sys.executable, "-c", UPDATED, copy, root], check=True, env=environment)
    app = root / ".qaudio" / "page" / "app"
    mine = {one.name: one.read_bytes() for one in (package / "page").iterdir() if one.suffix != ".html"}  # fmt: skip
    assert {one.name: one.read_bytes() for one in app.iterdir()} == mine
    page = (root / "index.html").read_text("utf-8")
    assert "the new page" not in page and "app/query.js" in page
    assert "the new template" not in (root / ".qaudio/page/data/manifest.js").read_text("utf-8")
