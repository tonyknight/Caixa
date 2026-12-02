"""Found names: their best matches, the decisions, the service and the CLI (InterfaceUpdates, ticket
20261130-05)."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

import pytest

from caixa import settings
from caixa.box import Box
from caixa.collectors.pdfImport import PdfCollector
from organized_family import OrganizedFamily, build_organized, respond
from stub_server import StubServer

NOW = datetime(2026, 11, 30, tzinfo=timezone.utc).isoformat()
LETTER = "(2023-11-05) Letter from João [Family].pdf"


@pytest.fixture
def read_box(tmp_path: Path) -> Iterator[Box]:
    """The organized fixtures, read by the stand-in model: `João Costa` waits as a found author."""
    family: OrganizedFamily = build_organized(tmp_path / "organized")
    server = StubServer()
    server.respond = respond
    box = Box.create(tmp_path / "Box", name="Our box")
    with box.master() as master:
        master.add_person("Maria Costa", is_owner=True)
        master.commit()
    settings.save(box, {
        "documents.ocr": False, "documents.enrich": True, "summaries.provider": "endpoint",
        "summaries.endpoint": server.endpoint, "summaries.model": "stand-in",
    })  # fmt: skip
    PdfCollector().run(box, family.root, {"workers": 1, "organized": True}, lambda step: None)
    yield box
    server.close()


def _tag(box: Box, name: str) -> int:
    from caixa.identities import fold

    with box.master() as master:
        cursor = master.connection.execute(
            "INSERT INTO found_names (name, normalized, source, created_at) "
            "VALUES (?, ?, 'filename_tag', ?)",
            (name, fold(name), NOW),
        )
        master.commit()
        return int(cursor.lastrowid or 0)


def _names(box: Box, **options: Any) -> dict[str, dict[str, Any]]:
    from caixa.identities.names import list_names

    with box.master() as master:
        return {n["name"]: n for n in list_names(master, **options)}


def _id(box: Box, name: str) -> int:
    return int(_names(box, status=None)[name]["id"])


# --- Found names, their best matches and the decisions (T01) -------------------------------------


def test_the_pending_names_with_their_counts(read_box: Box) -> None:
    joao = _names(read_box)["João Costa"]
    assert (joao["source"], joao["status"], joao["items"], joao["best"]) == (
        "author", "pending", 1, None
    )  # fmt: skip


def test_a_close_identity_is_offered(read_box: Box) -> None:
    with read_box.master() as master:
        identity = master.add_person("João Pedro Costa")
        master.commit()
    best = _names(read_box)["João Costa"]["best"]
    assert (best["person_id"], best["name"], best["reason"]) == (
        identity, "João Pedro Costa", "close to it"
    )  # fmt: skip


def test_a_company_suffix_is_set_aside(read_box: Box) -> None:
    with read_box.master() as master:
        master.add_person("Banco Atlântico")  # no identity is made for a found author's name
        master.commit()
    _tag(read_box, "Banco Atlântico SA")
    best = _names(read_box)["Banco Atlântico SA"]["best"]
    assert (best["name"], best["reason"]) == ("Banco Atlântico", "the same name without “SA”")


def _share_an_item(box: Box, name: str, who: str) -> int:
    """`who` becomes an identity linked to an item the found `name` came from."""
    with box.master() as master:
        person = master.add_person(who)
        item = master.connection.execute(
            "SELECT f.item_id FROM found_name_items f JOIN found_names n ON n.id = f.found_name_id "
            "WHERE n.name = ?",
            (name,),
        ).fetchone()[0]
        master.connection.execute(
            "INSERT OR IGNORE INTO item_people (item_id, person_id, role) VALUES (?, ?, 'mentioned')",
            (item, person),
        )
        master.commit()
        return int(person)


def test_who_shares_the_items_is_offered_for_an_author_only(read_box: Box) -> None:
    person = _share_an_item(read_box, "João Costa", "Rui Pereira")
    best = _names(read_box)["João Costa"]["best"]
    assert (best["person_id"], best["reason"]) == (person, "with it on 1 item")
    with read_box.master() as master:  # the same name found as a tag, on the same item
        master.connection.execute(
            "UPDATE found_names SET source = 'filename_tag' WHERE name = 'João Costa'"
        )
        master.commit()
    assert _names(read_box)["João Costa"]["best"] is None  # a word is matched by its name alone


def test_the_owner_is_never_offered_for_a_tag(read_box: Box) -> None:
    _tag(read_box, "Maria")
    assert _names(read_box)["Maria"]["best"] is None


def test_deciding_new_tag_and_undo(read_box: Box) -> None:
    from caixa.documents.pages import draw_documents
    from caixa.identities.names import decide_new, decide_tag, decide_undo

    found = _id(read_box, "João Costa")
    with read_box.master() as master:
        decide_new(read_box, master, found, "person")
        master.commit()
        kinds = {p.name: p.kind for p in master.people()}
    assert kinds["João Costa"] == "person"
    assert _names(read_box, status=None)["João Costa"]["status"] == "matched"
    with read_box.master() as master:
        decide_undo(master, found)
        decide_tag(master, found)
        master.commit()
    draw_documents(read_box)  # a name kept as a tag is not offered again
    assert _names(read_box, status=None)["João Costa"]["status"] == "tag"
    assert "João Costa" not in _names(read_box)


def test_a_new_identity_can_take_the_name_the_owner_typed(read_box: Box) -> None:
    from caixa.identities.names import decide_new

    found = _id(read_box, "João Costa")
    with read_box.master() as master:
        decide_new(read_box, master, found, "person", name="  João   Pedro Costa ")
        master.commit()
        names = {p.name for p in master.people()}
        with pytest.raises(ValueError):
            decide_new(read_box, master, found, "person", name="   ")
    assert "João Pedro Costa" in names and "João Costa" not in names
    assert _names(read_box, status=None)["João Costa"]["status"] == "matched"


def test_matching_a_tag_makes_it_one_of_the_identitys_names(read_box: Box) -> None:
    from caixa.documents.people import match
    from caixa.identities.names import decide_match

    found = _tag(read_box, "Banco Atlântico SA")
    with read_box.master() as master:
        master.add_person("Banco Atlântico")  # the identity exists because the owner made it
        bank = match(master, "Banco Atlântico")
        assert bank is not None
        decide_match(read_box, master, found, bank)
        master.commit()
        assert match(master, "Banco Atlântico SA") == bank
    assert _names(read_box, status=None)["Banco Atlântico SA"]["status"] == "matched"


# --- The service methods and the CLI (T02) --------------------------------------------------------

PDF = "Documents/PDF"


def _letter(box: Box) -> str:
    with box.master() as master:
        row = master.connection.execute(
            "SELECT i.file_path FROM documents d JOIN items i ON i.id = d.item_id "
            "WHERE d.original_filename = ?",
            (LETTER,),
        ).fetchone()
    return str(row[0])


@pytest.fixture
def service(read_box: Box, tmp_path: Path) -> Iterator[Any]:
    from caixa.service import Service

    made = Service(roots=[tmp_path])
    made.box_open(str(read_box.root))
    yield made
    made.close()


def test_the_service_lists_and_matches(service: Any, read_box: Box) -> None:
    listing = service.call("identities.names", {})
    joao = next(n for n in listing["names"] if n["name"] == "João Costa")
    with read_box.master() as master:
        identity = master.add_person("João Pedro Costa")
        master.commit()
    done = service.call("identities.match", {"found": joao["id"], "person": identity})
    assert done["moved"] == 1
    assert _letter(read_box) == f"{PDF}/2023/João Pedro Costa/{LETTER}"
    with read_box.master() as master:
        role = master.connection.execute(
            "SELECT role FROM item_people WHERE person_id = ?", (identity,)
        ).fetchone()
    assert role is not None and role[0] == "author"  # the pages were drawn: linked


def test_the_service_makes_new_identities_and_keeps_tags(service: Any, read_box: Box) -> None:
    found = _id(read_box, "João Costa")
    made = service.call("identities.new", {"found": found, "kind": "person"})
    assert made["name"]["status"] == "matched" and made["name"]["person"] == "João Costa"
    service.call("identities.undo", {"found": found})
    kept = service.call("identities.tag", {"found": found})
    assert kept["name"]["status"] == "tag"


def test_the_cli_lists_and_decides(read_box: Box, capsys: Any) -> None:
    from caixa import cli

    box = str(read_box.root)
    assert cli.main(["identities", "names", "--box", box]) == 0
    listed = capsys.readouterr().out
    assert "João Costa" in listed and "author" in listed
    with read_box.master() as master:
        master.add_person("João Pedro Costa")
        master.commit()
    found = str(_id(read_box, "João Costa"))
    assert cli.main(["identities", "match", found, "João Pedro Costa", "--box", box]) == 0
    assert _letter(read_box) == f"{PDF}/2023/João Pedro Costa/{LETTER}"
    assert cli.main(["identities", "names", "--all", "--box", box]) == 0
    assert "matched" in capsys.readouterr().out
