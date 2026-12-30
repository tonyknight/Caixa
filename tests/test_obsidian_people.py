"""Whom the notes link to: identities the box knows, their pages, and the ways back (Istanbul/Obsidian, D33, D34, R11)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterator, Optional

import pytest
from fixtures import family
from index_page import under
from note_box import rows
from note_vaults import folder, repository, write

from caixa.box import Box
from caixa.identities import cleanup
from caixa.identities.names import only_in_media
from caixa.obsidian import people
from caixa.service import Service

ANA, RUI, TEO = "Ana Cruz", "Rui Prado", "Teo Cruz"


@pytest.fixture
def service(tmp_path: Path) -> Iterator[Service]:
    made = Service(roots=[tmp_path])
    made.box_create(str(tmp_path / "Box"), name="Our box", owner=family.OWNER.name)
    yield made
    made.close()


@pytest.fixture
def box(service: Service) -> Box:
    return service._require_box()


@pytest.fixture
def vault(tmp_path: Path) -> Path:
    return folder(tmp_path / "from" / "My Vault")


def known(box: Box, *names: str) -> list[int]:
    with box.master() as master:
        made = [master.add_person(name) for name in names]
        master.commit()
    return made


def also(box: Box, person: int, value: str, kind: str = "name", service: Optional[str] = None) -> None:
    with box.master() as master:
        master.add_alias(person, value, kind, service=service)
        master.commit()


def bring(service: Service, source: Path, collector: str = "obsidian") -> dict[str, Any]:
    done = service.wait(service.import_start(collector, str(source))["id"], 120)
    assert done["status"] == "done", done["error"]
    return dict(done["result"])


def drawn(service: Service, done: dict[str, Any]) -> None:
    """Wait for the job that draws a change."""
    if done["job"]:
        assert service.wait(done["job"]["id"], 120)["status"] == "done"


def whom(box: Box) -> dict[str, dict[str, str]]:
    """Of each identity, the notes about them, and how each is."""
    said = (
        "SELECT p.name, n.path, ip.role FROM item_people ip JOIN people p ON p.id = ip.person_id JOIN notes n ON n.item_id = ip.item_id "
        "ORDER BY p.name, n.path"
    )
    found: dict[str, dict[str, str]] = {}
    for name, path, role in rows(box, said):
        found.setdefault(name, {})[path] = role
    return found


def page(box: Box, name: str) -> Optional[str]:
    file = box.root / "People" / name / f"{name}.html"
    return file.read_text(encoding="utf-8") if file.is_file() else None


def listed(box: Box, name: str) -> list[tuple[str, str]]:
    """The notes on an identity's page, in their order: what each is called there, and what is said of it."""
    import html
    import re

    said = (page(box, name) or "").split('<details class="page-links"><summary>Obsidian (', 1)
    if len(said) == 1:
        return []
    found = re.findall(r'<li>(.*?) <span class="note">(.*?)</span> <a class="out"', said[1].split("</details>", 1)[0])
    return [(html.unescape(label), html.unescape(note)) for label, note in found]


def back(box: Box) -> dict[str, list[str]]:
    """What the reader knows of identities: a name, and whose it is with the address of the page."""
    said = (box.root / "Obsidian" / ".reader" / "data" / "people.js").read_text(encoding="utf-8")
    data = json.loads(json.loads(said[len('take("people",') : -3]))
    assert len(data) <= 1
    return dict(next(iter(data.values()), {}))


OF_ANA = {"People/Ana Cruz.md": "named", "Projects/Boat.md": "mentioned", "Trips/Lake.md": "mentioned"}


# --- whose a link is ---


def test_links_in_the_text_and_in_properties_count_whether_the_note_exists_or_not(
    service: Service, box: Box, vault: Path
) -> None:
    known(box, ANA, RUI, "Somebody Else")
    bring(service, vault)
    assert whom(box) == {ANA: OF_ANA, RUI: {"Trips/Lake.md": "mentioned"}}


def test_other_names_count_and_capitals_and_accents_do_not_matter(service: Service, box: Box, vault: Path) -> None:
    [ana, water] = known(box, "Ana Maria Cruz", "AGUA")
    also(box, ana, "ána  CRUZ")
    bring(service, vault)
    assert whom(box) == {"Ana Maria Cruz": OF_ANA, "AGUA": {"\u00c1gua.md": "named", "Letter.md": "mentioned"}}


