"""What the served page has kept in the vault: plays, stars, places, playlists, and who or what a tag is. Nothing is kept twice, and nothing
that a person wrote is lost."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import pytest
from made_up_client import Client, serving
from test_playlists import made  # noqa: F401  (a fixture)

from qvideo import index, listening, playlists, tags
from qvideo.changes import Keeper
from qvideo.rebuild import rebuild
from qvideo.vault import Vault

DAY = "2026-03-01T10:00:00.000Z"
LATER = "2026-03-02T10:00:00.000Z"


def copied(root: Path, to: Path) -> Path:
    """The vault under another name, with a page that says so."""
    with Vault.open(shutil.copytree(root, to)) as vault:
        index.write(vault)
    return to


@pytest.fixture
def root(tmp_path: Path, made: dict[str, Path]) -> Path:  # noqa: F811
    return copied(made["entertainment"], tmp_path / "library" / "v")


@pytest.fixture
def home(tmp_path: Path, made: dict[str, Path]) -> Keeper:  # noqa: F811
    return Keeper(copied(made["home"], tmp_path / "h"))


@pytest.fixture
def keeper(root: Path) -> Keeper:
    return Keeper(root)


def do(keeper: Keeper, **asked: Any) -> dict[str, Any]:
    status, said = keeper.do(json.dumps({"mark": index.lists(keeper.root)[0], **asked}).encode())
    assert status == 200, said
    assert not (keeper.root / ".qvideo/page/unfinished").exists()
    with Vault.open(keeper.root) as vault:
        assert index.write(vault) == 0, "the page is as if all of it was written anew"
    return said


def ask(root: Path, sql: str, *values: Any) -> list[Any]:
    with Vault.open(root, read_only=True) as vault:
        return vault.database.execute(sql, values).fetchall()


def mark(root: Path, title: str) -> str:
    [(film,)] = ask(root, "SELECT film_sha256 FROM cx_video WHERE cx_title = ? ORDER BY video_id LIMIT 1", title)  # fmt: skip
    return str(film)[:16]


def listened(root: Path, title: str = "Água") -> tuple[Any, ...]:
    columns = "stars, stars_given_at, place_seconds, place_at"
    [row] = ask(root, f"SELECT {columns} FROM cx_video LEFT JOIN cx_listening USING (film_sha256) WHERE cx_title = ?", title)  # fmt: skip
    return tuple(row)


def there(root: Path, title: str) -> dict[str, Any]:
    [one] = [one for one in index.lists(root)[1] if one["title"] == title]
    return one


def file(root: Path, name: str) -> Any:
    return json.loads((root / "Playlists" / name).read_text("utf-8"))["playlist"]


def as_it_is(root: Path, title: str) -> dict[str, Any]:
    """What the page knows of a playlist, in the way it says so."""
    one = there(root, title)
    ids = dict(ask(root, "SELECT video_id, substr(film_sha256, 1, 16) FROM cx_video"))
    names = ("title", "creator")
    items = [ids[k] if k >= 0 else {name: value for name, value in zip(names, one["lost"][-1 - k]) if value} for k in one["of"]]  # fmt: skip
    return {"file": one["file"], "mark": one["mark"], "title": title, "note": one.get("note", ""), "items": items}  # fmt: skip


# --- plays, stars, places ---


def test_a_play_is_written_down_once(root: Path, keeper: Keeper) -> None:
    water = mark(root, "Água")
    plays = [[water, DAY], [water, LATER], [mark(root, "Only One"), "2025-12-31T23:00:00.000Z"], ["0" * 16, DAY]]  # fmt: skip
    for _ in range(2):  # the answer was lost, and the page says it again
        assert do(keeper, plays=plays) == {"refused": [], "mark": index.lists(root)[0]}
    assert ask(root, "SELECT count(*) FROM cx_play") == [(3,)]
    lines = (root / ".qvideo/plays/2026.jsonl").read_text().splitlines()
    assert [json.loads(one)["played"] for one in lines] == [DAY, LATER]
    assert len((root / ".qvideo/plays/2025.jsonl").read_text().splitlines()) == 1
    assert ask(root, "SELECT plays FROM cx_video_overview WHERE cx_title = 'Água'") == [(2,)]


def test_a_line_that_was_cut_off_does_not_spoil_the_next(root: Path, keeper: Keeper) -> None:
    path = root / ".qvideo/plays/2026.jsonl"
    path.parent.mkdir()
    path.write_text('{"film": "12')
    do(keeper, plays=[[mark(root, "Água"), DAY]])
    assert len(path.read_text().splitlines()) == 2
    rebuild(root)
    assert ask(root, "SELECT played_at FROM cx_play") == [(DAY,)]


def test_stars_the_last_that_were_given_count(root: Path, keeper: Keeper) -> None:
    water = mark(root, "Água")
    do(keeper, stars={water: [LATER, 4.5]})
    do(keeper, stars={water: [DAY, 1]})  # an older one, from a page that was away
    assert listened(root)[:2] == (4.5, LATER)
    with Vault.open(root) as vault:  # another program does not know better
        [(one,)] = vault.database.execute("SELECT video_id FROM cx_video WHERE cx_title = 'Água'")  # fmt: skip
        listening.take(vault, {one: listening.Listening(stars=2)})
    assert listened(root)[0] == 4.5
    do(keeper, stars={water: ["2026-03-03T10:00:00.000Z", 0]})  # taken away: also those a file has
    rebuild(root)
    assert listened(root)[:2] == (0, "2026-03-03T10:00:00.000Z")


def test_a_place_the_last_that_was_said_counts(root: Path, keeper: Keeper) -> None:
    water = mark(root, "Água")
    do(keeper, places={water: [DAY, 61]})
    do(keeper, places={water: ["2026-02-03T10:00:00.000Z", 90]})
    assert listened(root)[2:] == (61, DAY)
    rebuild(root)
    assert listened(root)[2:] == (61, DAY)
    do(keeper, places={water: [LATER, 0]})  # it came to its end
    assert listened(root)[2] is None


def test_only_the_piece_it_is_in_is_written(root: Path, keeper: Keeper) -> None:
    data = root / ".qvideo/page/data"
    do(keeper)
    before = {path: path.stat().st_mtime_ns for path in data.rglob("*.js")}
    do(keeper, plays=[[mark(root, "Água"), DAY]])
    changed = {path.relative_to(data).as_posix() for path in data.rglob("*.js") if before.get(path) != path.stat().st_mtime_ns}  # fmt: skip
    assert changed == {"listening/0.js", "manifest.js"}


# --- playlists ---


def test_a_playlist_is_made_changed_and_removed(root: Path, keeper: Keeper) -> None:
    salt, water, one = (mark(root, title) for title in ("Salt", "Água", "Only One"))
    asked = {"title": "Sunday: 9/10", "note": "For  two", "items": [salt, water]}
    for _ in range(2):
        said = do(keeper, lists=[asked])
    [made] = said.get("lists") or index.lists(root)[1]
    assert (made["title"], made["note"], len(made["of"])) == ("Sunday: 9/10", "For two", 2)
    [path] = (root / "Playlists").iterdir()
    assert path.name == "Sunday - 9-10.json"
    assert [track["title"] for track in file(root, path.name)["track"]] == ["Salt", "Água"]
    now = {**asked, "file": made["file"], "mark": made["mark"], "items": [water, one, salt, water]}
    do(keeper, lists=[now])
    assert [track["title"] for track in file(root, path.name)["track"]] == ["Água", "Only One", "Salt", "Água"]  # fmt: skip
    it = there(root, "Sunday: 9/10")
    do(keeper, gone=[[it["file"], it["mark"]]])
    do(keeper, gone=[[it["file"], it["mark"]]])  # (told again)
    assert not path.exists() and index.lists(root)[1] == []


def test_what_else_a_file_says_stays(root: Path, keeper: Keeper) -> None:
    folder = root / "Playlists"
    folder.mkdir(exist_ok=True)
    tracks = [
        {"title": "Only One", "creator": "Olle Brandt", "annotation": "at the harbour"},
        {"title": "Gone", "creator": "Nobody", "location": "far/away.mp4", "duration": 5000},
        {"title": "Água"},
    ]
    said = {"playlist": {"title": "Mine", "date": "2026-01-01", "annotation": "Two\nlines", "track": tracks}, "more": 1}  # fmt: skip
    (folder / "Mine.json").write_text(json.dumps(said))
    keeper.look()
    asked = as_it_is(root, "Mine")
    asked["items"] = [asked["items"][2], asked["items"][1], asked["items"][0]]
    assert do(keeper, lists=[asked])["refused"] == []
    now = file(root, "Mine.json")
    assert (now["date"], now["annotation"]) == ("2026-01-01", "Two\nlines")
    assert [track["title"] for track in now["track"]] == ["Água", "Gone", "Only One"]
    assert (now["track"][1], now["track"][2]["annotation"]) == (tracks[1], "at the harbour")
    assert json.loads((folder / "Mine.json").read_text())["more"] == 1


def test_another_title_is_another_name(root: Path, keeper: Keeper) -> None:
    salt = mark(root, "Salt")
    do(keeper, lists=[{"title": "One", "items": [salt]}, {"title": "Two", "items": [salt]}])
    (root / "Playlists/One.json").rename(root / "Playlists/by hand.json")
    keeper.look()
    for old, new in (("One", "First"), ("Two", "Second")):
        do(keeper, lists=[{**as_it_is(root, old), "title": new}])
    assert sorted(path.name for path in (root / "Playlists").iterdir()) == ["Second.json", "by hand.json"]  # fmt: skip
    assert file(root, "by hand.json")["title"] == "First"
    assert [one["title"] for one in index.lists(root)[1]] == ["First", "Second"]


def test_a_query_is_kept_as_one(root: Path, keeper: Keeper) -> None:
    do(keeper, lists=[{"title": "Fog", "query": "genre:Fog", "sort": "-title"}])
    assert file(root, "Fog.json") == {
        "title": "Fog",
        "extension": {playlists.APP: [{"query": "genre:Fog", "sort": "-title"}]},
    }
    it = there(root, "Fog")
    assert (it["query"], it["sort"]) == ("genre:Fog", "-title")
    do(keeper, lists=[{"title": "Fog", "query": "genre:Fog", "sort": "-title", "note": "All of it", "file": it["file"], "mark": it["mark"]}])  # fmt: skip
    assert there(root, "Fog")["note"] == "All of it"


def test_a_file_that_somebody_changed_meanwhile_is_not_lost(root: Path, keeper: Keeper) -> None:
    salt, water = mark(root, "Salt"), mark(root, "Água")
    do(keeper, lists=[{"title": "Mine", "items": [salt]}])
    before = as_it_is(root, "Mine")
    path = root / "Playlists/Mine.json"
    path.write_text(json.dumps({"playlist": {"title": "Mine", "track": [{"title": "Only One"}]}}))
    said = do(keeper, lists=[{**before, "items": [salt, water]}], gone=[[before["file"], before["mark"]]])  # fmt: skip
    assert [one["why"].count("changed in its file") for one in said["refused"]] == [1, 1]
    assert [track["title"] for track in file(root, "Mine.json")["track"]] == ["Only One"]
    assert len(there(root, "Mine")["of"]) == 1
    path.unlink()
    said = do(keeper, lists=[{**before, "items": [water]}])
    assert "not in the folder Playlists" in said["refused"][0]["why"]


def test_what_somebody_put_there_is_found(root: Path, keeper: Keeper) -> None:
    (root / "Playlists").mkdir(exist_ok=True)
    (root / "Playlists/New.json").write_text('{"playlist": {"title": "New", "track": [{"title": "Only One"}]}}')  # fmt: skip
    said = do(keeper)
    assert [(one["title"], len(one["of"])) for one in said["lists"]] == [("New", 1)]
    assert "lists" not in do(keeper)
    (root / "Playlists/New.json").unlink()
    assert do(keeper)["lists"] == []


def test_only_playlists_are_ever_written(root: Path, keeper: Keeper) -> None:
    secret = root / "secret.json"
    secret.write_text('{"playlist": {"track": []}}')
    for path in ("secret.json", "../x.json", "Playlists/../secret.json", ".qvideo/vault.yaml", str(secret)):  # fmt: skip
        said = do(keeper, lists=[{"title": "x", "file": path, "mark": "0" * 16, "items": []}], gone=[[path, "0" * 16]])  # fmt: skip
        assert len(said["refused"]) == 1  # (what is not known is gone already)
    assert secret.read_text() == '{"playlist": {"track": []}}'
    do(keeper, lists=[{"title": "../../out", "items": []}])
    assert [path.name for path in (root / "Playlists").iterdir()] == ["_.-..-out.json"]


# --- who or what a tag is ---


def told(root: Path) -> dict[str, tuple[str | None, int]]:
    """What each tag is, and of how many videos."""
    said = ask(root, "SELECT tag, kind, count(video_id) FROM cx_tag LEFT JOIN cx_video_tag USING (tag_id) GROUP BY tag_id")  # fmt: skip
    return {tag: (kind, many) for tag, kind, many in said}


def test_a_tag_is_answered_and_the_page_has_it(home: Keeper) -> None:
    root = home.root
    assert told(root) == {"Ana Cruz": (None, 2), "Teo Cruz": (None, 1)}
    for _ in range(2):
        assert do(home, tags=[["Ana Cruz", "people", None]])["refused"] == []
    assert told(root) == {"Ana Cruz": ("person", 2), "Teo Cruz": (None, 1)}
    assert "Ana Cruz:" in (root / ".qvideo" / tags.FILE).read_text("utf-8")
    # The same as another; then something else; then nothing at all: the last that was said counts.
    do(home, tags=[["Teo Cruz", "people", "ana cruz"]])
    assert told(root) == {"Ana Cruz": ("person", 3)}
    rebuild(root)
    assert told(root) == {"Ana Cruz": ("person", 3)}
    do(home, tags=[["Ana Cruz", "none", None]])
    assert not [one for one in told(root).items() if one[1][0] != "none"]


def test_answers_that_cannot_be_kept(root: Path, keeper: Keeper, home: Keeper) -> None:
    [no] = do(home, tags=[["Ana Cruz", "people", "Nobody"], ["Teo Cruz", "subjects", None]])["refused"]  # fmt: skip
    assert no == {"title": "Ana Cruz", "why": "Nobody and nothing here is called Nobody."}
    assert told(home.root)["Teo Cruz"] == ("subject", 1)
    file = home.root / ".qvideo" / tags.FILE
    file.write_text("persons: [Ana]")  # by hand, and wrong
    [no] = do(home, tags=[["Ana Cruz", "people", None]])["refused"]
    assert "only `people`" in no["why"] and file.read_text() == "persons: [Ana]"
    [no] = do(keeper, tags=[["Ana Reis", "people", None]])["refused"]
    assert no["why"] == "The videos of this vault have no tags."


# --- what is not done ---


@pytest.mark.parametrize(
    "asked",
    [
        [], 1, None, {"plays": 1}, {"plays": [["a" * 16]]}, {"plays": [["A" * 16, DAY]]}, {"plays": [["a" * 16, "yesterday"]]},
        {"plays": [["a" * 16, "2999-01-01T00:00:00.000Z"]]}, {"plays": [["a" * 16, "2026-02-30T00:00:00.000Z"]]}, {"stars": {"a" * 16: [DAY, 6]}},
        {"stars": {"a" * 16: [DAY, 4.2]}}, {"stars": {"a" * 16: [DAY, True]}}, {"stars": {"%": [DAY, 1]}}, {"places": {"a" * 16: [DAY, -1]}},
        {"places": {"a" * 16: [DAY]}}, {"tags": [["Ana", "people"]]}, {"tags": [["Ana", "friends", None]]}, {"tags": [[" ", "people", None]]},
        {"tags": [["Ana", "none", "Rui"]]}, {"open": 1}, {"open": "a" * 16, "more": 1}, {"picture": {}}, {"lists": [{"title": " "}]}, {"lists": [{"title": "x", "items": [1]}]}, {"lists": [{"title": "x", "file": "x"}]},
        {"lists": [{"title": "x\0"}]}, {"lists": [{"title": "x", "items": [{"title": "y", "location": "z"}]}]}, {"lists": [{"title": "\ud800"}]}, {"gone": ["x"]},
        {"mark": 1},
    ],
)  # fmt: skip
def test_what_makes_no_sense_changes_nothing(keeper: Keeper, asked: Any) -> None:
    status, said = keeper.do(json.dumps(asked).encode())
    assert (status, list(said)) == (400, ["wrong"])
    assert keeper.do(b"{")[0] == keeper.do(b"[" * 100_000)[0] == 400


def test_while_an_import_runs_it_says_so(root: Path, keeper: Keeper) -> None:
    body = json.dumps({"plays": [[mark(root, "Água"), DAY]]}).encode()
    with Vault.open(root):
        assert keeper.do(body)[0] == 503
        keeper.look()  # (the page is given all the same)
    assert keeper.do(body)[0] == 200


def test_a_change_that_is_cut_off_is_made_good(root: Path, keeper: Keeper, monkeypatch: pytest.MonkeyPatch) -> None:  # fmt: skip
    do(keeper)

    def broken(*_: Any) -> None:
        raise OSError("no space left")

    monkeypatch.setattr(index, "_touch", broken)
    body = json.dumps({"plays": [[mark(root, "Água"), DAY]]}).encode()
    assert keeper.do(body)[0] == 500
    monkeypatch.undo()
    do(keeper)
    do(keeper, plays=[[mark(root, "Only One"), DAY]])
    assert ask(root, "SELECT count(*) FROM cx_play") == [
        (2,)
    ]  # and the page has both, as `do` sees


# --- asked by the page ---


def change(client: Client, asked: Any, at: str = "", **headers: str) -> int:
    said = {"Origin": f"http://{client.host}", "Content_Type": "application/json", "Sec_Fetch_Site": "same-origin"} | headers  # fmt: skip
    body = asked if isinstance(asked, bytes) else json.dumps(asked).encode()
    return client.status(f"/{at}.qvideo/changes", method="POST", body=body, **{name: value for name, value in said.items() if value})  # fmt: skip


def test_only_the_player_itself_changes_anything(root: Path) -> None:
    asked = {"plays": [[mark(root, "Água"), DAY]]}
    with serving(root) as client:
        for wrong, status in [
            ({"Origin": ""}, 403), ({"Origin": "null"}, 403), ({"Origin": "http://example.com"}, 403), ({"Origin": f"http://localhost:{client.port}"}, 403),
            ({"Origin": f"https://{client.host}"}, 403), ({"Host": "example.com", "Origin": "http://example.com"}, 403),
            ({"Sec_Fetch_Site": "cross-site"}, 403), ({"Sec_Fetch_Site": "same-site"}, 403), ({"Content_Type": "text/plain"}, 415),
            ({"Content_Type": ""}, 415), ({"Content_Length": "x"}, 411), ({"Content_Length": str(1 << 40)}, 413),
        ]:  # fmt: skip
            assert change(client, asked, **wrong) == status, wrong
        assert change(client, b"{") == 400
        for at in ("Playlists/", "x/", "../"):
            assert change(client, asked, at=at) == 404
        assert ask(root, "SELECT count(*) FROM cx_play") == [(0,)]
        assert change(client, asked) == 200
    with serving(root, read_only=True) as client:
        assert change(client, asked) == 403
    assert ask(root, "SELECT count(*) FROM cx_play") == [(1,)]


def test_each_vault_of_a_library_keeps_its_own(root: Path) -> None:
    with Vault.create(root.parent / "Other & more") as vault:
        index.write(vault)
    asked = {"plays": [[mark(root, "Água"), DAY]], "lists": [{"title": "Mine", "items": []}]}
    with serving(root.parent) as client:
        assert change(client, asked) == 404
        assert change(client, asked, at="Other%20%26%20more/") == 200
        assert change(client, {}, at="v/") == 200
        assert client.status("/") == 200
    assert (root.parent / "Other & more/Playlists/Mine.json").exists()
    assert not (root / "Playlists/Mine.json").exists()


def test_a_page_that_is_given_has_the_playlists_that_are_there(root: Path) -> None:
    (root / "Playlists").mkdir(exist_ok=True)
    with serving(root) as client:
        client.status("/")
        (root / "Playlists/New.json").write_text('{"playlist": {"title": "New", "track": []}}')
        client.status("/")
        assert "New" in client.ask("/.qvideo/page/data/playlists.js")[2].decode()
    (root / "Playlists/New.json").unlink()
    with serving(root, read_only=True) as client:
        client.status("/")
        assert "New" in client.ask("/.qvideo/page/data/playlists.js")[2].decode()
