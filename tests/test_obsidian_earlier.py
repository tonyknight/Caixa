"""Earlier versions of a note, and the page of the notes as Caixa hands it out (Istanbul/Obsidian, D38, R13)."""

from __future__ import annotations

import http.client
import json
from pathlib import Path
from typing import Any, Iterator

import pytest
from note_box import bring, files, in_box, rows
from note_vaults import Repository, folder, write

from caixa.box import Box
from caixa.collectors.inputs import InputError
from caixa.obsidian import earlier
from caixa.service import Service, ServiceError
from caixa.web import CaixaServer


@pytest.fixture
def box(tmp_path: Path) -> Box:
    return Box.create(tmp_path / "box", "Maria's box")


@pytest.fixture
def made(tmp_path: Path) -> Repository:
    """A note that changes on three days, twice on one of them, and is moved on another."""
    made = Repository.new(tmp_path / "from" / "Boats")
    made.commit(
        "2020-05-01",
        "The boat",
        {"Boat.md": "---\ncolour: red\n---\nRed. See [[Lake]].\n", "Lake.md": "Cold.\n\n## North\n\nIce.\n"},
    )
    made.commit("2020-05-02", "Paint", {"Boat.md": "Half red.\n"})
    made.commit("2020-05-02", "More paint", {"Boat.md": "Blue, at [[Lake#North]] and [[Dock]].\n"})
    made.commit("2020-05-03", "Another note", {"Dock.md": "Wood.\n"})
    (made.at / "Things").mkdir()
    (made.at / "Boat.md").rename(made.at / "Things/Boat.md")
    made.commit("2020-06-01", "Moved")
    made.commit("2020-07-01", "Sold", {"Things/Boat.md": "Sold.\n", "Dock.md": None})
    return made


def test_the_days_on_which_a_note_changed_and_what_it_said(box: Box, made: Repository) -> None:
    bring(box, made.at)
    before = files(box.root)
    assert earlier.days(box, "Boats", "Things/Boat") == {
        "days": [
            {"day": "2020-07-01", "called": "Things/Boat", "now": True},
            {"day": "2020-05-02", "called": "Boat"},
            {"day": "2020-05-01", "called": "Boat"},
        ]
    }
    first = earlier.on(box, "Boats", "Things/Boat", "2020-05-01")
    assert "Red. See" in first["html"] and first["properties"] == [["colour", ["red"]]]
    assert first["links"] == [("Lake", "")] and first["called"] == "Boat"
    second = earlier.on(box, "Boats", "Things/Boat", "2020-05-02")  # (the last of that day)
    assert "Blue" in second["html"]
    assert second["links"] == [("Lake", "h0"), (-1, "Dock")]  # (the dock is no more)
    assert files(box.root) == before


def test_what_is_not_there_is_refused_in_words(box: Box, made: Repository, tmp_path: Path) -> None:
    bring(box, made.at)
    bring(box, folder(tmp_path / "My Vault"))
    for vault, note, day, said in (
        ("Boats", "Things/Boat", "2020-05-03", "Things/Boat did not change on 2020-05-03."),
        ("Boats", "Dock", "2020-05-03", "Dock is not in Boats."),
        ("Cars", "Boat", "2020-05-03", "There is no vault called Cars."),
        ("My Vault", "Letter", "2020-05-03", "The box has no history of My Vault."),
    ):
        with pytest.raises(InputError) as refused:
            earlier.on(box, vault, note, day)
        assert str(refused.value) == said


def test_after_an_update_the_new_history_is_read(box: Box, made: Repository) -> None:
    bring(box, made.at)
    assert len(earlier.days(box, "Boats", "Lake")["days"]) == 1
    made.commit("2020-08-01", "Warm", {"Lake.md": "Warm.\n"})
    bring(box, made.at)
    assert [one["day"] for one in earlier.days(box, "Boats", "Lake")["days"]] == ["2020-08-01", "2020-05-01"]


def test_a_vault_that_is_no_repository_any_more_keeps_its_versions(box: Box, made: Repository) -> None:
    bring(box, made.at)
    (made.at / ".git").rename(made.at.parent / "gone")
    write(made.at, {"Things/Boat.md": "Bought back.\n"})
    bring(box, made.at)
    assert rows(box, "SELECT kind FROM note_vaults") == [("folder",)]
    days = earlier.days(box, "Boats", "Things/Boat")["days"]
    assert [one["day"] for one in days] == ["2020-07-01", "2020-05-02", "2020-05-01"] and "now" not in days[0]
    assert "Sold." in earlier.on(box, "Boats", "Things/Boat", "2020-07-01")["html"]


