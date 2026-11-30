"""The dashboard (InterfaceUpdates, ticket 20261130-10, R4): totals, the years by source, a card per
collection, identities by category and kind, Needs you and Recently added; no lists."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path

import pytest

from caixa.box import Box

NOW = datetime(2026, 11, 30, tzinfo=timezone.utc).isoformat()


def _mail_lists(box: Box, threads: int) -> None:
    """Chattr's lists in the box (`caixa.shell.chattr_lists`) with `threads` conversations in one
    account: what Mail counts and shows."""
    import json

    from caixa.shell.chattr_lists import path

    mail = [{"title": f"Thread {n}", "path": f"People/Ana Costa/Mail/maria@example.com/t{n}.html",
             "account": "maria@example.com", "date": "2020-01-01", "at": "2020-01-01T00:00:00+00:00",
             "person": "Ana Costa", "count": 1, "labels": ["Inbox"]} for n in range(threads)]  # fmt: skip
    path(box).parent.mkdir(parents=True, exist_ok=True)
    path(box).write_text(json.dumps({"people": [], "groups": [], "mail": mail}), "utf-8")


@pytest.fixture
def box(tmp_path: Path) -> Box:
    made = Box.create(tmp_path / "Box", name="Our box")
    with made.master() as master:
        db = master.connection
        master.add_person("Maria Costa", is_owner=True)
        ana, rui = master.add_person("Ana Costa"), master.add_person("Rui Costa")
        bank, school = master.add_person("Banco Atlântico"), master.add_person("Escola Naval")
        master.set_category([ana], "family")
        master.set_category([bank], "business")
        db.execute("UPDATE people SET kind = 'business' WHERE id = ?", (bank,))
        db.execute("UPDATE people SET kind = 'organization' WHERE id = ?", (school,))
        rows = [
            ("m1", "message", "imessage", "iMessage", "2022-05-01T10:00:00+00:00"),
            ("m2", "message", "imessage", "iMessage", "2023-05-01T10:00:00+00:00"),
            ("m3", "message", "mbox", "Mail", "2023-06-01T10:00:00+00:00"),
            ("d1", "document", "pdf", None, "2024-01-01T00:00:00+00:00"),
        ]
        for item, kind, collector, service, when in rows:
            db.execute(
                "INSERT INTO items (id, type, collector, service, timestamp_utc, content_hash) "
                "VALUES (?, ?, ?, ?, ?, 'h')",
                (item, kind, collector, service, when),
            )
        db.execute(
            "INSERT INTO documents (item_id, format, original_filename, source_sha256, size, "
            "review, created_at, updated_at) VALUES ('d1', 'pdf', 'a.pdf', 'abc', 10, ?, ?, ?)",
            ('["no_author"]', NOW, NOW),
        )
        db.execute(
            "INSERT INTO found_names (name, normalized, source, created_at) "
            "VALUES ('Notário Silva', 'notario silva', 'author', ?)",
            (NOW,),
        )
        for n in range(1, 8):
            db.execute(
                "INSERT INTO imports (collector, source, started_at, inserted, status) "
                "VALUES (?, 'x', ?, ?, 'done')",
                ("pdf" if n % 2 else "whatsapp", f"2026-11-{n:02d}T10:00:00+00:00", n * 10),
            )
        db.execute(  # an import that added nothing is not news
            "INSERT INTO imports (collector, source, started_at, inserted, status) "
            "VALUES ('pdf', 'x', '2026-11-08T10:00:00+00:00', 0, 'done')"
        )
        master.commit()
    (made.root / "Documents").mkdir(exist_ok=True)
    (made.root / "Documents" / "a.pdf").write_bytes(b"x" * 2048)
    _mail_lists(made, 1)
    return made


@pytest.fixture
def index(box: Box) -> str:
    from caixa.shell.draw import draw_shell

    draw_shell(box)
    return (box.root / "index.html").read_text("utf-8")


def _section(index: str, name: str) -> str:
    found = re.search(rf'<section class="dash-{name}\b[^"]*".*?</section>', index, re.S)
    assert found, name
    return found.group(0)


def test_the_totals(index: str) -> None:
    totals = _section(index, "totals")
    assert re.search(r">4<.*items", totals, re.S)
    assert re.search(r">5<.*identities", totals, re.S)  # four people and a name waiting
    assert "KB" in totals and "2022–2024" in totals


def test_the_years_by_source(index: str) -> None:
    years = _section(index, "years")
    assert re.findall(r'data-year="(\d{4})"', years) == ["2022", "2023", "2024"]
    for source in ("messages", "mail", "documents"):
        assert f'class="bar {source}"' in years


def test_a_card_for_each_collection_all_one_size(index: str) -> None:
    cards = _section(index, "cards")
    assert re.findall(r'data-section="([^"]+)"', cards) == [
        "group-texts", "mail", "documents", "photos", "video", "audio", "notes",
    ]  # fmt: skip
    assert "1 conversation · 1 account" in cards and "1 document · 1 to review" in cards
    assert cards.count('class="shell-card planned"') == 4


def test_identities_by_category_and_kind(index: str) -> None:
    identities = _section(index, "identities")
    for label, count in (("Family", 1), ("Business", 1), ("Unassigned", 2), ("Unrecognized", 1)):
        assert re.search(rf"{label}\s*<b>{count}</b>", identities), label
    assert (
        "2 people" in identities and "1 business" in identities and "1 organization" in identities
    )


def test_needs_you_and_its_buttons(index: str) -> None:
    needs = _section(index, "needs")
    assert re.search(r"Names to match\s*<b>1</b>", needs)
    assert re.search(r"Identities to sort\s*<b>2</b>", needs)
    assert re.search(r"Documents to review\s*<b>1</b>", needs)
    assert needs.count("data-served") == 3 and needs.count(" hidden") >= 3


def test_recently_added_is_the_last_five(index: str) -> None:
    recent = _section(index, "recent")
    assert re.findall(r"2026-11-(\d\d)", recent) == ["07", "06", "05", "04", "03"]
    assert "70 added" in recent


def test_no_identity_is_named(index: str) -> None:
    for name in ("Ana Costa", "Rui Costa", "Banco Atlântico", "Escola Naval", "Notário Silva"):
        assert name not in index
