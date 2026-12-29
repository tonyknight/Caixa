"""Who and what the tags of home videos are is known in the box (Istanbul/QVideo, D23, D24, D33, D34, R18)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Iterator
from urllib.parse import unquote

import pytest

from caixa.box import Box
from caixa.service import Service, ServiceError
from home_videos import videos

commands = pytest.importorskip("qvideo.commands")

OWNER = "Maria Costa"


@pytest.fixture
def service(tmp_path: Path) -> Iterator[Service]:
    made = Service(roots=[tmp_path])
    made.box_create(str(tmp_path / "Box"), name="Our box", owner=OWNER)
    yield made
    made.close()


@pytest.fixture
def box(service: Service, tmp_path: Path) -> Box:
    return Box.open(tmp_path / "Box")


def _import(
    service: Service, source: Path, collector: str = "video", **options: Any
) -> dict[str, Any]:
    done = service.wait(service.import_start(collector, str(source), options)["id"], 120)
    assert done["status"] == "done", done["error"]
    return dict(done["result"])


def _home(service: Service, source: Path, name: str = "Home Videos") -> dict[str, Any]:
    """Bring these into a vault of home videos: the box's, or a new one."""
    if (Path(str(service.box_status()["root"])) / "Video" / name).is_dir():
        return _import(service, source, into=f"in:{name}")
    return _import(service, source, into="new:home", name=name)


def _whatsapp(service: Service, exports: Any, who: str = "Ana Costa") -> None:
    _import(service, exports.paths["whatsapp"] / f"WhatsApp Chat - {who}" / "_chat.txt", "whatsapp")


def _drawn(service: Service, done: dict[str, Any]) -> None:
    """Wait for the job that draws a change."""
    if done["job"]:
        assert service.wait(done["job"]["id"], 120)["status"] == "done"


def _undone(service: Service) -> None:
    assert service.wait(service.import_undo()["id"], 120)["status"] == "done"


def _ids(service: Service) -> dict[str, int]:
    return {one["name"]: one["id"] for one in service.people_list()["people"]}


def _whose(box: Box) -> dict[str, Any]:
    """What each name in the videos is: whose, or `pending`, or `tag`."""
    with box.master(read_only=True) as master:
        return {
            str(r[0]): r[1] or r[2]
            for r in master.connection.execute(
                "SELECT f.name, p.name, f.status FROM found_names f LEFT JOIN people p ON p.id = f.person_id "
                "WHERE f.source = 'video_tag'"
            )
        }


def _waiting(service: Service) -> dict[str, dict[str, Any]]:
    """The names in the videos that wait to be answered."""
    return {one["name"]: one for one in service.identities_names(source="video_tag")["names"]}


def _file(box: Box, vault: str = "Home Videos") -> dict[str, tuple[set[str], Any]]:
    """Everyone the vault was told of: their other names, and where their page is."""
    there = commands.read_people(box.root / "Video" / vault)
    assert there.back == commands.Back("Our box", "../../index.html")
    return {one.name: (set(one.names), one.link) for one in there.people}


def _tags(box: Box, vault: str = "Home Videos") -> dict[str, tuple[Any, Any]]:
    """What the vault says of its tags: what each is, and who said so."""
    return {one.name: (one.kind, one.said_by) for one in commands.tags(box.root / "Video" / vault)}