def test_an_earlier_text_is_cleaned_as_every_note_is(box: Box, made: Repository) -> None:
    made.commit("2020-08-01", "Bad", {"Lake.md": "<script>ran = 1</script><img src=x onerror='ran = 1'>[a](javascript:ran=1)\n"})
    made.commit("2020-08-02", "Good", {"Lake.md": "Good.\n"})
    bring(box, made.at)
    html = earlier.on(box, "Boats", "Lake", "2020-08-01")["html"]
    assert not any(word in html for word in ("<script", "<img", "onerror=", 'href="javascript'))


# --- handed out by Caixa ---


@pytest.fixture(params=[False, True], ids=["to change", "to read"])
def server(box: Box, made: Repository, request: Any) -> Iterator[CaixaServer]:
    bring(box, made.at)
    service = Service(read_only=request.param)
    service.call("box.open", {"path": str(box.root)})
    server = CaixaServer(service)
    server.start()
    yield server
    server.stop()


def asked(server: CaixaServer, method: str, path: str, body: Any = None, **headers: str) -> tuple[int, dict[str, str], bytes]:
    link = http.client.HTTPConnection("127.0.0.1", server.port, timeout=10)
    link.request(method, path, None if body is None else json.dumps(body), {"Content-Type": "application/json", **headers})
    said = link.getresponse()
    try:
        return said.status, {name.lower(): value for name, value in said.getheaders()}, said.read()
    finally:
        link.close()


def test_the_page_is_handed_out_with_a_policy_of_its_own(server: CaixaServer, box: Box) -> None:
    status, headers, body = asked(server, "GET", "/box/Obsidian/index.html")
    own = f"http://127.0.0.1:{server.port}/box/Obsidian/.reader/"
    policy = dict(part.strip().split(" ", 1) for part in headers["content-security-policy"].split(";"))
    assert status == 200 and body == (box.root / "Obsidian/index.html").read_bytes()
    assert policy["script-src"] == own and policy["default-src"] == "'none'"
    assert policy["connect-src"] == f"http://127.0.0.1:{server.port}/api/caixa/rpc"
    for name in ("app/core.js", "app/katex/katex.min.css", "data/vaults.js"):
        assert asked(server, "GET", f"/box/Obsidian/.reader/{name}")[0] == 200, name
    # A page that is only beside it is let in no more than any other of the box.
    (box.root / "Obsidian/Boats/index.html").write_text("<script>1</script>")
    assert "sha256-" in asked(server, "GET", "/box/Obsidian/Boats/index.html")[1]["content-security-policy"]


def test_versions_are_asked_for_also_in_a_box_that_is_only_read(server: CaixaServer, box: Box) -> None:
    def ask(method: str, **params: str) -> dict[str, Any]:
        said = json.loads(asked(server, "POST", "/api/caixa/rpc", {"method": method, "params": params})[2])
        assert isinstance(said, dict)
        return said

    before = files(box.root / "Obsidian")
    days = ask("obsidian.versions", vault="Boats", note="Things/Boat")
    assert [one["day"] for one in days["result"]["days"]] == ["2020-07-01", "2020-05-02", "2020-05-01"]
    assert "Blue" in ask("obsidian.version", vault="Boats", note="Things/Boat", day="2020-05-02")["result"]["html"]
    wrong = ask("obsidian.version", vault="Boats", note="../../secret", day="2020-05-02")
    assert (wrong["ok"], wrong["error"]["kind"]) == (False, "not_found")
    assert files(box.root / "Obsidian") == before


def test_the_service_says_what_git_is_needed_for(box: Box, made: Repository, monkeypatch: pytest.MonkeyPatch) -> None:
    bring(box, made.at)
    service = Service()
    service.call("box.open", {"path": str(box.root)})
    monkeypatch.setattr("caixa.obsidian.git.installed", lambda: False)
    with pytest.raises(ServiceError, match="Git is not installed"):
        service.call("obsidian.versions", {"vault": "Boats", "note": "Lake"})
    assert in_box(box, "Boats").head()
