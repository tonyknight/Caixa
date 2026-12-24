"""Street maps of where the photos were taken (D29)."""

from __future__ import annotations

import json
import shutil
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import made_map
import pytest
from photo_family import Family

from qfoto import commands, intake, pmtiles, streets
from qfoto.cli import main
from qfoto.errors import QfotoError
from qfoto.library import Library


@pytest.fixture
def root(family: Family, tmp_path: Path) -> Path:
    root = tmp_path / "library"
    with Library.create(root, time_zone="UTC") as library:
        intake.take_in(library, family.folder, workers=2)
    return root


def places(root: Path) -> set[pmtiles.Place]:
    with Library.open(root, read_only=True) as library:
        return streets.wanted(library)


@pytest.fixture
def archive(root: Path, tmp_path: Path) -> Path:
    """A map of all that is wanted; one square of it is sea, and one is not there."""
    sea, gone, *rest = sorted(places(root))
    return made_map.write(tmp_path / "map.pmtiles", rest, [sea])


def held(root: Path) -> dict[str, Any]:
    """The squares in the cache, by name, as the page would get them."""
    found = {}
    for path in (root / ".qfoto/map-cache").glob("*.js"):
        text = path.read_text("utf-8")
        assert text.startswith(f'qfoto.world("{path.stem}",') and text.endswith(");\n")
        found[path.stem] = json.loads(text[text.index("{") : -3])
    return found


# --- the archive ---


def test_the_numbers_of_tiles_are_those_of_the_specification() -> None:
    numbers = [((0, 0, 0), 0), ((1, 1, 0), 4), ((2, 0, 0), 5), ((12, 3423, 1763), 19078479)]
    assert [pmtiles.number_of(*place) for place, _ in numbers] == [n for _, n in numbers]
    each = {pmtiles.number_of(4, x, y) for x in range(16) for y in range(16)}
    assert each == set(range(85, 85 + 256))


def test_a_tile_is_found_or_not(tmp_path: Path) -> None:
    there = [(14, 8700 + n, 5970) for n in range(11)]
    archive = pmtiles.Archive(str(made_map.write(tmp_path / "m", there)))
    found = archive.find([*there, (14, 1, 1), (3, 0, 0), (15, 9, 9)])
    assert set(found) == set(there)
    (tmp_path / "n").write_bytes(b"something else" * 50)
    with pytest.raises(QfotoError, match="not a map"):
        pmtiles.Archive(str(tmp_path / "n"))


# --- a square ---


def test_a_tile_becomes_a_square_of_our_own_map() -> None:
    made = streets.square(made_map.TOWN)
    assert made is not None
    assert set(made) == {
        *("earth", "green", "water", "building", "major", "minor", "rail", "streets", "places")
    }
    assert made["places"] == [[1000, 1500, 0, "Bairro Alto"]]  # the other is in the next square
    [avenue, lane] = made["streets"]
    assert avenue[2:4] == [0, 5100] and avenue[4:] == [2, made_map.AVENUE]
    assert lane[2] == 90 and lane[4:] == [1, made_map.LANE]
    assert streets.square(made_map.SEA) is None


def test_the_squares_around_a_place() -> None:
    lisbon = set(streets.around(38.7139, -9.1394))
    assert len([p for p in lisbon if p[0] == 14]) == 9 and (14, 7776, 6278) in lisbon
    assert len([p for p in lisbon if p[0] == 12]) == 9
    fiji = {x for zoom, x, _ in streets.around(-17.0, 179.999) if zoom == 14}
    assert fiji == {16382, 16383, 0}
    assert not set(streets.around(89.0, 0.0))


# --- the cache ---


def test_only_what_is_wanted_is_downloaded_and_only_once(root: Path, archive: Path) -> None:
    told: list[tuple[int, int]] = []
    report = commands.maps(root, source=str(archive), progress=lambda a, b, _: told.append((a, b)))
    want = places(root)
    assert (report.places, report.got) == (len(want), len(want) - 2) and report.bytes > 0
    assert told[-1] == (len(want), len(want))
    there = held(root)
    said = there.pop("streets")
    assert set(there) == {f"{z}-{p}" for z, some in said["squares"].items() for p in some}
    assert len(there) == report.got and sum(map(len, said["empty"].values())) == 2
    manifest = (root / ".qfoto/gallery/data/manifest.js").read_text("utf-8")
    assert '"streets":"' in manifest
    archive.unlink()
    assert commands.maps(root, source=str(archive)).got == 0  # it is not even opened


