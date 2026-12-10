"""The Facebook and Instagram importers (Social, ticket 20261210-06, R4, D9): through Caixa's service
and its command line, as a person uses them."""

from __future__ import annotations

import hashlib
import sqlite3
from pathlib import Path
from typing import Any, Iterator

import pytest

from caixa import cli
from caixa.collectors.base import Cancelled, Progress
from caixa.service import Service
from fixtures import family
from social_family import SocialFamily

OFF = {"import_messages": False}


@pytest.fixture
def service(tmp_path: Path) -> Iterator[Service]:
    made = Service(roots=[tmp_path])
    made.box_create(str(tmp_path / "Box"), name="Our box", owner=family.OWNER.name)
    yield made
    made.close()


def _import(service: Service, collector: str, source: Path, options: dict[str, Any] | None = None) -> dict[str, Any]:
    job = service.import_start(collector, str(source), options or {})
    done = service.wait(job["id"], 300)
    assert done["status"] == "done", done["error"]
    return done


def _db(tmp_path: Path) -> sqlite3.Connection:
    return sqlite3.connect(tmp_path / "Box" / ".caixa" / "caixa.sqlite")


def _count(tmp_path: Path, sql: str) -> int:
    with _db(tmp_path) as db:
        return int(db.execute(sql).fetchone()[0])


def _state(tmp_path: Path) -> dict[str, Any]:
    box = tmp_path / "Box"
    files = {p.relative_to(box).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
             for p in sorted(box.rglob("*")) if p.is_file() and ".caixa" not in p.relative_to(box).parts}  # fmt: skip
    with _db(tmp_path) as db:
        rows = {t: db.execute(f"SELECT * FROM {t} ORDER BY 1").fetchall()
                for t in ("items", "social_posts", "social_media", "social_albums", "social_connections")}  # fmt: skip
    return {"files": files, **rows}


def test_both_importers_are_offered(service: Service) -> None:
    offered = {c["id"]: c for c in service.collectors_list()}
    for key, name in (("facebook", "Facebook"), ("instagram", "Instagram")):
        info = offered[key]
        assert info["name"] == name and set(info["inputs"]) == {"file", "folder", "zip"}
        assert "Download your information" in info["how_to_export"] and "JSON" in info["how_to_export"]
        messages = info["options_schema"]["properties"]["import_messages"]
        assert messages["type"] == "boolean" and messages["default"] is True


def test_a_preview_says_what_is_kept_and_left_out(service: Service, social_family: SocialFamily, tmp_path: Path) -> None:
    held = social_family.expected["facebook"]
    preview = service.import_preview("facebook", str(social_family.facebook_zip), {})
    assert preview["items"] == held.posts and preview["conversations"] == held.threads
    text = "\n".join(preview["warnings"])
    assert f"{held.pictures} pictures" in text and f"{held.videos} videos" in text
    assert "3 status updates" in text and "1 link-share" in text and "1 reshare" in text
    assert "2 posts on other people's profiles or pages" in text
    assert "1 message thread" in text
    assert preview["first"] and preview["first"].startswith("2015")  # the oldest picture's date
    assert not (tmp_path / "Box" / "Social").exists()
    assert _count(tmp_path, "SELECT COUNT(*) FROM items") == 0
    quiet = service.import_preview("facebook", str(social_family.facebook), OFF)
    assert quiet["conversations"] == 0 and "message thread" not in "\n".join(quiet["warnings"])


def test_an_import_files_and_stores_everything(service: Service, social_family: SocialFamily, tmp_path: Path) -> None:
    held = social_family.expected["facebook"]
    done = _import(service, "facebook", social_family.facebook_zip, OFF)
    assert done["result"]["inserted"] == held.posts + held.pictures + held.videos
    social = tmp_path / "Box" / "Social" / "Facebook"
    assert len([p for p in social.rglob("*") if p.is_file() and p.suffix != ".html"]) == held.pictures + held.videos
    assert _count(tmp_path, "SELECT COUNT(*) FROM items WHERE collector = 'facebook' AND type = 'post'") == held.posts
    assert _count(tmp_path, "SELECT COUNT(*) FROM items WHERE collector = 'chattr'") == 0  # messages off
    assert _count(tmp_path, "SELECT COUNT(*) FROM imports WHERE collector = 'facebook'") == 1


