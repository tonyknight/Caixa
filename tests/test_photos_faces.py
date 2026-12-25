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
from caixa.service import Service, ServiceError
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
    largest = _file(index, _face(index.read_text(encoding="utf-8"), ANA))
    largest.unlink()
    (tmp_path / "Box" / people.faces(service.box)[ANA]).unlink()  # (the next one)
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



# --- Another one, chosen (ticket 12) ----------------------------------------------------------------


def _id(service: Service, name: str) -> int:
    return next(int(p["id"]) for p in service.people_list()["people"] if p["name"] == name)


def _choose(service: Service, who: str, **what: Any) -> None:
    done = service.photos_face_choose(_id(service, who), **what)
    if done["job"]:
        _done(service, done["job"])


def _shown(service: Service, name: str) -> Path:
    index = service.box.root / "index.html"
    return _file(index, _face(index.read_text(encoding="utf-8"), name))


def test_another_face_is_chosen_or_the_initials(service: Service) -> None:
    said = service.photos_faces(_id(service, ANA))
    assert [face["name"] for face in said["faces"]] == [ANA, ANA] and said["chosen"] is None and not said["initials"]
    largest, small = said["faces"]
    assert _shown(service, ANA) == (service.box.root / largest["file"]).resolve()

    _choose(service, ANA, photo=small["photo"], name=small["name"])
    assert _shown(service, ANA) == (service.box.root / small["file"]).resolve()
    page = service.box.root / "People" / ANA / f"{ANA}.html"
    assert _file(page, page.read_text(encoding="utf-8").split('<span class="bar-face', 1)[1]) == _shown(service, ANA)
    assert service.photos_faces(_id(service, ANA))["chosen"] == {"photo": small["photo"], "name": ANA}

    _choose(service, ANA, initials=True)
    assert "<img" not in _face((service.box.root / "index.html").read_text(encoding="utf-8"), ANA)
    assert service.photos_faces(_id(service, ANA))["initials"] is True

    _choose(service, ANA)  # by itself again
    assert _shown(service, ANA) == (service.box.root / largest["file"]).resolve()


def test_the_choice_outlives_a_scan_a_rebuild_a_rename_and_a_reset(service: Service) -> None:
    small = service.photos_faces(_id(service, ANA))["faces"][1]
    _choose(service, ANA, photo=small["photo"], name=small["name"])
    _choose(service, BEATRIZ, initials=True)

    def holds(name: str) -> bool:
        index = (service.box.root / "index.html").read_text(encoding="utf-8")
        return _shown(service, name).name == Path(small["file"]).name and "<img" not in _face(index, BEATRIZ)

    # The photo has another name in the library: its mark is the same.
    (photo,) = [f for f in (service.box.root / "Photos").glob("[12]*/**/*.jpg") if "2023-07-04" in f.name]
    photo.rename(photo.with_name("moved about.jpg"))
    _done(service, service.photos_scan())
    small["file"] = service.photos_faces(_id(service, ANA))["faces"][1]["file"]
    assert holds(ANA)
    _done(service, service.photos_rebuild())
    assert holds(ANA)
    _done(service, service.people_rename(_id(service, ANA), "Ana Maria")["job"])
    assert holds("Ana Maria")
    service.box_reset()
    assert holds("Ana Maria")
    service.box_reset(forget_names=True)
    assert "<img" in _face((service.box.root / "index.html").read_text(encoding="utf-8"), BEATRIZ)


def test_the_choice_goes_with_a_merge(service: Service) -> None:
    small = service.photos_faces(_id(service, ANA))["faces"][1]
    _choose(service, ANA, photo=small["photo"], name=small["name"])
    _done(service, service.people_merge(_id(service, ANA), _id(service, BEATRIZ))["job"])
    # Whoever stays, and had chosen none, takes the other's.
    said = service.photos_faces(_id(service, BEATRIZ))
    assert len(said["faces"]) == 3 and said["chosen"] == {"photo": small["photo"], "name": ANA}
    assert _shown(service, BEATRIZ) == (service.box.root / small["file"]).resolve()


def test_what_cannot_be_chosen(service: Service, tmp_path: Path) -> None:
    ana = _id(service, ANA)
    theirs = service.photos_faces(_id(service, BEATRIZ))["faces"][0]
    with pytest.raises(ServiceError, match="not in the photos"):
        service.photos_face_choose(ana, photo=theirs["photo"], name=theirs["name"])
    with pytest.raises(ServiceError, match="no person"):
        service.photos_faces(999)
    service.close()
    reader = Service(roots=[tmp_path], read_only=True)
    try:
        reader.box_open(str(tmp_path / "Box"))
        said = reader.call("photos.faces", {"person": ana})
        assert said["faces"]
        with pytest.raises(ServiceError, match="read-only"):
            reader.call("photos.face.choose", {"person": ana, "initials": True})
    finally:
        reader.close()