def test_a_name_is_matched_by_itself_and_any_other_waits_once(
    service: Service, box: Box, tmp_path: Path, fixture_family: Any
) -> None:
    _whatsapp(service, fixture_family)
    with box.master() as master:
        master.add_alias(_ids(service)["Ana Costa"], "Aninhas", "name")
        master.commit()
    before = set(_ids(service))
    party, sea = "(2010-06-08) 10-00-00 (Maria Costa) [Regatta].mp4", "(2010-06-09) 10-00-00.mp4"
    camera = videos(
        tmp_path / "camera", "(2010-06-05) 10-00-00 [ana costa].mp4", "(2010-06-06) 10-00-00 [Aninhas] [Lake House].mp4",
        "(2010-06-07) 10-00-00 [Lake House] [Teo Cruz].mp4", party, sea,
        people={sea: ["Rui Prado"]}, keywords={sea: ["sailing", "Aninhas"], party: ["Regatta"]},
    )  # fmt: skip
    result = _home(service, camera)
    # Someone in a field for people is a person; a keyword is a subject, and nobody asks; the owner is in videos, too.
    assert _whose(box) == {
        "ana costa": "Ana Costa", "Aninhas": "Ana Costa", "Maria Costa": OWNER, "Rui Prado": "Rui Prado",
        "Lake House": "pending", "Teo Cruz": "pending",
    }  # fmt: skip
    assert set(_ids(service)) == before | {"Rui Prado"}
    waiting = _waiting(service)
    assert [(name, one["items"]) for name, one in waiting.items()] == [
        ("Lake House", 2),
        ("Teo Cruz", 1),
    ]
    lake = waiting["Lake House"]
    assert (
        lake["best"] is None
        and lake["gallery"] == "Video/index.html#vault=Home%20Videos&tag=Lake%20House"
    )
    assert (box.root / unquote(lake["still"])).is_file()
    assert (
        "2 names in the videos wait in Names to match, for you to say who or what they are."
        in result["warnings"]
    )
    # The vault knows them, with their pages, and leads back.
    file = _file(box)
    assert set(file) == {"Ana Costa", OWNER, "Rui Prado"} and "Aninhas" in file["Ana Costa"][0]
    assert file["Ana Costa"][1] == "../../People/Ana%20Costa/Ana%20Costa.html"
    tags = _tags(box)
    assert (tags["Ana Costa"][0], tags["Lake House"], tags["sailing"]) == (
        "person",
        (None, None),
        ("subject", "file"),
    )
    # Once more, with one that is new: nothing is asked twice.
    said = _whose(box)
    videos(camera, "(2010-06-10) 10-00-00 [Lake House].mp4")
    assert _home(service, camera)["inserted"] == 1
    assert _whose(box) == said and _waiting(service)["Lake House"]["items"] == 3


def test_this_person_a_new_person_or_a_subject(
    service: Service, box: Box, tmp_path: Path, fixture_family: Any
) -> None:
    _whatsapp(service, fixture_family)
    camera = videos(
        tmp_path / "camera", "(2010-06-05) 10-00-00 [Nana] [Teo Cruz].mp4", "(2010-06-06) 10-00-00 [Lake House].mp4",
        "(2010-06-07) 10-00-00 [Zé].mp4",
    )  # fmt: skip
    _home(service, camera)
    _home(
        service,
        videos(tmp_path / "phone", "(2011-06-07) 10-00-00 [Lake House].mp4"),
        name="From the phone",
    )
    waiting = _waiting(service)
    assert (
        set(waiting) == {"Nana", "Teo Cruz", "Lake House", "Zé"}
        and waiting["Lake House"]["items"] == 2
    )
    ana = _ids(service)["Ana Costa"]
    matched = service.identities_match(waiting["Nana"]["id"], ana)["name"]
    assert (matched["person"], matched["status"], matched["items"]) == ("Ana Costa", "matched", 1)
    service.identities_new(waiting["Teo Cruz"]["id"], name="Teodoro Cruz")
    service.identities_match(waiting["Zé"]["id"], _ids(service)[OWNER])
    assert service.identities_tag(waiting["Lake House"]["id"])["name"]["status"] == "tag"
    answered = {"Nana": "Ana Costa", "Teo Cruz": "Teodoro Cruz", "Lake House": "tag", "Zé": OWNER}
    assert _whose(box) == answered and _waiting(service) == {}
    assert "Teo Cruz" in _file(box)["Teodoro Cruz"][0]
    assert (
        _tags(box)["Lake House"]
        == _tags(box, "From the phone")["Lake House"]
        == ("subject", "owner")
    )
    # All of it holds at the next import, and in the next vault.
    _home(
        service,
        videos(tmp_path / "disk", "(2012-06-07) 10-00-00 [Lake House] [Nana] [teo cruz].mp4"),
        name="Old disk",
    )
    assert _whose(box) == answered and _tags(box, "Old disk")["Lake House"] == ("subject", "owner")
    assert set(_file(box, "Old disk")) == {"Ana Costa", "Teodoro Cruz"}
    # An answer is taken back, and another given.
    back = service.identities_undo(waiting["Lake House"]["id"])["name"]
    assert (back["status"], back["items"]) == ("pending", 3) and set(_waiting(service)) == {
        "Lake House"
    }
    assert _tags(box)["Lake House"] == (None, None)
    service.identities_tag(waiting["Lake House"]["id"])
    service.identities_new(waiting["Lake House"]["id"], kind="organization")
    assert _whose(box)["Lake House"] == "Lake House" and _tags(box)["Lake House"][0] == "person"
    service.identities_tag(waiting["Nana"]["id"])
    assert _whose(box)["Nana"] == "tag" and _tags(box)["Nana"] == ("subject", "owner")
    assert _file(box)["Teodoro Cruz"] and "Ana Costa" not in _file(box)


