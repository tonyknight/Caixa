"""qfoto as another program uses it: only through `qfoto.commands`."""

from __future__ import annotations

import ast
import inspect
import json
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import urllib.request
from pathlib import Path
from typing import Any

import pytest
from photo_family import Family

from qfoto import commands
from qfoto.commands import Back, Busy, Person, QfotoError
from qfoto.library import Library

HERE = Path(__file__).resolve().parent
PROGRAM = HERE / "another_program.py"


@pytest.fixture(scope="module")
def whole(tmp_path_factory: pytest.TempPathFactory, family: Family) -> Path:
    root = tmp_path_factory.mktemp("commands") / "photos"
    assert not commands.take_in(root, family.folder, time_zone="Europe/Lisbon").of("failed")
    return root


@pytest.fixture
def root(whole: Path, tmp_path: Path) -> Path:
    return shutil.copytree(whole, tmp_path / "photos", copy_function=shutil.copy2)


def test_the_program_uses_nothing_else() -> None:
    names = set()
    for node in ast.walk(ast.parse(PROGRAM.read_text("utf-8"))):
        if isinstance(node, ast.ImportFrom) and (node.module or "").startswith("qfoto"):
            names |= {f"{node.module}.{one.name}" for one in node.names}
        elif isinstance(node, ast.Import):
            names |= {one.name for one in node.names if one.name.startswith("qfoto")}
        elif isinstance(node, ast.Attribute) and getattr(node.value, "id", "") == "commands":
            assert node.attr in commands.__all__
    assert names == {"qfoto.commands"}


def test_a_program_that_builds_on_qfoto(tmp_path: Path, family: Family) -> None:
    box = tmp_path / "box"
    box.mkdir()
    ran = subprocess.run(
        [sys.executable, PROGRAM, family.folder, box],
        capture_output=True,
        text=True,
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
    )
    assert ran.returncode == 0, ran.stderr
    assert ran.stderr == ""
    said = json.loads(ran.stdout)  # so qfoto itself has printed nothing
    assert said["taken"] > 40 and said["failed"] == 0 and said["changed"] == 0
    assert said["progress"][0] == said["progress"][1]
    assert "Ana Maria Silva" in said["people"] and "Ana Silva" not in said["people"]
    # Every link and picture of its pages is there.
    pages = [box / "index.html", *(box / "people").glob("*.html")]
    assert len(pages) == 1 + len(said["people"])
    marks = set()
    for page in pages:
        for link in re.findall(r'(?:href|src)="([^"]+)"', page.read_text("utf-8")):
            path, _, rest = link.partition("#")
            assert (page.parent / urllib.request.unquote(path)).is_file(), link
            marks |= set(re.findall(r"^photo=(.+)", rest))
    with Library.open(box / "photos", read_only=True) as library:
        ask = "SELECT substr(original_sha256, 1, 16) FROM cx_photo"
        assert marks and marks <= {mark for (mark,) in library.database.execute(ask)}


