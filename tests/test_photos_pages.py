"""An identity's photos on their page and tile (Phase1-QfotoIntegration, D14, D15, R7, R8)."""

from __future__ import annotations

import html
import re
import subprocess
import time
from pathlib import Path
from typing import Any, Iterator
from urllib.parse import unquote

import pytest

from caixa.photos import people
from caixa.service import Service
from fixtures import family
from tagged_photos import tagged

pytest.importorskip("qfoto")

ANA = family.ANA.name
ROSA = "Rosa Silva"
PHOTOS = (
    ("beach.jpg", [ANA, ROSA], [f"People|Family|{ROSA}"], "2023:07:04"),
    ("dinner.jpg", [ANA], [], "2023:07:04"),
    ("garden.jpg", [ANA, family.OWNER.name], [], "2031:02:03"),
    ("scan.jpg", [ROSA], [], ""),
)


def _done(service: Service, job: dict[str, Any]) -> dict[str, Any]:
    done = service.wait(job["id"], 300)
    assert done["status"] == "done", done["error"]
    assert not [w for w in (done["result"] or {}).get("warnings") or [] if "not redrawn" in w]
    return done


@pytest.fixture
def service(tmp_path: Path, fixture_family: Any) -> Iterator[Service]:
    """A box with a chat with Ana, and photos of her, of Rosa and of the owner."""
    made = Service(roots=[tmp_path])
    made.box_create(str(tmp_path / "Box"), name="Our box", owner=family.OWNER.name)
    chat = fixture_family.paths["whatsapp"] / "WhatsApp Chat - Ana Costa" / "_chat.txt"
    _done(made, made.import_start("whatsapp", str(chat), {}))
    _done(made, made.import_start("photos", str(tagged(tmp_path / "camera", *PHOTOS)), {}))
    yield made
    made.close()


def _page(box: Path, name: str) -> Path:
    return box / "People" / name / f"{name}.html"


def _tile(box: Path, name: str) -> str:
    index = (box / "index.html").read_text(encoding="utf-8")
    start = index.index(f'<span class="name">{html.escape(name)}</span>')
    return index[index.rindex('<a class="tile"', 0, start) : index.index("</a>", start)]


def _days(page: str) -> list[tuple[str, str]]:
    """The entries of photos: each one's day, and what it says."""
    return re.findall(
        r'data-source="photos" data-date="([^"]*)".*?<a class="out" href="[^"]*">([^<]*)</a>', page, re.S
    )


def test_their_photos_are_on_their_page(service: Service, tmp_path: Path) -> None:
    box = tmp_path / "Box"
    page = _page(box, ANA).read_text(encoding="utf-8")
    section = page[page.index('<section class="pictures"') :].split("</section>", 1)[0]
    assert "See all 3 photos" in section
    # The latest first; each picture is the library's own, and nothing of the photos is copied.
    shown = re.findall(r'<a href="([^"]+)" data-date="([^"]*)".*?<img src="([^"]+)"', section)
    assert [day for _, day, _ in shown] == ["2031-02-03", "2023-07-04", "2023-07-04"]
    for link, _, picture in shown:
        file = (_page(box, ANA).parent / unquote(picture)).resolve()
        assert file.is_file() and file.is_relative_to(box / "Photos" / ".qfoto" / "thumbs" / "small")
        gallery, mark = link.split("#")
        assert (_page(box, ANA).parent / gallery).resolve() == box / "Photos" / "index.html"
        assert re.fullmatch(r"photo=[0-9a-f]{16}", mark)
    assert not [f for f in (box / "People").rglob("*") if f.name in {"beach.jpg", "garden.jpg"}]
    # One entry for each day, which leads to that day's photos of them.
    assert _days(page) == [("2023-07-04", "2 photos"), ("2031-02-03", "1 photo")]
    assert 'href="../../Photos/index.html#q=person:%22Ana+Costa%22+date:2023-07-04"' in page
    assert "Photos they are in <b>3</b>" in page