def test_a_person_that_a_file_names_can_be_a_subject(
    service: Service, box: Box, tmp_path: Path
) -> None:
    sea = "(2010-06-09) 10-00-00.mp4"
    _home(service, videos(tmp_path / "camera", sea, people={sea: ["Harbour"]}))
    assert _whose(box) == {"Harbour": "Harbour"}
    [found] = service.identities_names(source="video_tag", every=True)["names"]
    service.identities_tag(found["id"])
    assert _whose(box) == {"Harbour": "tag"} and set(_ids(service)) == {OWNER}
    assert _tags(box) == {"Harbour": ("subject", "owner")}
    service.identities_undo(found["id"])  # (then it is what the file says)
    assert _whose(box) == {"Harbour": "Harbour"} and _tags(box)["Harbour"][0] == "person"


def test_what_is_done_with_an_identity_holds_at_the_next_import(
    service: Service, box: Box, tmp_path: Path
) -> None:
    names = ["Ana Prado", "Rui Prado", "Teo Cruz", "Zé Dias", "Eva Lima"]
    one = "(2010-06-05) 10-00-00.mp4"
    _home(service, videos(tmp_path / "camera", one, people={one: names}))
    ids = _ids(service)
    assert set(ids) == {OWNER, *names}
    _drawn(service, service.people_merge(ids["Rui Prado"], ids["Ana Prado"]))
    _drawn(service, service.people_rename(ids["Teo Cruz"], "Teodoro Cruz"))
    service.people_delete(people=["Zé Dias"])
    service.people_categorize([ids["Eva Lima"]], "unrecognized")
    said = {
        "Ana Prado": "Ana Prado",
        "Rui Prado": "Ana Prado",
        "Teo Cruz": "Teodoro Cruz",
        "Zé Dias": "tag",
        "Eva Lima": "Eva Lima",
    }
    assert _whose(box) == said and set(_file(box)) == {"Ana Prado", "Teodoro Cruz", "Eva Lima"}
    more = "(2010-06-06) [Zé Dias] [Rui Prado].mp4"
    _home(service, videos(tmp_path / "more", more, people={more: names}))
    assert _whose(box) == said and _waiting(service) == {}
    assert set(_ids(service)) == {OWNER, "Ana Prado", "Teodoro Cruz", "Eva Lima"}
    assert {one["name"]: one["category"] for one in service.people_list()["people"]}[
        "Eva Lima"
    ] == "unrecognized"


def test_what_is_said_on_the_page_of_the_videos_is_known_in_the_box(
    service: Service, box: Box, tmp_path: Path
) -> None:
    _home(
        service,
        videos(
            tmp_path / "camera",
            "(2010-06-05) 10-00-00 [Teo Cruz] [Teozinho] [Lake House] [copy].mp4",
        ),
    )
    _home(
        service,
        videos(tmp_path / "phone", "(2011-06-05) 10-00-00 [Teo Cruz] [Lake House].mp4"),
        name="From the phone",
    )
    service.people_update()
    said = [
        ["Teo Cruz", "people", None],
        ["Teozinho", "people", "Teo Cruz"],
        ["Lake House", "subjects", None],
        ["copy", "none", None],
    ]
    answer = service.video_change("Home Videos", {"tags": said})
    assert answer["status"] == 200, answer
    assert (
        _whose(box) == {"Teo Cruz": "Teo Cruz", "Teozinho": "Teo Cruz", "Lake House": "tag"}
        and _waiting(service) == {}
    )
    assert set(_ids(service)) == {OWNER, "Teo Cruz"}
    assert _tags(box, "From the phone") == {
        "Teo Cruz": ("person", "program"),
        "Lake House": ("subject", "owner"),
    }
    # and said anew: the last word counts
    service.video_change("Home Videos", {"tags": [["Lake House", "people", None]]})
    assert _whose(box)["Lake House"] == "Lake House"


