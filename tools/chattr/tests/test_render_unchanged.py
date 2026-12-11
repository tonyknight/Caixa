"""Only pages whose content changed are written again; the rest are left as they are."""

from __future__ import annotations

import time
from pathlib import Path

import pytest

from chattr import pages
from chattr.database_manager import DatabaseManager
from chattr.render import Renderer


def _roots(archive) -> list[Path]:
    outputs = archive.root / "Output"
    return [archive.media, outputs / "Voicemail" / "Attachments",
            outputs / "GoogleVoice" / "Attachments", outputs / "Mail" / "Attachments"]  # fmt: skip


def _draw(archive, out: Path, **options: object) -> list[Path]:
    with DatabaseManager(archive.database) as db:
        return pages.render_pages(
            Renderer(db), out, _roots(archive), pages_list=out / "pages.json", **options
        )


def _times(out: Path) -> dict[str, int]:
    return {p.relative_to(out).as_posix(): p.stat().st_mtime_ns for p in out.rglob("*.html")}


def _bytes(out: Path) -> dict[str, bytes]:
    return {p.relative_to(out).as_posix(): p.read_bytes() for p in out.rglob("*.html")}


@pytest.mark.parametrize(
    "options", [{}, {"workers": 2, "parallel_from": 0}], ids=["here", "workers"]
)
def test_a_second_run_rewrites_only_the_index(full_archive, tmp_path: Path, options: dict) -> None:
    out = tmp_path / "out"
    _draw(full_archive, out, **options)
    before, content = _times(out), _bytes(out)
    time.sleep(0.02)
    written = _draw(full_archive, out, **options)
    after = _times(out)
    assert {p for p in after if after[p] != before[p]} == {"index.html"}
    assert _bytes(out) == content
    assert len(written) == len(before)  # (still every page, for the list of what the box holds)
    assert (out / "pages.fingerprints.json").is_file()


def test_a_changed_message_rewrites_its_page_only(full_archive, tmp_path: Path) -> None:
    out, full = tmp_path / "out", tmp_path / "full"
    _draw(full_archive, out)
    before = _times(out)
    with DatabaseManager(full_archive.database) as db:
        message_id, conversation = db.connection.execute(
            "SELECT m.id, c.id FROM messages m JOIN conversations c ON c.id = m.conversation_id "
            "WHERE c.type != 'group' AND m.body IS NOT NULL AND c.service != 'Mail' LIMIT 1"
        ).fetchone()
        old = db.connection.execute(
            "SELECT body FROM messages WHERE id = ?", (message_id,)
        ).fetchone()[0]
        db.connection.execute(
            "UPDATE messages SET body = ? WHERE id = ?", ("A changed line", message_id)
        )
        db.commit()
    try:
        time.sleep(0.02)
        _draw(full_archive, out)
        after = _times(out)
        changed = {p for p in after if after[p] != before[p]} - {"index.html"}
        assert len(changed) == 1
        assert "A changed line" in (out / changed.pop()).read_text(encoding="utf-8")
        _draw(full_archive, full)  # the same as drawing everything afresh
        assert _bytes(out) == _bytes(full)
    finally:
        with DatabaseManager(full_archive.database) as db:
            db.connection.execute("UPDATE messages SET body = ? WHERE id = ?", (old, message_id))
            db.commit()


def test_a_page_gone_or_changed_on_disk_is_written_again(full_archive, tmp_path: Path) -> None:
    out = tmp_path / "out"
    _draw(full_archive, out)
    content = _bytes(out)
    gone, edited = sorted(p for p in content if p != "index.html")[:2]
    (out / gone).unlink()
    (out / edited).write_text("edited by hand", encoding="utf-8")
    _draw(full_archive, out)
    assert _bytes(out) == content


