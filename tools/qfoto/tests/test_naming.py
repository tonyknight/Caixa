"""Folders, names, and names already taken."""

from __future__ import annotations

import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from qfoto import config, dates, naming

CASES = json.loads((Path(__file__).parent / "photos" / "names.json").read_text("utf-8"))["cases"]


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["becomes"])
def test_every_case_in_the_table(case: dict[str, object]) -> None:
    settings = config.new(time_zone="UTC", **case.get("settings", {}))  # type: ignore[arg-type]
    kind = str(case.get("kind", "photo"))
    date = dates.parse(case["date"])
    called, _ = settings.for_kind(kind)
    name = naming.name(date, str(case["name"]), str(case.get("fingerprint", "0" * 64)), called)
    assert f"{naming.folder(date, settings, kind)}/{name}" == case["becomes"]


def make(folder: Path, name: str, content: str) -> Path:
    path = folder / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)
    return path


def test_fifty_photos_with_one_name_and_ten_workers(tmp_path: Path) -> None:
    ours = [make(tmp_path / "in", str(n), f"photo {n}") for n in range(50)]
    with ThreadPoolExecutor(10) as workers:
        placed = list(workers.map(lambda f: naming.place(f, tmp_path / "to", "x.jpg"), ours))
    assert [p.read_text() for p in placed] == [f"photo {n}" for n in range(50)]
    expected = {"x.jpg"} | {f"x {n}.jpg" for n in range(2, 51)}
    assert {p.name for p in placed} == expected == set(os.listdir(tmp_path / "to"))
    assert not any(f.exists() for f in ours)


@pytest.mark.parametrize("links", [True, False])
def test_names_that_differ_only_in_capitals(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, links: bool
) -> None:
    """On a disk that ignores case, as on most Macs and on Windows (played by a stand-in here)."""
    link, opened = os.link, os.open

    def taken(path: object) -> None:
        target = Path(str(path))
        if target.name.lower() in {n.lower() for n in os.listdir(target.parent)}:
            raise FileExistsError(17, "File exists", str(target))

    def ignoring_case(file: Path, target: Path) -> None:
        if not links:
            raise PermissionError(1, "Operation not permitted")
        taken(target)
        link(file, target)

    def open_ignoring_case(path: Path, flags: int, mode: int = 0o777) -> int:
        if flags & os.O_EXCL:
            taken(path)
        return opened(path, flags, mode)

    monkeypatch.setattr(os, "link", ignoring_case)
    monkeypatch.setattr(os, "open", open_ignoring_case)
    first = naming.place(make(tmp_path, "in/1", "one"), tmp_path / "to", "IMG_1.JPG")
    second = naming.place(make(tmp_path, "in/2", "two"), tmp_path / "to", "img_1.jpg")
    assert (first.name, first.read_text()) == ("IMG_1.JPG", "one")
    assert (second.name, second.read_text()) == ("img_1 2.jpg", "two")


def test_a_name_too_long_is_cut_and_keeps_its_extension() -> None:
    long = "é" * 124 + ".jpeg"  # 253 bytes
    names = naming.choices(long)
    assert next(names) == long
    second = next(names)
    assert second.endswith("é 2.jpeg") and len(second.encode()) <= 255
    dated = naming.name(dates.parse("1975"), long, "0" * 64)
    assert dated.startswith("(1975) é") and dated.endswith(".jpeg") and len(dated.encode()) <= 255


def test_photos_of_the_same_second_are_told_by_their_names() -> None:
    one = naming.second_of("(2023-07-04) 18-30-05 [042].JPG")
    assert one == naming.second_of("(2023-07-04) 18-30-05 [319] 2.jpg") is not None
    assert one != naming.second_of("(2023-07-04) 18-30-05 [042].png")
    assert naming.second_of("IMG_1.JPG") is None


def test_paths_are_stored_composed(tmp_path: Path) -> None:
    assert naming.as_stored(tmp_path / "2023" / "Sa\u0303o.jpg", tmp_path) == "2023/S\u00e3o.jpg"