def test_an_artist_is_nobody_of_the_box(
    service: Service, box: Box, tmp_path: Path, fixture_family: Any
) -> None:
    _whatsapp(service, fixture_family)
    before = _ids(service)
    concert = videos(
        tmp_path / "clips", "[Ana Costa] [The Sea] [2004].mp4", "[Teo Cruz] [Harbour] [2005].mp4"
    )
    result = _import(service, concert, into="new:entertainment", name="Music Videos")
    assert (
        result["inserted"] == 2
        and _ids(service) == before
        and _whose(box) == {}
        and _waiting(service) == {}
    )
    assert _file(box, "Music Videos") == {}


def test_a_name_in_photos_and_videos_is_one_person_and_asked_about_once(
    service: Service, box: Box, tmp_path: Path, fixture_family: Any
) -> None:
    pytest.importorskip("qfoto")
    from tagged_photos import tagged

    _whatsapp(service, fixture_family)
    one = "(2010-06-05) 10-00-00 [Rui].mp4"
    _home(service, videos(tmp_path / "camera", one, people={one: ["Ana Costa Reis"]}))
    assert _whose(box) == {"Rui": "pending", "Ana Costa Reis": "Ana Costa Reis"}
    _import(
        service, tagged(tmp_path / "photos", ("a.jpg", ["Ana Costa Reis", "Rui"], [])), "photos"
    )
    assert _whose(box)["Rui"] == "Rui"  # (the photos say that it is a person)
    [asked] = service.identities_names()["names"]
    assert (asked["name"], asked["best"]["name"], asked["identity"]) == (
        "Ana Costa Reis",
        "Ana Costa",
        True,
    )
    service.identities_match(asked["id"], asked["best"]["person_id"])
    assert (
        _whose(box)["Ana Costa Reis"] == "Ana Costa" and service.identities_names()["names"] == []
    )
    assert "Ana Costa Reis" not in _ids(service)
    with box.master(read_only=True) as master:  # (one answer for both)
        said = "SELECT count(*) FROM found_names WHERE name = 'Ana Costa Reis' AND decided_at IS NOT NULL"
        assert master.connection.execute(said).fetchone()[0] == 2
    service.identities_undo(asked["id"])
    [asked] = service.identities_names()["names"]
    assert asked["name"] == "Ana Costa Reis" and "Ana Costa Reis" in _ids(service)


def test_undoing_an_import_takes_its_people_away(
    service: Service, box: Box, tmp_path: Path
) -> None:
    one, two = "(2010-06-05) 10-00-00 [Lake House].mp4", "(2010-06-06) 10-00-00 [Regatta].mp4"
    _home(service, videos(tmp_path / "one", one, people={one: ["Rui"]}))
    _home(service, videos(tmp_path / "two", two, people={two: ["Rui", "Zé"]}))
    assert set(_ids(service)) == {OWNER, "Rui", "Zé"} and set(_waiting(service)) == {
        "Lake House",
        "Regatta",
    }
    _undone(service)
    assert set(_ids(service)) == {OWNER, "Rui"} and set(_waiting(service)) == {"Lake House"}
    assert set(_file(box)) == {"Rui"}
    _undone(service)
    assert set(_ids(service)) == {OWNER} and _whose(box) == {}


def test_what_caixa_tells_a_vault_is_nothing_a_person_did(service: Service, tmp_path: Path) -> None:
    _home(service, videos(tmp_path / "one", "(2010-06-05) 10-00-00 [Lake House].mp4"))
    service.identities_tag(_waiting(service)["Lake House"]["id"])
    _home(
        service, videos(tmp_path / "two", "(2010-06-06) 10-00-00 [Lake House].mp4"), name="Old disk"
    )
    assert service.import_undo_info()["since"] == []