def test_new_templates_rewrite_every_page(
    full_archive, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    out = tmp_path / "out"
    _draw(full_archive, out)
    before = _times(out)
    time.sleep(0.02)
    monkeypatch.setattr(pages, "templates_fingerprint", lambda: "other templates")
    _draw(full_archive, out)
    after = _times(out)
    assert all(after[p] != before[p] for p in before)


def test_v2_fingerprints_skip_building_page_contexts_and_upgrade_from_v1(
    full_archive, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import json

    out = tmp_path / "out"
    _draw(full_archive, out)

    raw_fps = json.loads((out / "pages.fingerprints.json").read_text(encoding="utf-8"))
    assert raw_fps
    assert all(isinstance(v[0], str) and v[0].startswith("v2:") for v in raw_fps.values())

    def forbid_render(*_args: object, **_kwargs: object) -> str:
        raise AssertionError("Unchanged pages must not invoke _message_page or _mail_page")

    with monkeypatch.context() as mp:
        mp.setattr(pages, "_message_page", forbid_render)
        mp.setattr(pages, "_mail_page", forbid_render)
        _draw(full_archive, out)

    # Legacy v1 fingerprints (no "v2:" prefix) trigger a clean one-time redraw and upgrade
    legacy_fps = {k: ["legacy-v1-hash", v[1], v[2]] for k, v in raw_fps.items()}
    (out / "pages.fingerprints.json").write_text(json.dumps(legacy_fps), encoding="utf-8")
    before = _times(out)
    time.sleep(0.02)
    _draw(full_archive, out)
    after = _times(out)
    assert all(after[p] != before[p] for p in before)
    upgraded = json.loads((out / "pages.fingerprints.json").read_text(encoding="utf-8"))
    assert all(v[0].startswith("v2:") for v in upgraded.values())


def test_v2_invalidation_across_all_inputs_matches_fresh_render(
    full_archive, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    out, fresh = tmp_path / "out", tmp_path / "fresh"
    # Verify _message_page calls relations.related only once per page
    orig_related = pages._Relations.related
    related_calls = 0

    def counted_related(self, spec, up):
        nonlocal related_calls
        related_calls += 1
        return orig_related(self, spec, up)

    monkeypatch.setattr(pages._Relations, "related", counted_related)
    with DatabaseManager(full_archive.database) as db:
        r = Renderer(db)
        expected_non_mail = sum(1 for p in r.pages if p.kind != "mail")
        pages.render_pages(r, out, _roots(full_archive), pages_list=out / "pages.json")
    # Fingerprint calls once + _message_page once => at most 2 * expected_non_mail (not 3x!)
    assert related_calls <= 2 * expected_non_mail

    # 1. Category (identity) and page_links (including Social source) invalidate only that person
    _draw(
        full_archive,
        out,
        categories={"Ana Costa": "family"},
        page_links={
            "Ana Costa": [
                {
                    "group": "Facebook",
                    "source": "Facebook",
                    "links": [{"label": "Post", "href": "Documents/p.html", "note": "", "date": "2024-03-01"}],
                }
            ]
        },
        summaries={"nonexistent-thread": ("Summary text", "test-model")},
    )
    _draw(
        full_archive,
        fresh,
        categories={"Ana Costa": "family"},
        page_links={
            "Ana Costa": [
                {
                    "group": "Facebook",
                    "source": "Facebook",
                    "links": [{"label": "Post", "href": "Documents/p.html", "note": "", "date": "2024-03-01"}],
                }
            ]
        },
        summaries={"nonexistent-thread": ("Summary text", "test-model")},
    )
    assert _bytes(out) == _bytes(fresh)

    # 2. Removing page_links invalidates cleanly back
    before = _times(out)
    time.sleep(0.02)
    _draw(full_archive, out)
    after = _times(out)
    changed = {p for p in after if after[p] != before[p]} - {"index.html"}
    assert changed == {"People/Ana Costa/Ana Costa.html"}
    _draw(full_archive, fresh)
    assert _bytes(out) == _bytes(fresh)


def test_v2_invalidation_handles_reactions_summaries_replies_and_playable_copies(
    full_archive, tmp_path: Path
) -> None:
    import shutil
    from types import SimpleNamespace

    db_copy = tmp_path / "archive.sqlite"
    shutil.copy2(full_archive.database, db_copy)
    copy_root = tmp_path / "copy"
    copy_media = copy_root / "Media"
    copy_media.mkdir(parents=True)
    archive = SimpleNamespace(root=tmp_path, media=copy_media, database=db_copy)

    out, fresh = tmp_path / "out", tmp_path / "fresh"
    _draw(archive, out)
    _draw(archive, fresh)
    assert _bytes(out) == _bytes(fresh)

    # 1. Handle rename invalidates affected pages
    with DatabaseManager(db_copy) as db:
        hid, old_name = db.connection.execute(
            "SELECT h.id, h.display_name FROM handles h JOIN messages m ON m.sender_handle_id = h.id "
            "WHERE h.person IS NOT NULL LIMIT 1"
        ).fetchone()
        db.connection.execute("UPDATE handles SET display_name = 'Renamed Sender' WHERE id = ?", (hid,))
        # 2. Add a reaction on one message
        mid = db.connection.execute(
            "SELECT m.id FROM messages m JOIN conversations c ON c.id = m.conversation_id "
            "WHERE c.service != 'Mail' LIMIT 1"
        ).fetchone()[0]
        db.connection.execute(
            "INSERT INTO reactions (message_id, sender_handle_id, type, emoji, action) "
            "VALUES (?, ?, 'Reaction', '❤️', 'added')",
            (mid, hid),
        )
        # 3. Update translation on another message
        mid2 = db.connection.execute(
            "SELECT m.id FROM messages m JOIN conversations c ON c.id = m.conversation_id "
            "WHERE c.service != 'Mail' AND m.id != ? LIMIT 1",
            (mid,),
        ).fetchone()[0]
        db.connection.execute(
            "UPDATE messages SET translation = 'Translated line' WHERE id = ?", (mid2,)
        )
        # 4. Playable copy appears for an unplayable attachment (if any) or add an attachment file
        att = db.connection.execute(
            "SELECT message_id, storage_path FROM attachments WHERE storage_path IS NOT NULL LIMIT 1"
        ).fetchone()
        if att:
            rel = att[1]
            dest = copy_media / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(b"fake-media-bytes")
        db.commit()

    _draw(archive, out)
    _draw(archive, fresh)
    assert _bytes(out) == _bytes(fresh)

    # 5. Add a mail summary (with fake/existing thread key if present) -> byte-identical to fresh
    with DatabaseManager(db_copy) as db:
        mail_thread = db.connection.execute(
            "SELECT source_id FROM conversations WHERE service = 'Mail' LIMIT 1"
        ).fetchone()
    if mail_thread:
        summaries = {mail_thread[0]: ("A concise mail summary.", "gpt-test")}
        _draw(archive, out, summaries=summaries)
        _draw(archive, fresh, summaries=summaries)
        assert _bytes(out) == _bytes(fresh)