def test_counts_and_dates_have_the_photos(service: Service, tmp_path: Path) -> None:
    box = tmp_path / "Box"
    page = _page(box, ANA).read_text(encoding="utf-8")
    items = re.search(r'<p class="summary">([\d,]+) items, from (\S+) to 2031-02-03\.', page)
    assert items
    assert f"{items.group(1)} items" in _tile(box, ANA) and "Photos<b>3</b>" in _tile(box, ANA)


def test_someone_only_in_the_photos_has_a_page(service: Service, tmp_path: Path) -> None:
    from qfoto import commands

    box = tmp_path / "Box"
    tile = _tile(box, ROSA)
    assert 'data-category="family"' in tile and "2 items · 2023" in tile and "data-documents" not in tile
    page = _page(box, ROSA).read_text(encoding="utf-8")
    assert _days(page) == [("2023-07-04", "1 photo"), ("", "1 photo")]  # (one has no date)
    assert "+missing:date" in page
    # The owner is in photos too.
    assert _days(_page(box, family.OWNER.name).read_text(encoding="utf-8")) == [("2031-02-03", "1 photo")]
    # And the gallery leads to each page.
    listed, _ = commands.read_people(box / "Photos")
    assert {one.name for one in listed} == {ANA, ROSA, family.OWNER.name}
    for one in listed:
        assert one.link and (box / "Photos" / unquote(one.link)).resolve() == _page(box, one.name)


def test_the_pages_follow_the_photos(service: Service, tmp_path: Path) -> None:
    from qfoto import commands

    box = tmp_path / "Box"
    of_ana, of_rosa = ({photo.path for photo in commands.photos_of(box / "Photos", who)} for who in (ANA, ROSA))
    (dinner,) = (path for path in of_ana - of_rosa if "2023-07-04" in path or "2023/07" in path)
    subprocess.run(
        ["exiftool", "-q", "-overwrite_original", f"-XMP-iptcExt:PersonInImage={ROSA}", str(box / "Photos" / dinner)],
        check=True,
    )  # fmt: skip
    _done(service, service.photos_scan())
    assert _days(_page(box, ANA).read_text(encoding="utf-8"))[0] == ("2023-07-04", "1 photo")
    assert _days(_page(box, ROSA).read_text(encoding="utf-8"))[0] == ("2023-07-04", "2 photos")

    _done(service, service.import_undo())
    assert not _page(box, ROSA).exists() and not _page(box, family.OWNER.name).exists()
    page = _page(box, ANA).read_text(encoding="utf-8")
    assert '<section class="pictures"' not in page and not _days(page)
    assert "Photos<b>" not in _tile(box, ANA)


def test_a_name_kept_as_a_tag_has_no_page(service: Service, tmp_path: Path) -> None:
    box = tmp_path / "Box"
    done = service.people_delete([ROSA])
    if done.get("job"):
        _done(service, done["job"])
    assert not _page(box, ROSA).exists()
    assert ROSA not in people.on_pages(service.box)


def test_thousands_of_photos_are_drawn_quickly(
    service: Service, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from qfoto import commands

    seen = commands.appearances(tmp_path / "Box" / "Photos")
    ana = next(one for one in seen if one.name == ANA)
    days = tuple(
        commands.Day(f"{year}-{month:02}-{day:02}", 3, 1, ana.days[0].gallery)
        for year in range(2005, 2020) for month in range(1, 13) for day in range(1, 29)
    )  # fmt: skip
    many = commands.Appearances(ANA, ana.names, days, ana.latest, ana.gallery)
    monkeypatch.setattr(commands, "appearances", lambda root, latest=12: [many])
    started = time.monotonic()
    service._index_follows_photos(service.box, lambda step: None)
    assert time.monotonic() - started < 15  # (5,040 days, 20,160 items)
    page = _page(tmp_path / "Box", ANA).read_text(encoding="utf-8")
    assert len(_days(page)) == len(days) and "See all 15,120 photos and 5,040 videos" in page