@pytest.mark.parametrize("forget", [False, True])
def test_a_reset_leaves_the_videos_and_who_is_in_them(
    service: Service, box: Box, tmp_path: Path, forget: bool
) -> None:
    one = "(2010-06-05) 10-00-00 [Lake House] [Teo].mp4"
    _home(service, videos(tmp_path / "one", one, people={one: ["Ana", "Rui"]}))
    ids = _ids(service)
    _drawn(service, service.people_merge(ids["Ana"], ids["Rui"]))
    service.identities_tag(_waiting(service)["Lake House"]["id"])
    service.identities_new(_waiting(service)["Teo"]["id"], name="Teo Cruz")
    for job in service.jobs_list():  # (they draw the pages)
        service.wait(job["id"], 120)
    service.box_reset(forget_names=forget)
    # What was answered of a tag is in the vault, which stays; who is who goes with the names, when they are to go.
    rest = {"Ana": "Ana", "Teo": "pending"} if forget else {"Ana": "Rui", "Teo": "Teo Cruz"}
    assert _whose(box) == {"Lake House": "tag", "Rui": "Rui", **rest}


def test_a_change_to_people_stands_while_the_videos_are_busy(
    service: Service, box: Box, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from qvideo.vault import Vault

    from caixa import vaults

    monkeypatch.setattr(vaults, "PATIENCE", 0.2)
    one = "(2010-06-05) 10-00-00 [Lake House].mp4"
    _home(service, videos(tmp_path / "one", one, people={one: ["Rui"]}))
    rui, lake = _ids(service)["Rui"], _waiting(service)["Lake House"]["id"]
    with Vault.open(box.root / "Video" / "Home Videos"):
        assert service.people_rename(rui, "Rui Alves")["person"]["name"] == "Rui Alves"
        with pytest.raises(
            ServiceError, match="in use just now"
        ):  # (an answer is kept in the vault, so it waits)
            service.identities_tag(lake)
    assert set(_file(box)) == {"Rui"} and _whose(box) == {
        "Rui": "Rui Alves",
        "Lake House": "pending",
    }
    service.people_rename(rui, "Rui Alves Pinto")
    assert _file(box) == {"Rui Alves Pinto": ({"Rui"}, _file(box)["Rui Alves Pinto"][1])}


def test_a_name_that_is_in_no_video_any_more_is_forgotten(
    service: Service, box: Box, tmp_path: Path
) -> None:
    from caixa.video import people

    one, two = "(2010-06-05) 10-00-00 [Lake Huose].mp4", "(2010-06-06) 10-00-00 [Teo].mp4"
    _home(service, videos(tmp_path / "one", one, two, people={one: ["Anna"]}))
    service.identities_new(_waiting(service)["Teo"]["id"], name="Teo")
    vault = box.root / "Video" / "Home Videos"
    for file in list(vault.rglob("*.mp4")):
        file.unlink()
    videos(vault / "2010", "(2010-06-05) 10-00-00 [Lake House].mp4")
    commands.scan(vault)
    people.follow(box)  # (or a job did, that draws the pages just now)
    assert _whose(box) == {"Lake House": "pending", "Teo": "Teo"} and set(_ids(service)) == {
        OWNER,
        "Teo",
    }


def test_the_command_line(
    service: Service, box: Box, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    from caixa.cli import main

    _home(service, videos(tmp_path / "one", "(2010-06-05) 10-00-00 [Lake House].mp4"))
    service.close()
    assert main(["identities", "names", "--source", "video_tag", "--box", str(box.root)]) == 0
    said = capsys.readouterr().out
    assert "Lake House  video_tag, 1 video  no match yet" in said
    assert main(["identities", "tag", said.split()[0], "--box", str(box.root)]) == 0
    assert _tags(box) == {"Lake House": ("subject", "owner")}
    # What a command changes is on the pages when it ends.
    assert (
        main(
            ["identities", "new", said.split()[0], "--kind", "organization", "--box", str(box.root)]
        )
        == 0
    )
    assert (box.root / "People" / "Lake House" / "Lake House.html").is_file()