def test_a_name_that_two_share_is_neithers_unless_it_is_the_name_of_one(service: Service, box: Box, vault: Path) -> None:
    [one, other, rui, _] = known(box, "Ana One", "Ana Other", "R. Prado", RUI)
    also(box, one, ANA, service="Facebook")
    also(box, other, ANA, service="Instagram")
    also(box, rui, RUI)
    bring(service, vault)
    assert whom(box) == {RUI: {"Trips/Lake.md": "mentioned"}}


def test_numbers_addresses_and_user_names_never_count(service: Service, box: Box, vault: Path) -> None:
    [ana] = known(box, "Ana")
    write(vault, {"Reach.md": "[[+351 912 345 678]] [[ana@example.invalid]] [[anacruz]] [[Contract.pdf]]\n"})
    also(box, ana, "+351 912 345 678", "phone")
    also(box, ana, "ana@example.invalid", "email")
    also(box, ana, "anacruz", "username", "Instagram")
    known(box, "Contract.pdf")
    bring(service, vault)
    assert whom(box) == {}


def test_nothing_is_made_or_asked_and_nothing_is_kept_alive(service: Service, box: Box, vault: Path) -> None:
    [ana, rui] = known(box, ANA, RUI)
    with box.master() as master:  # Ana is only in the photos, by herself; Rui came of a document, by himself
        db = master.connection
        db.execute(
            "INSERT INTO found_names (name, normalized, source, status, person_id, created_at) VALUES (?, 'ana cruz', 'photo_person', 'matched', ?, '')",
            (ANA, ana),
        )
        db.execute("INSERT INTO authors (name, person_id, created_at) VALUES (?, ?, '')", (RUI, rui))
        master.commit()

    def state() -> Any:
        with box.master(read_only=True) as master:
            return (
                rows(box, "SELECT id, name, category FROM people ORDER BY id"),
                rows(box, "SELECT * FROM found_names ORDER BY id"),
                rows(box, "SELECT * FROM aliases ORDER BY id"),
                only_in_media(master),
                [one["name"] for one in cleanup.automatic(master)],
            )

    before = state()
    assert before[3] == {ana} and before[4] == [RUI]
    bring(service, vault)
    assert set(whom(box)) == {ANA, RUI} and state() == before


# --- their pages ---


def test_an_identity_has_a_page_with_their_own_note_first_and_the_newest_next(service: Service, box: Box, vault: Path) -> None:
    write(
        vault,
        {
            "Journal/2021-03-04.md": "Lunch with [[Ana Cruz]], and [[Ana Cruz|her]] again.\n",
            "Later.md": "---\ndate: 2022-05\n---\n[[Ana Cruz]]\n",
        },
    )
    known(box, ANA, RUI, "Somebody Else")
    bring(service, vault)
    assert listed(box, ANA) == [
        ("Ana Cruz", "My Vault · People"),
        ("Later", "My Vault · 2022-05"),
        ("2021-03-04", "My Vault · Journal"),
        ("Boat", "My Vault · Projects"),
        ("Lake", "My Vault · Trips"),  # (only its file has a date)
    ]
    text = page(box, ANA) or ""
    assert 'href="../../Obsidian/index.html#vault=My%20Vault&amp;note=Journal%2F2021-03-04"' in text
    assert '<span class="badge s-obsidian">Obsidian</span> <span class="count">5 items</span>' in text
    own = 'href="../../Obsidian/index.html#vault=My%20Vault&amp;note=People%2FAna%20Cruz">Their own note in My Vault</a>'
    assert own in text and "Their own note" not in (page(box, RUI) or "")
    assert "Notes about them" in text and 'id="y-2021"' in text and 'id="y-2023"' not in text
    assert page(box, "Somebody Else") is None
    assert [[one["n"] for one in under(box.root, word) if one["k"] == "identity"] for word in "cp"] == [[ANA], [RUI]]


def test_the_reader_leads_back(service: Service, box: Box, vault: Path) -> None:
    [_, rui] = known(box, ANA, RUI)
    also(box, rui, "Winter")
    bring(service, vault)
    to_rui = [RUI, "../People/Rui%20Prado/Rui%20Prado.html"]
    assert back(box) == {ANA: [ANA, "../People/Ana%20Cruz/Ana%20Cruz.html"], RUI: to_rui, "Winter": to_rui}


def test_a_box_whose_notes_link_to_nobody_leads_nowhere(service: Service, box: Box, vault: Path) -> None:
    bring(service, vault)
    assert whom(box) == {} and back(box) == {} and people.on_pages(box) == {}


# --- what follows ---


