"""Close names from the photos in Names to match (Phase1-QfotoIntegration, D10)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Iterator

import pytest

from caixa.box import Box
from caixa.dashboard import names_waiting
from caixa.service import Service
from tagged_photos import tagged

pytest.importorskip("qfoto")


@pytest.fixture
def service(tmp_path: Path) -> Iterator[Service]:
    made = Service(roots=[tmp_path])
    made.box_create(str(tmp_path / "Box"), name="Our box", owner="Maria Costa")
    yield made
    made.close()


def _take(service: Service, *photos: Any) -> None:
    from qfoto import commands

    from caixa.photos import people, when_free

    root = Path(service.box_status()["root"])
    when_free(commands.take_in, root / "Photos", tagged(root.parent / f"camera {len(list(root.parent.iterdir()))}", *photos))
    people.follow(Box.open(root))


def _known(service: Service, name: str, **aliases: str) -> int:
    """An identity the box knows from elsewhere: it has an address."""
    with service._require_box().master() as master:
        person = int(master.add_person(name))
        master.add_alias(person, f"{person}@example.org", "email", source="mail")
        for where, alias in aliases.items():
            master.add_alias(person, alias, "name", service=where, source=where)
        master.commit()
        return person


def _waiting(service: Service) -> dict[str, Any]:
    names = service.identities_names()["names"]
    assert len(names) == names_waiting(service._require_box())
    return {n["name"]: n for n in names}


def _asked(service: Service) -> dict[str, str]:
    return {name: n["best"]["name"] for name, n in _waiting(service).items()}


def _people(service: Service) -> set[str]:
    return {p["name"] for p in service.people_list()["people"]}


def test_a_close_name_is_asked_about(service: Service) -> None:
    _known(service, "Ana Silva")
    _known(service, "Rui")
    _known(service, "Joana Reis", facebook="Juju")
    _take(service, ("a.jpg", ["Ana", "Rui Alves", "Zé"], []), ("b.jpg", ["Ana", "Maria", "Juju R."], []))
    # Close either way round, to the owner too, and to another name of someone. Zé is like nobody.
    assert _asked(service) == {
        "Ana": "Ana Silva", "Rui Alves": "Rui", "Maria": "Maria Costa", "Juju R.": "Joana Reis",
    }  # fmt: skip
    ana = _waiting(service)["Ana"]
    assert ana["source"] == "photo_person" and ana["status"] == "pending" and ana["items"] == 2
    assert ana["gallery"] == "Photos/index.html#q=person:%22Ana%22"
    assert ana["best"]["sure"] is False and service.identities_match_sure(dry_run=True)["count"] == 0
    assert set(_waiting(service)) == {n["name"] for n in service.identities_names("photo_person")["names"]}
    assert service.identities_names("author")["names"] == []


def test_of_two_new_names_the_shorter_asks(service: Service) -> None:
    _take(service, ("a.jpg", ["Ana", "Ana Silva", "Rui Alves", "Rui"], []))
    assert _asked(service) == {"Ana": "Ana Silva", "Rui": "Rui Alves"}
    # Kept apart, it is not asked the other way round either: not now, not after a reset.
    for name in ("Ana", "Rui"):
        n = _waiting(service)[name]
        done = service.identities_new(n["id"], name=name)["name"]
        assert (done["status"], done["person"]) == ("matched", name)
    assert _asked(service) == {}
    assert _people(service) == {"Maria Costa", "Ana", "Ana Silva", "Rui", "Rui Alves"}
    for job in service.jobs_list():
        service.wait(job["id"], 120)
    service.box_reset()
    assert _asked(service) == {} and "Ana" in _people(service)


def test_one_that_shares_every_word_comes_first(service: Service) -> None:
    from caixa.master import Master

    anabela = _known(service, "Anabela Costa")
    _known(service, "Ana Silva")
    with service._require_box().master() as master:
        assert isinstance(master, Master)
        master.connection.execute(
            "INSERT INTO items (id, type, collector, timestamp_utc, content_hash) VALUES ('i', 'text', 'c', 'then', 'h')"
        )
        master.connection.execute("INSERT INTO item_people VALUES ('i', ?, 'sender')", (anabela,))
        master.commit()
    _take(service, ("a.jpg", ["Ana"], []))
    assert _asked(service) == {"Ana": "Ana Silva"}


def test_a_match_merges_and_undo_takes_it_back(service: Service) -> None:
    from qfoto import commands

    photos = Path(service.box_status()["root"]) / "Photos"
    silva = _known(service, "Ana Silva")
    _take(service, ("a.jpg", ["Ana"], ["People|Family|Ana"]))
    ana = _waiting(service)["Ana"]
    done = service.identities_match(ana["id"], silva)["name"]
    assert (done["status"], done["person"]) == ("matched", "Ana Silva")
    assert _people(service) == {"Maria Costa", "Ana Silva"} and _asked(service) == {}
    assert [one.name for one in commands.people(photos)] == ["Ana Silva"]
    _take(service, ("b.jpg", ["Ana"], ["People|Family|Ana"]))  # it holds
    assert _people(service) == {"Maria Costa", "Ana Silva"} and _asked(service) == {}
    back = service.identities_undo(ana["id"])["name"]
    assert back["status"] == "pending" and back["best"]["name"] == "Ana Silva"
    assert _people(service) == {"Maria Costa", "Ana Silva", "Ana"} and _asked(service) == {"Ana": "Ana Silva"}
    assert [one.name for one in commands.people(photos)] == ["Ana"]


def test_a_name_can_be_a_new_one_or_no_one(service: Service) -> None:
    _take(service, ("a.jpg", ["Ana", "Ana Silva", "Rex", "Rex Silva"], []))
    names = _waiting(service)
    service.identities_new(names["Ana"]["id"], name="Ana Reis")
    service.identities_tag(names["Rex"]["id"])
    assert _people(service) == {"Maria Costa", "Ana Reis", "Ana Silva", "Rex Silva"}
    _take(service, ("b.jpg", ["Ana", "Rex"], []))
    assert _people(service) == {"Maria Costa", "Ana Reis", "Ana Silva", "Rex Silva"}
    assert _asked(service) == {}


def test_only_the_name_moves_when_there_is_more_to_the_identity(service: Service) -> None:
    ana, silva = _known(service, "Ana"), _known(service, "Ana Silva")
    _take(service, ("a.jpg", ["Ana"], []))
    assert _asked(service) == {}  # (the box knows an Ana, and the photos say Ana)
    (row,) = service.identities_names("photo_person", every=True)["names"]
    assert row["person_id"] == ana
    service.identities_match(row["id"], silva)
    assert _people(service) == {"Maria Costa", "Ana", "Ana Silva"}
    (row,) = service.identities_names("photo_person", every=True)["names"]
    assert row["person"] == "Ana Silva"


def test_many_names_are_compared_soon(service: Service) -> None:
    """Five hundred names in the photos and five thousand identities."""
    import time

    from caixa.identities import fold
    from caixa.identities.names import PHOTOS, close_in_photos

    with service._require_box().master() as master:
        db = master.connection
        for number in range(5000):
            db.execute("INSERT INTO people (name, created_at) VALUES (?, 'then')", (f"Given{number % 700:03} Family{number:04}",))
        for number in range(500):
            name = f"Given{number:03} Other{number:03}"
            person = db.execute("INSERT INTO people (name, created_at) VALUES (?, 'then')", (name,)).lastrowid
            db.execute(
                "INSERT INTO found_names (name, normalized, source, status, person_id, created_at) VALUES (?, ?, ?, 'matched', ?, 'then')",
                (name, fold(name), PHOTOS, person),
            )
        started = time.monotonic()
        assert close_in_photos(master) == {}
        assert time.monotonic() - started < 1.5
