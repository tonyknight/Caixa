"""After a hand-off or an organized import (ticket 20261206-08): the pages of the box are offered an update (the index
and the PDF page link to people who have no page until it is drawn), and a pass can be forgotten to start over."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Iterator
from urllib.parse import unquote, urlsplit

import pytest
from fixtures import family

from caixa import settings
from caixa.box import Box
from caixa.library.store import Library
from caixa.service import Service, ServiceError

WATER = "(2024-03-12) Water bill (Nova Pessoa).pdf"
LEASE = "Lease.pdf"


def _pdf(path: Path, *lines: str) -> None:
    import pymupdf

    path.parent.mkdir(parents=True, exist_ok=True)
    document = pymupdf.open()
    page = document.new_page()
    for number, line in enumerate(lines):
        page.insert_text((72, 72 + 18 * number), line)
    document.save(path)
    document.close()


@pytest.fixture
def library(tmp_path: Path) -> Path:
    folder = tmp_path / "library"
    _pdf(folder / WATER, "Water bill")
    _pdf(folder / LEASE, "A lease")
    return folder


@pytest.fixture
def messages_box(tmp_path: Path, fixture_family: Any) -> Path:
    """A box with a conversation (so it has people and pages), as the window opens it."""
    made = Service(roots=[tmp_path])
    made.box_create(str(tmp_path / "Box"), name="Box", owner=family.OWNER.name)
    chat = str(fixture_family.paths["whatsapp"] / "WhatsApp Chat - Ana Costa" / "_chat.txt")
    assert made.wait(made.import_start("whatsapp", chat)["id"], 60)["status"] == "done"
    made.close()
    settings.save(Box.open(tmp_path / "Box"), {"workers": 1, "documents.ocr": False})
    return tmp_path / "Box"


@pytest.fixture
def window(messages_box: Path) -> Iterator[Service]:
    opened = Service(roots=[messages_box.parent], batch_pages=True)
    opened.box_open(str(messages_box))
    yield opened
    opened.close()


def _dangling(root: Path, pages: tuple[str, ...]) -> list[str]:
    bad = []
    for name in pages:
        page = root / name
        for href in re.findall(r'href="([^"#?][^"]*)"', page.read_text(encoding="utf-8")):
            if re.match(r"^[a-z]+:", href):
                continue
            if not (page.parent / unquote(urlsplit(href).path)).exists():
                bad.append(f"{name}: {href}")
    return bad


def _look(service: Service, folder: Path) -> None:
    assert service.wait(service.call("library.look", {"folder": str(folder)})["id"], 180)["status"] == "done"


def test_a_hand_off_offers_the_pages_an_update_and_the_update_draws_the_people_it_linked_to(window: Service, messages_box: Path, library: Path) -> None:
    told: list[tuple[str, dict[str, Any]]] = []
    window.subscribe(lambda name, payload: told.append((name, payload)))
    _look(window, library)
    done = window.wait(window.call("library.handoff", {"confirm": True})["id"], 300)
    assert done["status"] == "done", done["error"]
    assert done["result"]["inserted"] == 1
    assert done["result"]["pending"]["changes"] >= 1 and done["result"]["pending"]["scope"] == "pages"  # (what the window offers)
    assert any(name == "pages.pending" and payload["changes"] >= 1 for name, payload in told)  # (and says so at once)
    assert window.pages_pending()["changes"] >= 1
    assert any("Nova%20Pessoa" in bad for bad in _dangling(messages_box, ("index.html", "Documents/PDF/PDF.html")))  # (no page yet)
    update = window.people_update()
    assert window.wait(update["job"]["id"], 300)["status"] == "done"
    assert window.pages_pending() == {"changes": 0, "scope": None}
    assert not any("Nova%20Pessoa" in bad for bad in _dangling(messages_box, ("index.html", "Documents/PDF/PDF.html")))


def test_the_import_by_itself_offers_it_too(window: Service, library: Path) -> None:
    _look(window, library)
    done = window.wait(window.call("library.import", {"confirm": True})["id"], 300)
    assert done["status"] == "done", done["error"]
    assert done["result"]["pending"]["changes"] >= 1


def test_a_box_with_no_people_pages_has_nothing_to_update(tmp_path: Path, library: Path) -> None:
    box = Box.create(tmp_path / "Plain", name="Plain")
    settings.save(box, {"workers": 1, "documents.ocr": False})
    service = Service(batch_pages=True)
    service.box_open(str(box.root))
    try:
        _look(service, library)
        done = service.wait(service.call("library.handoff", {"confirm": True})["id"], 300)
        assert done["status"] == "done", done["error"]
        assert done["result"]["pending"]["changes"] == 0
    finally:
        service.close()


# --- Start over -------------------------------------------------------------------------------------------------


def _proposals(box: Box) -> int:
    with Library.open(box, read_only=True) as library:
        return int(library.db.execute("SELECT COUNT(*) FROM proposals").fetchone()[0])


def test_forgetting_a_pass_clears_its_proposals_and_a_later_look_starts_fresh(window: Service, messages_box: Path, library: Path) -> None:
    box = Box.open(messages_box)
    _look(window, library)
    service_ids = [p["file_id"] for p in window.call("library.proposals", {})["proposals"]]
    window.call("library.decide", {"file_ids": service_ids[:1], "state": "skipped"})
    assert _proposals(box) == 1  # (the water bill is named already: only the lease is left over)
    told = window.call("library.forget", {})
    assert told["forgotten"] == 1 and _proposals(box) == 0
    assert window.call("library.proposals", {})["proposals"] == []
    assert window.call("library.status", {})["counts"]["leftover"] == 1  # (the files and the scan stay)
    assert (library / LEASE).exists() and (library / WATER).exists()  # (nothing is touched)
    again = window.wait(window.call("library.look", {"folder": str(library)})["id"], 180)
    assert again["result"]["analyzed"] == 1  # (read afresh, none kept from before)
    assert window.call("library.forget", {})["forgotten"] == 1 and window.call("library.forget", {})["forgotten"] == 0


def test_forgetting_keeps_what_was_renamed_and_names_the_folder(window: Service, messages_box: Path, library: Path, tmp_path: Path) -> None:
    _look(window, library)
    with pytest.raises(ServiceError) as refused:
        window.call("library.forget", {"folder": str(tmp_path / "elsewhere")})
    assert refused.value.kind == "invalid_params"
    assert window.call("library.forget", {"folder": str(library)})["forgotten"] == 1


def test_a_box_open_read_only_forgets_nothing(messages_box: Path) -> None:
    quiet = Service(roots=[messages_box.parent], read_only=True)
    quiet.box_open(str(messages_box))
    try:
        with pytest.raises(ServiceError) as refused:
            quiet.call("library.forget", {})
        assert refused.value.kind == "read_only"
    finally:
        quiet.close()


def test_the_command(window: Service, messages_box: Path, library: Path, capsys: pytest.CaptureFixture[str]) -> None:
    from caixa import cli

    _look(window, library)
    window.close()
    assert cli.main(["library", "forget", "--box", str(messages_box)]) == 0
    assert "1 proposal forgotten" in capsys.readouterr().out
