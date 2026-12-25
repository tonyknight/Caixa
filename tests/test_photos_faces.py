"""An identity's face in place of the initials (Phase1-QfotoIntegration, D16, R8, R9)."""

from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import Any, Iterator
from urllib.parse import unquote

import pytest

from caixa import settings
from caixa.documents.pages import draw_documents
from caixa.photos import people
from caixa.service import Service
from fixtures import family
from social_family import BEATRIZ, SocialFamily
from tagged_photos import tagged

pytest.importorskip("qfoto")

ANA = family.ANA.name
FAMILY = f"People|Family|{ANA}"
FRIEND = f"People|Friends|{BEATRIZ}"
PHOTOS = (
    ("small.jpg", [ANA], [FAMILY], "2023:07:04", {ANA: 0.3}),
    ("large.jpg", [ANA], [FAMILY], "2023:07:05", {ANA: 0.6}),
    ("friend.jpg", [BEATRIZ], [FRIEND], "2023:07:06", {BEATRIZ: 0.4}),
    ("untagged.jpg", ["Zé"], [], "2023:07:07", {"Zé": 0.5}),  # (no nested tag: qfoto cuts no picture)
)


def _done(service: Service, job: dict[str, Any]) -> None:
    done = service.wait(job["id"], 300)
    assert done["status"] == "done", done["error"]


@pytest.fixture
def service(tmp_path: Path) -> Iterator[Service]:
    made = Service(roots=[tmp_path])
    made.box_create(str(tmp_path / "Box"), name="Our box", owner=family.OWNER.name)
    settings.save(made.box, {"documents.ocr": False, "documents.enrich": False})
    _done(made, made.import_start("photos", str(tagged(tmp_path / "camera", *PHOTOS)), {}))
    yield made
    made.close()


def _face(page: str, name: str) -> str:
    """What stands for them on their tile."""
    at = page.index(f'<span class="name">{html.escape(name)}</span>')
    return page[page.rindex('<span class="face', 0, at) : at]


def _file(page: Path, markup: str) -> Path:
    found = re.search(r'<img src="([^"]+)"', markup)
    assert found, markup
    return (page.parent / unquote(html.unescape(found.group(1)))).resolve()


def test_the_largest_face_stands_for_someone(service: Service, tmp_path: Path) -> None:
    box = tmp_path / "Box"
    index = box / "index.html"
    said = index.read_text(encoding="utf-8")
    face = _file(index, _face(said, ANA))
    assert face.is_file() and face.is_relative_to(box / "Photos/.qfoto/faces/People/Family/Ana Costa")
    listed = json.loads((box / "Photos/.qfoto/faces/faces.json").read_text(encoding="utf-8"))[ANA]
    assert len(listed) == 2 and listed[0]["pixels"] > listed[1]["pixels"]
    assert face == (box / "Photos/.qfoto/faces" / listed[0]["file"]).resolve()
    assert ">AC<img" in _face(said, ANA)  # (over the initials, which show where the picture is gone)
    assert "<img" not in _face(said, "Zé")
    page = box / "People" / ANA / f"{ANA}.html"
    bar = page.read_text(encoding="utf-8").split('<span class="bar-face', 1)[1].split("</span>", 1)[0]
    assert _file(page, bar) == face


def test_a_face_that_is_gone_is_not_shown_at_the_next_drawing(service: Service, tmp_path: Path) -> None:
    index = tmp_path / "Box" / "index.html"
    _file(index, _face(index.read_text(encoding="utf-8"), ANA)).unlink()
    assert ANA not in people.faces(service.box) and BEATRIZ in people.faces(service.box)


def test_friends_and_followers_have_theirs(service: Service, social_family: SocialFamily, tmp_path: Path) -> None:
    _done(service, service.import_start("facebook", str(social_family.facebook), {"import_messages": False}))
    page = tmp_path / "Box" / "Social/Facebook/Friends.html"
    assert _file(page, _face(page.read_text(encoding="utf-8"), BEATRIZ)).is_file()


def test_the_documents_page_has_theirs(service: Service, pdf_family: Any, tmp_path: Path) -> None:
    import shutil

    papers = tmp_path / "papers"
    papers.mkdir()
    shutil.copyfile(pdf_family.root / "scan_00482.pdf", papers / "scan_00482.pdf")
    _done(service, service.import_start("pdf", str(papers), {"workers": 1}))
    (item,) = [d["item_id"] for d in service.documents_list()["documents"]]
    service.documents_update_many([item], author=ANA, date="2024-03-12", title="A letter", type="correspondence")
    draw_documents(service.box)
    page = tmp_path / "Box" / "Documents/PDF/PDF.html"
    given = re.search(r'data-faces="([^"]+)"', page.read_text(encoding="utf-8"))
    assert given
    said = json.loads(html.unescape(given.group(1)))
    assert set(said) == {ANA} and (page.parent / unquote(said[ANA])).resolve().is_file()

