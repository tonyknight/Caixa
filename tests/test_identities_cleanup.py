"""Sending back what the first import made automatically (InterfaceUpdates D27)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Iterator

import pytest

from caixa import settings
from caixa.box import Box
from caixa.collectors.pdfImport import PdfCollector
from caixa.identities import cleanup
from caixa.service import Service
from organized_family import OrganizedFamily, build_organized


@pytest.fixture
def organized(tmp_path: Path) -> OrganizedFamily:
    return build_organized(tmp_path / "organized")


@pytest.fixture
def box(organized: OrganizedFamily, tmp_path: Path) -> Box:
    """The organized family imported: its authors wait as found names (nothing makes identities)."""
    made = Box.create(tmp_path / "Box", name="Our box")
    settings.save(made, {"documents.ocr": False, "documents.enrich": False})
    PdfCollector().run(made, organized.root, {"workers": 1, "organized": True}, lambda step: None)
    return made


def _make_automatic(box: Box, names: list[str]) -> dict[str, int]:
    """What the first import did: a new identity for the author, no aliases, no category."""
    made: dict[str, int] = {}
    with box.master() as master:
        for name in names:
            person = master.add_person(name)
            master.connection.execute("UPDATE people SET kind = 'business' WHERE id = ?", (person,))
            master.connection.execute(
                "UPDATE authors SET person_id = ? WHERE name = ?", (person, name)
            )
            made[name] = person
        master.commit()
    return made


def test_nothing_creates_an_identity_from_an_author(box: Box) -> None:
    with box.master() as master:
        assert [p.name for p in master.people()] == []
        pending = {r[0] for r in master.connection.execute(
            "SELECT name FROM found_names WHERE source = 'author' AND status = 'pending'")}  # fmt: skip
    assert {"Banco Atlântico", "Águas do Vale"} <= pending


def test_only_the_untouched_automatic_identities_are_found(box: Box) -> None:
    made = _make_automatic(box, ["Banco Atlântico", "Águas do Vale", "Energia do Norte"])
    with box.master() as master:
        master.connection.execute(
            "UPDATE people SET category = 'business' WHERE id = ?", (made["Águas do Vale"],)
        )
        master.add_alias(made["Energia do Norte"], "EDN", "name", service="WhatsApp")
        master.commit()
        found = cleanup.automatic(master)
        assert [f["name"] for f in found] == [
            "Banco Atlântico"
        ]  # sorted or named by the owner: left alone
        assert found[0]["documents"] >= 1
        said = cleanup.report(master)
    assert said["count"] == 1 and said["names"] == ["Banco Atlântico"] and said["documents"] >= 1


def test_the_owner_and_an_identity_with_messages_are_never_sent_back(box: Box) -> None:
    made = _make_automatic(box, ["Banco Atlântico"])
    with box.master() as master:
        owner = master.add_person("Maria Costa", is_owner=True)
        item = master.connection.execute(
            "SELECT id FROM items WHERE type <> 'document' LIMIT 1"
        ).fetchone()
        if item is None:  # (this box holds only documents: give the identity a message)
            master.connection.execute(
                "INSERT INTO items (id, type, collector, service, conversation, timestamp_utc, text, content_hash) "
                "VALUES ('m1', 'text', 'chattr', 'WhatsApp', 'c', '2024-01-01T00:00:00+00:00', 'hi', 'h')"
            )
            item = ("m1",)
        master.connection.execute(
            "INSERT INTO item_people (item_id, person_id, role) VALUES (?, ?, 'sender')",
            (item[0], made["Banco Atlântico"]),
        )
        master.commit()
        assert cleanup.automatic(master) == []
        assert owner not in [f["id"] for f in cleanup.automatic(master)]


def test_sending_them_back_makes_their_authors_wait_again_with_their_documents(box: Box) -> None:
    made = _make_automatic(box, ["Banco Atlântico", "Águas do Vale"])
    with box.master() as master:
        before = master.connection.execute("SELECT COUNT(*) FROM change_log").fetchone()[0]
        done = cleanup.send_back(master)
        master.commit()
        assert done["count"] == 2
        assert [p.name for p in master.people()] == []  # the identities are gone
        waiting = {
            str(n): int(c)
            for n, c in master.connection.execute(
                "SELECT f.name, COUNT(i.item_id) FROM found_names f JOIN found_name_items i ON i.found_name_id = f.id "
                "WHERE f.source = 'author' AND f.status = 'pending' GROUP BY f.id"
            )
        }
        assert waiting["Banco Atlântico"] >= 1 and waiting["Águas do Vale"] >= 1
        assert (
            master.connection.execute("SELECT COUNT(*) FROM change_log").fetchone()[0] > before
        )  # recorded
        assert cleanup.automatic(master) == []  # and once is enough
    assert set(made) == {"Banco Atlântico", "Águas do Vale"}


def test_the_service_says_the_count_first_then_does_it(box: Box, tmp_path: Path) -> None:
    _make_automatic(box, ["Banco Atlântico"])
    service = Service(roots=[tmp_path])
    service.box_open(str(box.root))
    try:
        said = service.identities_automatic()
        assert said["count"] == 1
        assert service.identities_automatic()["count"] == 1  # asking changes nothing
        done = service.identities_cleanup()
        assert done["count"] == 1
        assert service.identities_automatic()["count"] == 0
    finally:
        service.close()


def test_the_command_reports_the_count_in_words_and_changes_nothing(
    box: Box, capsys: pytest.CaptureFixture[str]
) -> None:
    from caixa import cli

    _make_automatic(box, ["Banco Atlântico", "Energia do Norte"])
    assert cli.main(["identities", "cleanup", "--dry-run", "--box", str(box.root)]) == 0
    said = capsys.readouterr().out
    assert said.startswith("2 identities (")  # not "identitys"
    assert "Banco Atlântico" in said
    with box.master() as master:
        assert cleanup.report(master)["count"] == 2  # still there