def test_what_was_stopped_goes_on(root: Path, archive: Path, unhurried: None) -> None:
    first = commands.maps(root, source=str(archive), workers=1, cancelled=lambda: True)
    assert first.stopped and 0 < first.got < first.places
    second = commands.maps(root, source=str(archive))
    assert not second.stopped and first.got + second.got == first.places - 2


def test_all_of_them_again(root: Path, archive: Path, tmp_path: Path) -> None:
    commands.maps(root, source=str(archive))
    with Library.open(root) as library, library.database:
        library.database.execute(
            "UPDATE cx_photo SET cx_latitude = NULL, cx_longitude = NULL WHERE photo_id % 2"
        )
    want = places(root)
    assert 0 < len(want) < len(held(root))
    new = made_map.layer("earth", [(3, {"kind": "earth"}, [made_map.box(0, 0, 4096, 4096)])])
    again = made_map.write(tmp_path / "new", want, town=new)
    assert commands.maps(root, True, str(again)).got == len(want)
    there = held(root)
    assert len(there) == len(want) + 1 and all(
        set(one) == {"earth"} for name, one in there.items() if name != "streets"
    )


# --- from a server ---


@pytest.fixture
def server(archive: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[list[str]]:
    """Serves the archive as the build of three days ago; the third answer is a failure."""
    asked: list[str] = []
    days: list[str] = []
    data = archive.read_bytes()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            asked.append(self.headers["Range"])
            if self.path not in days:
                days.append(self.path)
            if self.path != days[min(3, len(days) - 1)] or len(days) < 4:
                return self.send_error(404)
            if len(asked) == 6:
                return self.send_error(503)
            first, last = map(int, self.headers["Range"][6:].split("-"))
            part = data[first : last + 1]
            self.send_response(206)
            self.send_header("Content-Length", str(len(part)))
            self.end_headers()
            self.wfile.write(part)

        def log_message(self, *_: Any) -> None:
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        monkeypatch.setattr(streets, "SERVER", f"http://127.0.0.1:{server.server_port}")
        yield asked
        server.shutdown()


def test_the_newest_build_there_is_from_the_server(
    root: Path, server: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["maps", str(root)]) == 0
    assert "new pieces" in capsys.readouterr().out
    assert len(server) < len(places(root))  # those that are near come together
    with Library.open(root, read_only=True) as library:
        assert library.config.street_maps
    assert main(["maps", str(root)]) == 0
    assert "all there" in capsys.readouterr().out


def test_an_import_a_scan_and_a_rebuild_get_what_is_missing(
    root: Path, server: list[str], family: Family, capsys: pytest.CaptureFixture[str]
) -> None:
    cache = root / ".qfoto/map-cache"
    for command in (["scan", str(root)], ["rebuild", str(root)]):
        assert main(command) == 0
    assert not server and not cache.exists()  # nobody asked for them
    assert main(["rebuild", "--maps", str(root)]) == 0
    many = len(held(root))
    assert many > 10
    for command in (["scan", str(root)], ["import", str(family.folder), "--to", str(root)], ["rebuild", str(root)]):  # fmt: skip
        shutil.rmtree(cache)
        assert main(command) == 0
        assert len(held(root)) == many
        assert "new pieces" in capsys.readouterr().out
    assert main(["maps", str(root), "--off"]) == 0
    shutil.rmtree(cache)
    assert main(["scan", str(root)]) == 0 and not cache.exists()


def test_without_a_network_the_work_itself_is_done(
    root: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(streets, "SERVER", "http://127.0.0.1:1")
    monkeypatch.setattr(pmtiles, "TRIES", 1)
    assert main(["rebuild", "--maps", str(root)]) == 0
    assert "The street maps were not brought up to date." in capsys.readouterr().out
    assert main(["maps", str(root)]) == 2
    assert "could not be downloaded" in capsys.readouterr().err