def test_nothing_is_made_without_exiftool(
    tmp_path: Path, family: Family, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PATH", "")
    monkeypatch.setattr("qfoto.exiftool.PLACES", ())
    with pytest.raises(QfotoError, match="exiftool"):
        commands.take_in(tmp_path / "photos", family.folder)
    with pytest.raises(QfotoError, match="exiftool"):
        commands.scan(tmp_path)
    assert os.listdir(tmp_path) == []


def test_what_a_library_holds(root: Path, family: Family) -> None:
    about = commands.about(root)
    dates = [one.taken for one in commands.take_in(root, family.folder, dry_run=True).outcomes]
    with Library.open(root) as library:
        ask = (
            "SELECT iif(clip_of IS NULL, media_kind, 'clip'), count(*), sum(cx_date_taken IS NULL)"
            " FROM cx_photo GROUP BY 1"
        )
        held = {kind: (count, undated) for kind, count, undated in library.database.execute(ask)}
        ask = "SELECT file_path FROM cx_photo WHERE clip_of IS NULL"
        shown = [one for (one,) in library.database.execute(ask)]
        library.database.execute(
            "INSERT INTO cx_album (album_kind, album_name, created_at) VALUES ('album', 'Best', '2026-01-01T00:00:00Z')"
        )
        library.database.execute(
            "INSERT INTO cx_smart_album (album_name, query, created_at) VALUES ('Ana', 'person:Ana', '2026-01-01T00:00:00Z')"
        )
        library.database.commit()
    assert (about.photos, about.videos) == (held["photo"][0], held["video"][0])
    assert about.clips == held["clip"][0] == 1
    assert about.undated == held["photo"][1] + held["video"][1] > 0
    assert about.first and about.last and about.first < about.last
    assert re.fullmatch(r"\d{4}(-\d\d(-\d\d)?)?", about.first)
    assert about.people == len(commands.people(root)) and about.street_maps is True
    assert (about.albums, about.smart_albums) == (0, 0) and about.page == "index.html"
    assert about.bytes == sum((root / one).stat().st_size for one in shown)
    assert sum(about.months.values()) == about.photos + about.videos - about.undated
    assert min(about.months) == about.first[:7] and max(about.months) == about.last[:7]
    after = commands.about(root)
    assert (after.albums, after.smart_albums) == (1, 1)
    assert dates and set(dates) == {""}  # duplicates, all of them: their photos say it


def test_a_dry_run_says_when_each_photo_was_taken(tmp_path: Path, family: Family) -> None:
    new = commands.take_in(tmp_path / "none yet", family.folder, dry_run=True, time_zone="UTC").of(
        "transferred"
    )
    assert any(one.taken == "" for one in new) and "2023-07-04T18:30:05" in {
        one.taken[:19] for one in new
    }
    assert all(one.destination.startswith("Undated/") == (one.taken == "") for one in new)


def test_another_program_serves_the_gallery(root: Path, tmp_path: Path) -> None:
    assert commands.gallery_page(tmp_path, "http://127.0.0.1:1/") is None
    page = commands.gallery_page(root, "http://127.0.0.1:1234/box/Photos/", "/box/changes")
    assert page is not None and page.file == "index.html"
    assert b'<meta name="qfoto-changes" content="/box/changes">' in page.body
    assert b"qfoto-served" not in page.body  # links out of the Master Folder lead somewhere there
    policy = dict(part.strip().split(" ", 1) for part in page.policy.split(";"))
    here = "http://127.0.0.1:1234/box/Photos/.qfoto"
    assert policy["script-src"].split() == [f"{here}/gallery/", f"{here}/map-cache/"]
    assert policy["default-src"] == "'none'" and "unsafe" not in page.policy
    still = commands.gallery_page(root, "http://127.0.0.1:1234/box/Photos/")
    assert still is not None and still.body == (root / "index.html").read_bytes()

    def ask(**asked: object) -> tuple[int, dict[str, Any]]:
        return commands.change_albums(root, json.dumps(asked).encode())

    before = commands.about(root)
    status, said = ask(do="make", kind="smart", name="From Caixa", query="date:2019")
    assert status == 200 and said["made"][0] == "smart"
    assert commands.about(root).smart_albums == before.smart_albums + 1
    assert ask(do="make", kind="smart", name="From Caixa", query="date:2019")[0] == 409
    assert ask(do="burn")[0] == 400 and commands.change_albums(root, b"no JSON")[0] == 400
    assert ask(do="remove", one=said["made"])[0] == 200
    with Library.open(root):
        status, said = ask(do="make", kind="album", name="Another")
        assert status == 409 and "Another qfoto" in said["wrong"]
    assert commands.about(root) == before


def test_who_is_in_the_photos(root: Path) -> None:
    before = {one.name: one for one in commands.people(root)}
    ana = before["Ana Silva"]
    assert ana.names == ("Ana Silva",) and ana.link is None
    assert ana.tags[0] == "People|Family|Ana Silva"  # (the one on most of her photos)
    assert all(tag.split("|")[-1].casefold() == "ana silva" and "|" in tag for tag in ana.tags)
    assert ana.photos == max(one.photos for one in before.values())
    assert 0 < len(ana.faces) <= 12
    (whole,) = [one for one in commands.people(root, faces=None) if one.name == ana.name]
    assert whole.faces[:12] == ana.faces and len(
        {(face.mark, face.name) for face in whole.faces}
    ) >= len(ana.faces)
    (one,) = [one for one in commands.people(root, faces=1) if one.name == ana.name]
    assert one.faces == ana.faces[:1]
    assert all(
        face.photo.endswith(f"#photo={face.mark}") and face.name in ana.names for face in ana.faces
    )
    assert [face.pixels for face in ana.faces] == sorted(
        (face.pixels for face in ana.faces), reverse=True
    )
    assert all((root / face.file).is_file() for face in ana.faces)
    assert ana.gallery == "index.html#q=person:%22Ana+Silva%22"
    other = next(name for name in before if name != "Ana Silva")
    theirs = commands.photos_of(root, "ana  SILVA")
    assert len(theirs) == ana.photos
    dates = [photo.taken for photo in theirs if photo.taken]
    assert dates == sorted(dates) and [p.taken for p in theirs][: len(dates)] == dates
    for photo in theirs:
        assert (root / photo.path).is_file()
        assert photo.thumbnail and (root / photo.thumbnail).is_file()
        assert (
            photo.small
            and (root / photo.small).stat().st_size < (root / photo.thumbnail).stat().st_size + 1
        )
        assert photo.link == f"index.html#photo={photo.fingerprint[:16]}"
    # Two names that are one person have the photos of both, each once.
    assert commands.read_people(root) == ((), None)
    commands.write_people(root, [Person("Ana Maria", ("Ana Silva", other), "../ana.html")])
    assert commands.read_people(root) == (
        (Person("Ana Maria", ("Ana Silva", other), "../ana.html"),),
        None,
    )
    after = {one.name: one for one in commands.people(root)}
    both = after["Ana Maria"]
    assert len(after) == len(before) - 1
    assert set(both.names) == {"Ana Silva", other} and both.link == "../ana.html"
    assert set(both.tags) == {*ana.tags, *before[other].tags}
    paths = {photo.path for name in both.names for photo in commands.photos_of(root, name)}
    assert both.photos == len(paths) == len(commands.photos_of(root, "Ana Maria"))
    assert commands.photos_of(root, "Nobody") == []


def test_the_days_someone_is_in_the_photos(root: Path) -> None:
    commands.write_people(root, [Person("Ana Maria", ("Ana Silva", "Rosa"))])
    everyone = {one.name: one for one in commands.appearances(root)}
    assert set(everyone) == {one.name for one in commands.people(root)}
    ana = everyone["Ana Maria"]
    theirs = commands.photos_of(root, "Ana Maria")
    assert set(ana.names) == {"Ana Silva", "Rosa"}
    # As many photos and videos as there are, each day once, the first one first and the undated last.
    assert sum(day.photos + day.videos for day in ana.days) == len(theirs)
    dates = [day.date for day in ana.days]
    assert dates == sorted(
        {(photo.taken or "")[:10] for photo in theirs}, key=lambda day: (not day, day)
    )
    dated = [photo for photo in theirs if photo.taken]
    assert {photo.path for photo in ana.latest} <= {photo.path for photo in dated}
    assert [p.taken for p in ana.latest] == sorted((p.taken or "" for p in dated), reverse=True)[
        :12
    ]
    assert ana.gallery == "index.html#q=person:%22Ana+Maria%22"
    assert ana.days[0].gallery == f"{ana.gallery}+date:{dates[0]}"
    assert [d.gallery for d in ana.days if not d.date] in ([], [f"{ana.gallery}+missing:date"])
    assert [
        len(one.latest) for one in commands.appearances(root, latest=1) if one.name == "Ana Maria"
    ] == [1]
    assert not any(one.latest for one in commands.appearances(root, latest=0))


def test_long_work_tells_how_far_it_is_and_stops_when_asked(
    tmp_path: Path, family: Family, unhurried: None
) -> None:
    root = tmp_path / "photos"
    told: list[tuple[int, int, str]] = []
    caller = threading.current_thread()

    def progress(done: int, total: int, name: str) -> None:
        assert threading.current_thread() is caller
        told.append((done, total, name))

    result = commands.take_in(
        root,
        family.folder,
        workers=2,
        progress=progress,
        cancelled=lambda: bool(told),
        time_zone="UTC",
    )
    assert result.stopped and result.of("transferred") and told[-1][0] < told[-1][1]
    result = commands.take_in(root, family.folder, progress=progress)
    assert not result.stopped and told[-1][0] == told[-1][1]
    many = len(list(root.rglob("*.jpg")))
    told.clear()
    os.remove(root / ".qfoto/data/qfoto.db")
    report = commands.rebuild(root, workers=2, progress=progress, cancelled=lambda: bool(told))
    assert report.stopped and not (root / ".qfoto/data/qfoto.db").exists()
    assert not commands.rebuild(root, progress=progress).stopped
    assert many == len(list(root.rglob("*.jpg"))) and commands.scan(root).added == []


def test_a_dry_run_and_a_move(tmp_path: Path, family: Family) -> None:
    source, root = tmp_path / "source", tmp_path / "photos"
    shutil.copytree(family.folder / "Camera", source)
    result = commands.take_in(root, source, dry_run=True, month_language="pt")
    assert result.dry_run and result.of("transferred") and not root.exists()
    assert commands.take_in(root, source, move=True, month_language="pt").of("transferred")
    assert not list(source.glob("*.JPG")) and list(root.glob("2*/* - [a-z]*o"))
    # The library has its settings now: these do not change it.
    assert commands.take_in(root, source, dry_run=True, month_language="de") is not None
    assert not commands.take_in(root, source, month_language="de").of("failed")


def test_a_folder_of_photos_gets_a_library_where_they_are(tmp_path: Path, family: Family) -> None:
    folder = tmp_path / "2019" / "7 - Juli"
    folder.mkdir(parents=True)
    shutil.copy2(family["Camera/IMG_0001.JPG"], folder / "one.jpg")
    report = commands.scan(tmp_path, time_zone="UTC")
    assert report.added == ["2019/7 - Juli/one.jpg"]
    with Library.open(tmp_path, read_only=True) as library:
        assert library.config.month_language == "de" and library.config.time_zone == "UTC"


def test_what_is_the_persons_to_put_right_is_said_in_a_sentence(tmp_path: Path, root: Path) -> None:
    for wrong in (
        lambda: commands.scan(tmp_path / "nowhere"),
        lambda: commands.people(tmp_path / "nowhere"),
        lambda: commands.rebuild(tmp_path / "nowhere"),
        lambda: commands.scan(tmp_path, month_language="xx"),
        lambda: commands.scan(tmp_path, no_such_setting=True),
        lambda: commands.write_people(root, [Person("Ana", (), "javascript:alert(1)")]),
        lambda: commands.write_people(root, [], Back("", "../index.html")),
    ):
        with pytest.raises(QfotoError) as said:
            wrong()
        assert str(said.value)
    assert not (tmp_path / ".qfoto").exists()  # nothing was begun
    with Library.open(root):
        with pytest.raises(Busy):
            commands.scan(root)
        assert commands.people(root)  # looking needs no turn


def test_the_gallery_served(root: Path) -> None:
    with commands.Server(root, port=0, read_only=True) as server:
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        with urllib.request.urlopen(server.address) as answer:
            assert b'content="qfoto"' in answer.read()
        server.shutdown()
        thread.join()


def test_every_call_is_written_down() -> None:
    text = (HERE.parent / "docs/Using qfoto from another program.md").read_text("utf-8")
    for name in commands.__all__:
        assert re.search(rf"`[^`]*\b{name}\b", text), name
        thing = getattr(commands, name)
        if inspect.isfunction(thing):
            for parameter in inspect.signature(thing).parameters:
                assert re.search(rf"\b{parameter}\b", text), f"{name}: {parameter}"
