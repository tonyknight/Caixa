"""The photos on the box's own pages: the left bar, the dashboard, and the way back from the gallery
(Phase1-QfotoIntegration, D12, D13, R7)."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from typing import Any, Iterator

import pytest
from PIL import Image
from photo_family import Family

from caixa.box import Box
from caixa.dashboard import overview
from caixa.photos import pages
from caixa.service import Service
from fixtures import family
from social_family import SocialFamily


def _import(service: Service, collector: str, source: Path, options: dict[str, Any] | None = None) -> None:
    job = service.import_start(collector, str(source), options or {})
    done = service.wait(job["id"], 300)
    assert done["status"] == "done", done["error"]
    assert not [w for w in done["result"]["warnings"] if "not redrawn" in w]


@pytest.fixture
def some(photo_family: Family, tmp_path: Path) -> Path:
    """The photos of 2023 only: a small import."""
    folder = tmp_path / "from the camera"
    folder.mkdir()
    taken = sorted(f for f in photo_family.folder.rglob("*.jpg"))[:12]
    for file in taken:
        shutil.copy2(file, folder / file.name)
    return folder


@pytest.fixture
def service(tmp_path: Path) -> Iterator[Service]:
    made = Service(roots=[tmp_path])
    made.box_create(str(tmp_path / "Box"), name="Our box", owner=family.OWNER.name)
    yield made
    made.close()


def _bar(page: Path) -> str:
    return page.read_text(encoding="utf-8").split('<nav class="sidebar"', 1)[1].split("</nav>", 1)[0]


def test_photos_come_and_go_with_their_import(
    service: Service, some: Path, fixture_family: Any, social_family: SocialFamily, tmp_path: Path
) -> None:
    box = tmp_path / "Box"
    _import(service, "whatsapp", fixture_family.paths["whatsapp"] / "WhatsApp Chat - Ana Costa" / "_chat.txt")
    _import(service, "facebook", social_family.facebook, {"import_messages": False})
    before = (box / "index.html").read_text(encoding="utf-8")
    assert "Photos/index.html" not in before

    _import(service, "photos", some)
    held = pages.about(Box.open(box))
    assert held is not None
    many = held.photos + held.videos
    entry = f'<a class="out" href="Photos/index.html"><span class="dot c-out"></span>Photos <span class="n">{many}</span></a>'
    bar = _bar(box / "index.html")
    assert entry in bar and "group-photos" not in bar
    assert bar.index("Mail") < bar.index(entry)
    assert entry in (box / ".caixa" / "sidebar.html").read_text(encoding="utf-8")  # (documents' pages carry it)
    assert entry.replace('"Photos/', '"../../Photos/') in _bar(box / "Social/Facebook/Facebook.html")
    index = (box / "index.html").read_text(encoding="utf-8")
    assert '<a class="ov-box ov-source" href="Photos/index.html"><span class="k">Photos</span>' in index
    assert '<span class="badge s-photos">Photos</span>' in index

    assert service.wait(service.import_undo()["id"], 300)["status"] == "done"
    after = (box / "index.html").read_text(encoding="utf-8")
    assert "Photos/index.html" not in after and "s-photos" not in after.split("<body", 1)[1]
    assert not (box / "Photos").exists()


def test_the_dashboard_says_how_many_of_when_and_with_whom(service: Service, some: Path, tmp_path: Path) -> None:
    _import(service, "photos", some)
    box = Box.open(tmp_path / "Box")
    held = pages.about(box)
    assert held is not None
    (source,) = overview(box)["sources"]
    assert source["name"] == "Photos" and source["href"] == "Photos/index.html"
    assert source["items"] == source["files"] == held.photos + held.videos
    assert source["bytes"] == sum(f.stat().st_size for f in (box.root / "Photos").glob("[0-9U]*/**/*") if f.is_file())
    assert sum(source["months"].values()) == source["items"] - held.undated
    assert all(re.fullmatch(r"\d{4}-\d\d", month) for month in source["months"])
    assert re.fullmatch(r"\d{4}-\d\d-\d\d", source["first"]) and source["first"] <= source["last"]
    assert source["line"].startswith(source["first"][:4])


def test_the_gallery_leads_back_to_the_box(service: Service, some: Path, tmp_path: Path) -> None:
    from qfoto import commands

    root = tmp_path / "Box" / "Photos"
    commands.take_in(root, some)
    commands.write_people(root, [commands.Person("Ana Silva", ("Ana",))], commands.Back("Elsewhere", "../old.html"))
    pages.lead_back(Box.open(tmp_path / "Box"))
    people, back = commands.read_people(root)
    assert back == commands.Back("Our box", "../index.html")
    assert people == (commands.Person("Ana Silva", ("Ana",)),)  # who is who stays
    said = " ".join(f.read_text(encoding="utf-8") for f in (root / ".qfoto/gallery").rglob("*.js") if f.stat().st_size < 1 << 20)
    assert json.dumps("../index.html") in said and "Our box" in said


def test_a_box_with_nothing_else_leads_to_its_photos(service: Service, some: Path, tmp_path: Path) -> None:
    more = tmp_path / "a second folder"
    more.mkdir()
    Image.new("RGB", (64, 48), "teal").save(more / "teal.jpg")
    index = tmp_path / "Box" / "index.html"
    said = []
    for folder in (some, more):
        _import(service, "photos", folder)
        said.append(index.read_text(encoding="utf-8"))
        assert 'href="Photos/index.html"' in said[-1]
    assert said[0] != said[1]
    assert service.wait(service.import_undo()["id"], 300)["status"] == "done"
    assert index.read_text(encoding="utf-8") == said[0]
    assert service.wait(service.import_undo()["id"], 300)["status"] == "done"
    assert not index.exists() or "Photos" not in index.read_text(encoding="utf-8")


def test_a_library_that_cannot_be_asked_is_still_linked(
    service: Service, some: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _import(service, "photos", some)
    box = Box.open(tmp_path / "Box")
    monkeypatch.setattr("caixa.requirements.missing", lambda names: list(names))
    assert pages.links(box) == [{"group": "", "links": [{"label": "Photos", "href": "Photos/index.html"}]}]
    assert pages.source(box) is None
