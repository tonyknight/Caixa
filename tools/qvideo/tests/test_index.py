"""The page's data files: what is in them, and that only what changed is written."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterator

import large_vault
import pytest

from qvideo import index, pages
from qvideo.vault import Vault


def read(vault: Vault, name: str) -> Any:
    text = (vault.page / "data" / f"{name}.js").read_text("utf-8")
    assert text.startswith("qvideo.take(") and text.endswith(");\n")
    return json.loads(text[len("qvideo.take(") : -3])


def unrun(runs: list[int]) -> list[int]:
    return [first + k for first, many in zip(runs[::2], runs[1::2]) for k in range(many)]


@pytest.fixture
def music(tmp_path: Path) -> Iterator[Vault]:
    with Vault.open(large_vault.build(tmp_path, "music", 300, 1)) as opened:
        yield opened


@pytest.fixture
def home(tmp_path: Path) -> Iterator[Vault]:
    with Vault.open(large_vault.build(tmp_path, "home", 200, 1)) as opened:
        yield opened


def written(vault: Vault) -> set[str]:
    return {path.relative_to(vault.root).as_posix() for path in (vault.page / "data").rglob("*.js")}


def test_what_the_page_gets_of_music_videos(music: Vault) -> None:
    index.write(music)
    manifest, names, videos = (read(music, one) for one in ("manifest", "names", "videos/0"))
    assert manifest["count"] == videos["n"] == 300
    assert manifest["words"]["centre"] == ["artist", "artists"]
    ids, name_of = unrun(videos["ids"]), dict(zip(unrun(names["ids"]), names["name"].split("\n")))
    titles, files, at = videos["title"].split("\n"), videos["file"].split("\n"), 0
    for row, one in enumerate(ids):
        path, film, title, date, genre = music.database.execute(
            "SELECT file_path, film_sha256, cx_title, cx_date, (SELECT genre FROM cx_video_genre JOIN cx_genre USING (genre_id) WHERE video_id = v.video_id)"
            " FROM cx_video v WHERE video_id = ?",
            (one,),
        ).fetchone()
        assert titles[row] == title
        assert (
            videos["folders"][videos["folder"][row]] + "/" + files[row].replace("\t", title) == path
        )
        assert videos["mark"][row * 16 : row * 16 + 16] == film[:16]
        assert videos["date"][row] == (int(date) * 10000 if date else 0)
        assert videos["genres"][videos["genre"][row]] == ([genre] if genre else [])
        assert videos["pictures"][row] == 11  # its still, and ten in its strip
        parts = videos["who"][at : at + videos["parts"][row]]
        at += len(parts)
        spelled = [name for (name,) in music.database.execute("SELECT spelling FROM cx_credit WHERE video_id = ? ORDER BY role, position", (one,))]  # fmt: skip
        assert [name_of[part // 2] for part in parts] == spelled and parts[0] % 2 == 0
    assert sum(names["videos"]) == 300 and videos["plays"] == "2" * 300
    assert set(map(int, names["stands"])) == set(name_of)


def test_a_sound_that_some_browsers_leave_out_is_marked(music: Vault) -> None:
    kinds = [("some", "ac3", "3"), ("some", "aac", "1"), ("some", None, "1"), ("yes", "mp3", "2"), ("no", "ac3", "0")]  # fmt: skip
    with music.database as database:
        for one, (plays, sound, _) in enumerate(kinds, 1):
            database.execute("UPDATE cx_video SET plays = ?, sound_kind = ? WHERE video_id = ?", (plays, sound, one))  # fmt: skip
    index.write(music)
    videos = read(music, "videos/0")
    said = dict(zip(unrun(videos["ids"]), videos["plays"]))
    assert [said[one] for one in range(1, 6)] == [mark for *_, mark in kinds]


def test_what_the_page_gets_of_home_videos(home: Vault) -> None:
    with home.database as database:
        database.execute("UPDATE cx_video SET cx_note = 'copy', cx_caption = 'By the quay', still = NULL, cx_time = '18:30' WHERE video_id = 5")  # fmt: skip
        database.execute("INSERT INTO cx_value_source VALUES (5, 'cx_date', 'file name')")
        database.execute("INSERT INTO cx_value_conflict VALUES (5, 'cx_date', 'QuickTime:CreateDate', '2019-01-01')")  # fmt: skip
    index.write(home)
    manifest, tags, videos = (read(home, one) for one in ("manifest", "tags", "videos/0"))
    assert (manifest["centre"], manifest["purpose"]) == ("day", "home")
    assert sum(many for _, many, _ in manifest["years"]) == 200
    assert all(1 <= len(stills) <= 4 for _, _, stills in manifest["years"])
    tag_of, at = dict(zip(unrun(tags["ids"]), tags["tag"].split("\n"))), 0
    for one, many in zip(unrun(videos["ids"]), videos["tags"]):
        said = [tag for (tag,) in home.database.execute("SELECT spelling FROM cx_video_tag WHERE video_id = ? ORDER BY position", (one,))]  # fmt: skip
        assert [tag_of[tag] for tag in videos["tagged"][at : at + many]] == said
        at += many
    kinds = dict(home.database.execute("SELECT tag, kind FROM cx_tag"))
    assert [index.KINDS[int(kind)] for kind in tags["kind"]] == [kinds[tag] for tag in tags["tag"].split("\n")]  # fmt: skip
    assert (videos["time"][4], videos["notes"], videos["pictures"][4]) == (18 * 3600 + 30 * 60, [4, "copy"], 0)  # fmt: skip
    assert videos["text"].split("\n")[4].endswith("  copy  by the quay")
    said = read(home, "details/0")["5"]
    assert (said["cx_caption"], said["sources"]) == ("By the quay", {"cx_date": "file name"})
    assert said["conflicts"] == [["cx_date", "QuickTime:CreateDate", "2019-01-01"]]


def test_only_what_changed_is_written(music: Vault) -> None:
    first = index.write(music)
    assert first > 5 and index.write(music) == 0
    music.database.execute("UPDATE cx_video SET cx_title = 'Another' WHERE video_id = 150")
    before = {path: path.stat().st_mtime_ns for path in music.root.rglob("*.js")}
    index.write(music, [150])
    changed = {path.name for path in music.root.rglob("*.js") if before.get(path) != path.stat().st_mtime_ns}  # fmt: skip
    # (the piece of videos; its details do not say the title)
    assert changed == {"0.js", "manifest.js"}
    assert "Another" in read(music, "videos/0")["title"].split("\n")


def test_what_is_missing_is_not_shown(music: Vault) -> None:
    index.write(music)
    there = written(music)
    music.database.execute("UPDATE cx_video SET missing_since = 'x' WHERE video_id >= 200")
    index.write(music, range(200, 301))
    assert read(music, "manifest")["count"] == 199
    assert there - written(music) == {f".qvideo/page/data/details/{one}.js" for one in (2, 3)}


def test_the_files_follow_when_a_change_was_cut_off(music: Vault) -> None:
    index.write(music)
    with pytest.raises(KeyboardInterrupt), index.keeping(music) as changes:
        music.database.execute("UPDATE cx_video SET cx_title = 'Noted' WHERE video_id = 7")
        changes.videos.add(7)
        raise KeyboardInterrupt
    assert "Noted" in read(music, "videos/0")["title"]
    (music.page / "unfinished").touch()  # as a power cut leaves it
    music.database.execute("UPDATE cx_video SET cx_title = 'Unnoted' WHERE video_id = 8")
    with index.keeping(music) as changes:
        assert changes.whole
    assert "Unnoted" in read(music, "videos/0")["title"]


def test_what_was_done_with_a_video(music: Vault) -> None:
    marks = [film for (film,) in music.database.execute("SELECT film_sha256 FROM cx_video ORDER BY video_id LIMIT 3")]  # fmt: skip
    with music.database as database:
        database.execute("DELETE FROM cx_listening")
        index.write(music)
        assert read(music, "manifest")["listening"] == []
        database.execute("INSERT INTO cx_listening VALUES (?, '2009-02-03T00:00:00Z', 7, '2010-01-01T00:00:00Z', 4.5, NULL, 61.5, '2011-01-01T00:00:00Z')", (marks[0],))  # fmt: skip
        database.execute("INSERT INTO cx_play VALUES (?, '2000-01-01T00:02:30Z')", (marks[2],))
    index.write(music, [1, 3])
    done = read(music, "listening/0")
    assert [done[name][:3] for name in ("plays", "stars", "place")] == [[7, 0, 1], [45, 0, 0], [61, 0, 0]]  # fmt: skip
    assert done["last"][:3] == [10 * 525600 + 3 * 1440, 0, 2]
    videos = read(music, "videos/0")
    assert videos["days"][videos["added"][0]] == 20090203
    assert [number for number, _ in read(music, "manifest")["listening"]] == [0]


def test_the_page_says_what_the_folder_is_without_scripts(music: Vault, home: Vault) -> None:
    for vault, said in ((music, "A folder for each artist"), (home, "A folder for each year")):
        index.write(vault)
        text = (vault.root / "index.html").read_text("utf-8")
        assert "{{" not in text and "00 videos" in text and said in text
        note = (vault.folder / "README.txt").read_text("utf-8")
        assert note.startswith(f"{vault.name}\n") and "{{" not in note


def test_someones_own_page_keeps_its_name(home: Vault) -> None:
    (home.root / "index.html").write_text("<p>mine", encoding="utf-8")
    index.write(home)
    assert (home.root / "index.html").read_text("utf-8") == "<p>mine"
    assert pages.page(home.root) == home.root / "qvideo.html"