def test_identities_that_change_take_their_notes_with_them(service: Service, box: Box, vault: Path) -> None:
    [ana, rui, teo] = known(box, ANA, RUI, "Teodoro")
    bring(service, vault)
    assert len(listed(box, ANA)) == 3 and len(listed(box, RUI)) == 1
    before = {p: p.stat().st_mtime_ns for p in (box.root / "Obsidian").rglob("*") if p.is_file() and p.name != "people.js"}

    drawn(service, service.people_rename(teo, TEO))
    assert whom(box)[TEO] == {"Journal/2020-08-23 Dinner.md": "mentioned"} and len(listed(box, TEO)) == 1
    assert back(box)[TEO] == [TEO, "../People/Teo%20Cruz/Teo%20Cruz.html"]

    drawn(service, service.people_merge(rui, ana))
    assert whom(box)[ANA] == OF_ANA and RUI not in whom(box)  # (his name is hers now, and that note is hers already)
    assert back(box)[RUI] == back(box)[ANA] and page(box, RUI) is None

    drawn(service, service.people_rename(ana, "Somebody"))  # (what was written in the notes stays theirs)
    assert whom(box)["Somebody"] == OF_ANA and back(box)[ANA] == ["Somebody", "../People/Somebody/Somebody.html"]
    known(box, ANA)
    people.follow(box)
    assert whom(box)[ANA] == OF_ANA and whom(box)["Somebody"] == {"Trips/Lake.md": "mentioned"}  # (of Rui)
    drawn(service, service.people_delete([teo]))
    assert TEO not in whom(box) and TEO not in back(box) and page(box, TEO) is None
    assert before == {p: p.stat().st_mtime_ns for p in before}  # (no note was read or drawn for it)


def test_an_import_again_changes_the_pages_only_when_it_has_to(
    service: Service, box: Box, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from caixa.collectors.chattr import _Chattr

    scopes: list[str] = []
    plain = _Chattr.refresh

    def refresh(self: Any, box: Box, progress: Any, scope: str = "pages") -> Any:
        scopes.append(scope)
        return plain(self, box, progress, scope)

    made = repository(tmp_path / "from" / "My Vault")
    known(box, ANA, RUI)
    bring(service, made.at)
    assert box.pending()["changes"] == 0
    monkeypatch.setattr(_Chattr, "refresh", refresh)
    bring(service, made.at)  # nothing is new
    made.commit("2021-01-01", "Of nobody", {"Three laws.md": "Two laws.\n"})
    bring(service, made.at)
    assert scopes == ["index", "index"]
    made.commit("2021-01-02", "No Ana, and less of her", {"People/Ana Cruz.md": None, "Trips/Lake.md": "Alone.\n"})
    bring(service, made.at)
    assert scopes[2:] == ["pages"] and box.pending()["changes"] == 0
    assert whom(box) == {ANA: {"Projects/Boat.md": "mentioned"}} and [name for name, _ in listed(box, ANA)] == ["Boat"]
    assert page(box, RUI) is None and back(box) == {ANA: [ANA, "../People/Ana%20Cruz/Ana%20Cruz.html"]}


def test_changes_to_people_that_wait_are_drawn_with_an_import_and_not_lost(service: Service, box: Box, vault: Path) -> None:
    [ana] = known(box, ANA)
    bring(service, vault)
    service.batch_pages = True  # (Caixa's window: changes wait until they are asked for)
    service.people_rename(ana, "Ana Carla")
    assert box.pending() == {"changes": 1, "scope": "pages"} and page(box, "Ana Carla") is None
    bring(service, vault)
    assert box.pending()["changes"] == 0 and len(listed(box, "Ana Carla")) == 3 and page(box, ANA) is None


def test_an_import_undone_takes_the_notes_from_their_pages(service: Service, box: Box, vault: Path) -> None:
    known(box, ANA)
    bring(service, vault)
    assert listed(box, ANA)
    assert service.wait(service.import_undo()["id"], 120)["status"] == "done"
    assert whom(box) == {} and page(box, ANA) is None and not (box.root / "Obsidian").exists()


def test_the_preview_says_who_is_linked_to(service: Service, box: Box, vault: Path) -> None:
    from caixa.collectors.obsidian import Obsidian

    def said() -> list[str]:
        return [one for one in Obsidian().preview(vault, {}, box).about if "identit" in one]

    assert said() == []
    known(box, ANA)
    assert said() == ["Notes are about 1 identity of the box: Ana Cruz."]
    known(box, RUI, TEO)
    assert said() == ["Notes are about 3 identities of the box: Ana Cruz, Rui Prado, Teo Cruz."]
    assert not [one for one in Obsidian().preview(vault, {}).about if "identit" in one]