def test_importing_again_and_the_newer_export(service: Service, social_family: SocialFamily, tmp_path: Path) -> None:
    _import(service, "facebook", social_family.facebook, OFF)
    again = _import(service, "facebook", social_family.facebook, OFF)
    assert again["result"]["inserted"] == 0 and again["result"]["updated"] == 0
    preview = service.import_preview("facebook", str(social_family.facebook_newer), OFF)
    assert "2 new posts" in "\n".join(preview["warnings"])
    newer = _import(service, "facebook", social_family.facebook_newer, OFF)
    assert newer["result"]["inserted"] == 4 and newer["result"]["updated"] == 1


def test_with_messages_on_the_threads_come_too(service: Service, social_family: SocialFamily, tmp_path: Path) -> None:
    done = _import(service, "facebook", social_family.facebook)
    assert _count(tmp_path, "SELECT COUNT(*) FROM items WHERE collector = 'chattr'") > 0
    assert done["result"]["inserted"] > social_family.expected["facebook"].posts
    assert (tmp_path / "Box" / "index.html").is_file()  # the Messenger import draws the index


def test_undo_puts_the_box_back(service: Service, social_family: SocialFamily, tmp_path: Path) -> None:
    empty = _state(tmp_path)
    _import(service, "facebook", social_family.facebook, OFF)
    assert (tmp_path / "Box" / ".data" / "social").is_dir()
    undone = service.wait(service.import_undo()["id"], 300)
    assert undone["status"] == "done"
    assert _state(tmp_path) == empty
    assert not list((tmp_path / "Box" / "Social").rglob("*.*")) if (tmp_path / "Box" / "Social").exists() else True


def test_instagram(service: Service, social_family: SocialFamily, tmp_path: Path) -> None:
    held = social_family.expected["instagram"]
    done = _import(service, "instagram", social_family.instagram_zip, OFF)
    assert done["result"]["inserted"] == held.posts + held.stories + held.archived + held.pictures + held.videos
    assert (tmp_path / "Box" / "Social" / "Instagram" / "Photos" / "Stories").is_dir()


def test_the_wrong_export_is_named_in_the_preview(service: Service, social_family: SocialFamily) -> None:
    from caixa.service import ServiceError

    with pytest.raises(ServiceError, match="Instagram export"):
        service.import_preview("facebook", str(social_family.instagram), OFF)


def test_cancelling_stops_cleanly(social_family: SocialFamily, tmp_path: Path) -> None:
    from caixa.box import Box
    from caixa.collectors.social import Facebook

    box = Box.create(tmp_path / "Quiet", name="Quiet")

    def stop(step: Progress) -> None:
        if step.stage == "filing" and step.current:
            raise Cancelled()

    with pytest.raises(Cancelled):
        Facebook().run(box, social_family.facebook, {"import_messages": False, "workers": 2}, stop)
    with box.master(read_only=True) as master:
        assert master.connection.execute("SELECT COUNT(*) FROM items").fetchone()[0] == 0
    staged = box.root / ".caixa" / "work" / "social"
    assert not [p for p in staged.rglob("*") if p.is_file()]


def test_the_command_line(social_family: SocialFamily, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    box = tmp_path / "Cli"
    assert cli.main(["box", "create", str(box), "--owner", family.OWNER.name]) == 0
    capsys.readouterr()
    code = cli.main(["import", "facebook", str(social_family.facebook_zip), "--box", str(box),
                     "-o", "import_messages=false"])  # fmt: skip
    out = capsys.readouterr().out
    held = social_family.expected["facebook"]
    assert code == 0 and f"{held.posts + held.pictures + held.videos} new" in out
    assert (box / "Social" / "Facebook" / "Photos" / "Mobile uploads").is_dir()
