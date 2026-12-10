"""People in social exports (Social, ticket 20261210-07, R6, D16, D17): friends, followers and tagged
people are found names, matched by themselves only when nothing is guessed; the owner matches the
rest by hand, or drags one onto a category to make it an identity."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any, Iterator

import pytest

from caixa.service import Service
from fixtures import family
from social_family import BEATRIZ, CARLOS, SocialFamily


@pytest.fixture
def service(tmp_path: Path, fixture_family: Any) -> Iterator[Service]:
    made = Service(roots=[tmp_path])
    made.box_create(str(tmp_path / "Box"), name="Our box", owner=family.OWNER.name)
    ana = fixture_family.paths["whatsapp"] / "WhatsApp Chat - Ana Costa" / "_chat.txt"
    _import(made, "whatsapp", ana)  # Ana Costa is an identity before any social import
    yield made
    made.close()


def _import(service: Service, collector: str, source: Path, options: dict[str, Any] | None = None) -> dict[str, Any]:
    job = service.import_start(collector, str(source), options or {})
    done = service.wait(job["id"], 300)
    assert done["status"] == "done", done["error"]
    for queued in service.jobs_list(limit=50):  # (pages may be redrawn after people change)
        if queued["status"] in ("queued", "running"):
            service.wait(queued["id"], 300)
    return done


def _db(tmp_path: Path) -> sqlite3.Connection:
    db = sqlite3.connect(tmp_path / "Box" / ".caixa" / "caixa.sqlite")
    db.row_factory = sqlite3.Row
    return db


def _found(tmp_path: Path, source: str) -> dict[str, tuple[str, str | None]]:
    with _db(tmp_path) as db:
        rows = db.execute(
            "SELECT f.name, f.status, p.name FROM found_names f LEFT JOIN people p ON p.id = f.person_id "
            "WHERE f.source = ?", (source,),
        ).fetchall()
    return {r[0]: (r[1], r[2]) for r in rows}


def _person(tmp_path: Path, name: str) -> int:
    with _db(tmp_path) as db:
        return int(db.execute("SELECT id FROM people WHERE name = ?", (name,)).fetchone()[0])


def test_friends_are_matched_only_by_the_same_name(service: Service, social_family: SocialFamily, tmp_path: Path) -> None:
    _import(service, "facebook", social_family.facebook)  # (with its Messenger thread: João Costa)
    friends = _found(tmp_path, "friend")
    assert friends["Ana Costa"] == ("matched", "Ana Costa")
    assert friends["João Costa"] == ("matched", "João Costa")
    assert friends[BEATRIZ] == ("pending", None) and friends[CARLOS] == ("pending", None)
    with _db(tmp_path) as db:
        linked = db.execute(
            "SELECT c.relation FROM social_connections c JOIN found_names f ON f.id = c.found_name_id "
            "WHERE c.name = ?", (CARLOS,),
        ).fetchone()
        assert linked[0] == "removed_friend"
        assert not db.execute("SELECT 1 FROM people WHERE name IN (?, ?)", (BEATRIZ, CARLOS)).fetchone()


def test_a_tagged_identity_is_linked_to_the_post_and_its_pictures(
    service: Service, social_family: SocialFamily, tmp_path: Path
) -> None:
    _import(service, "facebook", social_family.facebook, {"import_messages": False})
    tags = _found(tmp_path, "photo_tag")
    assert tags["Ana Costa"] == ("matched", "Ana Costa") and tags[BEATRIZ] == ("pending", None)
    with _db(tmp_path) as db:
        linked = {r[0] for r in db.execute(
            "SELECT i.type FROM item_people ip JOIN items i ON i.id = ip.item_id "
            "WHERE ip.person_id = ? AND ip.role = 'depicted'", (_person(tmp_path, "Ana Costa"),))}  # fmt: skip
        assert linked == {"post", "photo"}


def test_followers_are_matched_by_the_same_username(service: Service, social_family: SocialFamily, tmp_path: Path) -> None:
    from caixa.master import Master

    with Master(tmp_path / "Box" / ".caixa" / "caixa.sqlite") as master:  # the owner named Rui's handle
        rui = master.add_person("Rui Pereira")
        master.add_alias(rui, "rui.pereira.example", "username", service="instagram")
        master.commit()
    _import(service, "instagram", social_family.instagram, {"import_messages": False})
    followers = _found(tmp_path, "follower")
    assert followers["rui.pereira.example"] == ("matched", "Rui Pereira")
    assert followers["beatriz.lima.example"] == ("pending", None)
    assert followers["ana.costa.example"] == ("pending", None)  # (Ana's username is not known)
    assert _found(tmp_path, "photo_tag")["rui.pereira.example"] == ("matched", "Rui Pereira")


def test_friends_and_followers_wait_in_their_own_views(service: Service, social_family: SocialFamily) -> None:
    _import(service, "facebook", social_family.facebook, {"import_messages": False})
    waiting = service.identities_names()["names"]
    assert all(n["source"] not in ("friend", "follower") for n in waiting)
    assert {n["name"] for n in waiting if n["source"] == "photo_tag"} >= {BEATRIZ}
    friends = service.identities_names(source="friend")["names"]
    assert {n["name"] for n in friends} == {BEATRIZ, CARLOS, "João Costa", "Rui Pereira"}  # (no messages: no João yet)


# --- T02: by hand --------------------------------------------------------------------------------------


def _found_id(tmp_path: Path, name: str, source: str) -> int:
    with _db(tmp_path) as db:
        return int(db.execute("SELECT id FROM found_names WHERE name = ? AND source = ?", (name, source)).fetchone()[0])


def test_a_friend_matched_by_hand_and_a_name_dragged_onto_a_category(
    service: Service, social_family: SocialFamily, tmp_path: Path
) -> None:
    _import(service, "facebook", social_family.facebook, {"import_messages": False})
    people_before = len(service.people_list()["people"])
    ana = _person(tmp_path, "Ana Costa")
    beatriz = _found_id(tmp_path, BEATRIZ, "friend")
    service.identities_match(beatriz, ana)
    assert _found(tmp_path, "friend")[BEATRIZ] == ("matched", "Ana Costa")
    carlos = _found_id(tmp_path, CARLOS, "friend")
    made = service.identities_new(carlos, category="friends")
    assert made["name"]["status"] == "matched"
    with _db(tmp_path) as db:
        row = db.execute("SELECT id FROM people WHERE name = ?", (CARLOS,)).fetchone()
        assert row is not None
    listed = {p["name"]: p for p in service.people_list()["people"]}
    assert listed[CARLOS]["category"] == "friends"
    assert len(listed) == people_before + 1  # only the one dragged became an identity


def test_a_tag_matched_by_hand_links_the_post_and_undo_unlinks_it(
    service: Service, social_family: SocialFamily, tmp_path: Path
) -> None:
    _import(service, "facebook", social_family.facebook, {"import_messages": False})
    ana = _person(tmp_path, "Ana Costa")
    tag = _found_id(tmp_path, BEATRIZ, "photo_tag")

    def depicted() -> int:
        with _db(tmp_path) as db:
            return int(db.execute("SELECT COUNT(*) FROM item_people WHERE person_id = ? AND role = 'depicted'",
                                  (ana,)).fetchone()[0])  # fmt: skip

    before = depicted()
    service.identities_match(tag, ana)
    assert depicted() == before + 4  # the party post and its three pictures
    service.identities_undo(tag)
    assert depicted() == before


def test_decisions_hold_for_the_next_import(service: Service, social_family: SocialFamily, tmp_path: Path) -> None:
    _import(service, "facebook", social_family.facebook, {"import_messages": False})
    service.identities_match(_found_id(tmp_path, BEATRIZ, "friend"), _person(tmp_path, "Ana Costa"))
    _import(service, "facebook", social_family.facebook_newer, {"import_messages": False})
    assert _found(tmp_path, "friend")[BEATRIZ] == ("matched", "Ana Costa")
