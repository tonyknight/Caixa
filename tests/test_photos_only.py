"""A box with photos and nothing else is a whole box (Phase1-QfotoIntegration, D17)."""

from __future__ import annotations

import html
import re
import shutil
from pathlib import Path
from typing import Any, Iterator
from urllib.parse import unquote

import pytest

from caixa import settings
from caixa.documents.view import chattrs_index
from caixa.service import Service
from fixtures import family
from tagged_photos import tagged

pytest.importorskip("qfoto")

ANA = family.ANA.name
ROSA = "Rosa Silva"
PHOTOS = (
    ("beach.jpg", [ANA, ROSA], [f"People|Family|{ROSA}"], "2023:07:04"),
    ("garden.jpg", [ANA, family.OWNER.name], [], "2031:02:03"),
)


@pytest.fixture
def service(tmp_path: Path) -> Iterator[Service]:
    made = Service(roots=[tmp_path])
    made.box_create(str(tmp_path / "Box"), name="Our box", owner=family.OWNER.name)
    settings.save(made.box, {"documents.ocr": False, "documents.enrich": False})
    yield made
    made.close()


@pytest.fixture
def camera(tmp_path: Path) -> Path:
    return tagged(tmp_path / "camera", *PHOTOS)


def _done(service: Service, job: dict[str, Any]) -> None:
    done = service.wait(job["id"], 300)
    assert done["status"] == "done", done["error"]
    assert not [w for w in (done["result"] or {}).get("warnings") or [] if "not redrawn" in w]


def _import(service: Service, collector: str, source: Path, options: Any = None) -> None:
    _done(service, service.import_start(collector, str(source), options or {}))


def _tiles(index: Path) -> set[str]:
    page = index.read_text(encoding="utf-8")
    return {html.unescape(name) for name in re.findall(r'<a class="tile"[^>]* data-name="([^"]*)"', page)}


def _page(box: Path, name: str) -> Path:
    return box / "People" / name / f"{name}.html"


def _files(box: Path) -> dict[str, bytes]:
    return {
        f.relative_to(box).as_posix(): f.read_bytes()
        for f in box.rglob("*") if f.is_file() and ".caixa" not in f.relative_to(box).parts
    }  # fmt: skip


def test_photos_alone_have_the_whole_index_and_peoples_pages(service: Service, camera: Path, tmp_path: Path) -> None:
    box = tmp_path / "Box"
    before = _files(box)
    _import(service, "photos", camera)
    assert chattrs_index(service.box)
    assert _tiles(box / "index.html") == {ANA, ROSA, family.OWNER.name}
    index = (box / "index.html").read_text(encoding="utf-8")
    assert 'data-category="family"' in index and "Photos/index.html" in index
    for name in (ANA, ROSA, family.OWNER.name):
        page = _page(box, name).read_text(encoding="utf-8")
        assert '<section class="pictures"' in page and 'href="../../index.html#all"' in page
    # And nothing of it is left once the import is undone.
    _done(service, service.import_undo())
    assert _files(box) == before


def test_renames_and_merges_are_followed(service: Service, camera: Path, tmp_path: Path) -> None:
    from qfoto import commands

    box = tmp_path / "Box"
    _import(service, "photos", camera)
    known = {p["name"]: p["id"] for p in service.people_list()["people"]}
    _done(service, service.people_rename(known[ROSA], "Rosa Maria Silva")["job"])
    assert not _page(box, ROSA).exists() and _page(box, "Rosa Maria Silva").is_file()
    _done(service, service.people_merge(known["Rosa Silva"], known[ANA])["job"])
    assert _tiles(box / "index.html") == {ANA, family.OWNER.name}
    assert not _page(box, "Rosa Maria Silva").exists()
    listed, _ = commands.read_people(box / "Photos")
    assert {one.name for one in listed} == {ANA, family.OWNER.name}
    for one in listed:
        assert one.link and (box / "Photos" / unquote(one.link)).resolve() == _page(box, one.name)
    done = service.people_categorize([known[ANA]], "friends")
    if done.get("job"):
        _done(service, done["job"])
    index = (box / "index.html").read_text(encoding="utf-8")
    assert re.search(rf'data-category="friends"[^>]* data-name="{ANA}"', index)


def test_a_box_with_only_documents_stays_as_it_was(
    service: Service, camera: Path, pdf_family: Any, tmp_path: Path
) -> None:
    box = tmp_path / "Box"
    papers = tmp_path / "papers"
    papers.mkdir()
    shutil.copyfile(pdf_family.root / "scan_00482.pdf", papers / "scan_00482.pdf")
    _import(service, "pdf", papers, {"workers": 1})
    small = (box / "index.html").read_text(encoding="utf-8")
    assert not chattrs_index(service.box) and not (box / ".caixa" / "pages.json").exists()
    # Photos give it the whole index, which leads to the documents too; undone, it has its small one.
    _import(service, "photos", camera)
    assert chattrs_index(service.box)
    assert "Documents/PDF/PDF.html" in (box / "index.html").read_text(encoding="utf-8")
    _done(service, service.import_undo())
    assert (box / "index.html").read_text(encoding="utf-8") == small


def test_messages_that_come_later_join_them(
    service: Service, camera: Path, fixture_family: Any, tmp_path: Path
) -> None:
    box = tmp_path / "Box"
    _import(service, "photos", camera)
    _import(service, "whatsapp", fixture_family.paths["whatsapp"] / "WhatsApp Chat - Ana Costa" / "_chat.txt")
    page = _page(box, ANA).read_text(encoding="utf-8")
    assert "s-whatsapp" in page and '<section class="pictures"' in page
    assert _tiles(box / "index.html") >= {ANA, ROSA}
    _done(service, service.import_undo())
    page = _page(box, ANA).read_text(encoding="utf-8")
    assert 'data-source="whatsapp"' not in page and '<section class="pictures"' in page


def test_a_reset_keeps_the_photos_and_their_pages(service: Service, camera: Path, tmp_path: Path) -> None:
    box = tmp_path / "Box"
    _import(service, "photos", camera)
    service.box_reset()
    assert chattrs_index(service.box) and _tiles(box / "index.html") == {ANA, ROSA, family.OWNER.name}
    assert _page(box, ROSA).is_file()
    # Opened again, nothing waits to be drawn.
    service.box_open(str(box))
    assert not [j for j in service.jobs_list() if j["status"] in ("queued", "running")]
