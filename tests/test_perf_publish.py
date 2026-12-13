"""Performance invariants for Ticket 5: single-pass publish, single mail-import publish, SQLite _stats."""

from __future__ import annotations

from pathlib import Path

import pytest

from caixa import settings as box_settings
from caixa.box import Box
from caixa.collectors import chattr as chattr_mod
from caixa.documents import pages as doc_pages
from caixa.documents import records


def test_commands_publish_returns_message_pages_and_respects_draw_index_false(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from chattr import commands, render
    from chattr.config import Settings
    from chattr.database_manager import DatabaseManager
    from chattr.records import ConversationRecord, MessageRecord
    from datetime import datetime, timezone

    root = tmp_path / "chattr"
    out = tmp_path / "out"
    s = chattr_mod.WhatsApp()._settings(root)
    db_path = commands.central_database(s)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with DatabaseManager(db_path) as db:
        db.upsert(
            ConversationRecord(service="WhatsApp", source_id="c1", type="individual", name="Ana"),
            [
                MessageRecord(
                    timestamp=datetime(2024, 3, 1, 10, 0, tzinfo=timezone.utc),
                    sender="Ana",
                    body="Olá",
                )
            ],
        )
        db.commit()

    # Existing index.html should NOT be deleted by _forget_old_pages when draw_index=False
    out.mkdir(parents=True, exist_ok=True)
    index_file = out / "index.html"
    index_file.write_text("stale-index", encoding="utf-8")

    pub = commands.publish(s, out=out, pages_list=tmp_path / "pages.json", draw_index=False)
    assert pub is not None
    assert pub.page_count >= 1
    assert len(pub.message_pages) == 1
    assert pub.renderer is not None
    assert index_file.read_text(encoding="utf-8") == "stale-index"

    orig_init = render.Renderer.__init__
    renderer_calls = 0

    def counted_init(self, db):
        nonlocal renderer_calls
        renderer_calls += 1
        orig_init(self, db)

    monkeypatch.setattr(render.Renderer, "__init__", counted_init)
    rendered_index = commands.publish_index(s, out=out, renderer=pub.renderer)
    assert rendered_index == index_file
    assert "stale-index" not in rendered_index.read_text(encoding="utf-8")
    assert renderer_calls == 0


def test_chattr_publish_builds_renderer_and_draws_documents_once(
    tmp_path: Path, fixture_family, monkeypatch: pytest.MonkeyPatch
) -> None:
    from datetime import datetime, timezone

    from chattr import commands, render
    from chattr.database_manager import DatabaseManager
    from chattr.records import ConversationRecord, MessageRecord

    box = Box.create(tmp_path / "Box", name="SinglePass")
    box_settings.save(box, {"workers": 1})
    with box.master() as master:
        records.save_document(
            master,
            records.DocumentRecord(
                format="pdf",
                original_filename="note.pdf",
                source_sha256="b" * 64,
                size=100,
                pages=1,
                file_path="Documents/PDF/2024/Unknown/note.pdf",
                title="Note",
                date="2024-03-01",
                date_precision="day",
            ),
            None,
        )
        master.commit()

    collector = chattr_mod.WhatsApp()
    work = collector._settings(box.work_dir("chattr"))
    with DatabaseManager(commands.central_database(work)) as db:
        db.upsert(
            ConversationRecord(service="WhatsApp", source_id="ana", type="individual", name="Ana Costa"),
            [
                MessageRecord(
                    timestamp=datetime(2024, 3, 1, 10, 0, tzinfo=timezone.utc),
                    sender="Ana Costa",
                    body="Hi",
                )
            ],
        )
        db.commit()

    orig_init = render.Renderer.__init__
    renderer_calls = 0

    def counted_init(self, db):
        nonlocal renderer_calls
        renderer_calls += 1
        orig_init(self, db)

    orig_draw_docs = doc_pages.draw_documents
    doc_calls = 0

    def counted_draw_docs(b):
        nonlocal doc_calls
        doc_calls += 1
        return orig_draw_docs(b)

    monkeypatch.setattr(render.Renderer, "__init__", counted_init)
    monkeypatch.setattr(doc_pages, "draw_documents", counted_draw_docs)

    res = collector._publish(box, work, lambda _p: None)
    assert res.pages == 1
    assert renderer_calls == 1
    assert doc_calls == 1
    assert (box.root / "index.html").is_file()


def _write_test_mbox(path: Path) -> None:
    import email.message
    import mailbox

    box_file = mailbox.mbox(path)
    try:
        m = email.message.EmailMessage()
        m["From"] = "Ana Costa <ana@example.com>"
        m["To"] = "Maria Costa <maria@example.com>"
        m["Subject"] = "Summer lunch"
        m["Message-ID"] = "<perf-1@example.com>"
        m["Date"] = "Fri, 01 Mar 2024 12:00:00 +0000"
        m.set_content("Hi Maria, shall we meet next Saturday for lunch in Sintra?")
        box_file.add(m)
        box_file.flush()
    finally:
        box_file.close()


def test_mail_import_with_summaries_and_cancellation_publishes_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from stub_server import StubServer

    from caixa import summaries
    from caixa.service import JobCancelled, Service

    srv = StubServer()
    srv.reply = {
        "choices": [
            {
                "message": {
                    "content": (
                        "Ana wrote to Maria suggesting lunch next Saturday in Sintra and asking "
                        "whether she would like to meet there together as planned earlier."
                    )
                }
            }
        ]
    }
    try:
        box_root = tmp_path / "Box"
        mbox = tmp_path / "family.mbox"
        _write_test_mbox(mbox)

        svc = Service(roots=[tmp_path])
        svc.box_create(str(box_root), name="MailBox", owner="Maria Costa")
        svc.call(
            "settings.set",
            {
                "values": {
                    "summaries.enabled": True,
                    "summaries.provider": "endpoint",
                    "summaries.endpoint": srv.endpoint,
                    "summaries.model": "test-model",
                }
            },
        )
        try:
            publish_calls = 0
            orig_publish = chattr_mod._Chattr._publish

            def counted_publish(self, b, s, progress):
                nonlocal publish_calls
                publish_calls += 1
                return orig_publish(self, b, s, progress)

            monkeypatch.setattr(chattr_mod._Chattr, "_publish", counted_publish)

            read_job = svc.wait(
                svc.call("mail.read", {"source": str(mbox), "account": "Gmail"})["id"], timeout=60
            )
            src_id = int(read_job["result"]["sources"][0]["source_id"])
            svc.call("mail.choose", {"source": src_id, "addresses": ["ana@example.com"]})
            done = svc.wait(svc.call("mail.import", {"source": src_id})["id"], timeout=120)
            assert done["status"] == "done", done["error"]
            assert done["result"]["summaries"]["written"] == 1
            assert publish_calls == 1
            ana_page = (box_root / "People" / "Ana Costa" / "Ana Costa.html").read_text(
                encoding="utf-8"
            )
            assert "Summary written by test-model" in ana_page
        finally:
            svc.close()

        # Cancellation during summarize must still publish once
        box2 = tmp_path / "Box2"
        svc2 = Service(roots=[tmp_path])
        svc2.box_create(str(box2), name="MailBox2", owner="Maria Costa")
        svc2.call(
            "settings.set",
            {
                "values": {
                    "summaries.enabled": True,
                    "summaries.provider": "endpoint",
                    "summaries.endpoint": srv.endpoint,
                    "summaries.model": "test-model",
                }
            },
        )
        try:
            cancel_publish_calls = 0

            def counted_publish2(self, b, s, progress):
                nonlocal cancel_publish_calls
                cancel_publish_calls += 1
                return orig_publish(self, b, s, progress)

            def cancel_summaries(*_a: object, **_k: object) -> dict[str, object]:
                raise JobCancelled("stopped")

            monkeypatch.setattr(chattr_mod._Chattr, "_publish", counted_publish2)
            monkeypatch.setattr(summaries, "run", cancel_summaries)
            read_job = svc2.wait(
                svc2.call("mail.read", {"source": str(mbox), "account": "Gmail"})["id"], timeout=60
            )
            src_id = int(read_job["result"]["sources"][0]["source_id"])
            svc2.call("mail.choose", {"source": src_id, "addresses": ["ana@example.com"]})
            done2 = svc2.wait(svc2.call("mail.import", {"source": src_id})["id"], timeout=120)
            assert done2["status"] == "done", done2["error"]
            assert cancel_publish_calls == 1
            assert (box2 / "People" / "Ana Costa" / "Ana Costa.html").is_file()
        finally:
            svc2.close()
    finally:
        srv.close()
