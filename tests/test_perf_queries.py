"""Query-count, SQLite limit, and streaming SHA-256 regression tests (PerfPhaseA ticket 20261210-03)."""

from __future__ import annotations

from pathlib import Path

import pytest

from caixa.box import Box
from caixa.documents import people as doc_people
from caixa.documents import records
from caixa.identities import authors as id_authors
from caixa.identities import names as id_names
from caixa.identities import tags as id_tags

NOW = "2026-12-10T00:00:00+00:00"


def test_sync_authors_and_tags_build_name_map_once_per_pass(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    box = Box.create(tmp_path / "Box", name="Sync")
    calls = 0
    real_names = doc_people._names

    def counted(master):
        nonlocal calls
        calls += 1
        return real_names(master)

    monkeypatch.setattr(doc_people, "_names", counted)

    with box.master() as master:
        master.add_person("Maria Costa", is_owner=True)
        for i in range(25):
            pid = master.add_person(f"Person {i:02d}")
            master.add_alias(pid, f"Alias {i:02d}", "name")
        for j in range(30):
            author = f"Unknown Author {j:02d}" if j % 2 else f"Person {j % 25:02d}"
            item_id, _ = records.save_document(
                master,
                records.DocumentRecord(
                    format="pdf",
                    original_filename=f"doc_{j}.pdf",
                    source_sha256=f"{j:064x}",
                    size=100,
                    file_path=f"Documents/PDF/2024/{author}/(2024-01-01) Doc {j}.pdf",
                    title=f"Doc {j}",
                    author=author,
                    date="2024-01-01",
                    date_precision="day",
                ),
                None,
            )
            org = f"(2024-01-01) Doc {j} ({author}) [Person {j % 25:02d}] [Tag{j:02d}].pdf"
            master.connection.execute(
                "INSERT INTO document_fields (item_id, field, value, source, state) "
                "VALUES (?, 'organized', ?, 'original_filename', 'applied')",
                (item_id, org),
            )
        master.commit()

        calls = 0
        id_authors.sync_authors(master)
        assert calls <= 1
        calls = 0
        id_tags.sync_tags(master)
        assert calls <= 1


def test_list_names_batches_queries_and_preserves_matching_semantics(tmp_path: Path) -> None:
    box = Box.create(tmp_path / "Box", name="Names")
    with box.master() as master:
        owner = master.add_person("Maria Costa", is_owner=True)
        p1 = master.add_person("Banco Atlântico")
        p2 = master.add_person("Ana Costa")
        master.add_alias(p2, "anacosta", "username", service="instagram")
        for i in range(35):
            pid = master.add_person(f"Extra Person {i:02d}")
            master.add_alias(pid, f"Extra Alias {i:02d}", "name")

        # Pending found names covering exact, username, suffix, close, shared-item, and unmatched
        entries = [
            ("Banco Atlântico", "author"),
            ("@anacosta", "follower"),
            ("Banco Atlântico SA", "author"),
            ("Ana", "author"),
            ("Totally Unknown Org", "author"),
            ("Pending Tag", "filename_tag"),
        ] + [(f"Unmatched Co {i:02d}", "author") for i in range(30)]
        for idx, (fname, src) in enumerate(entries):
            cur = master.connection.execute(
                "INSERT INTO found_names (name, normalized, source, status, created_at) "
                "VALUES (?, ?, ?, 'pending', ?)",
                (fname, f"norm-{idx}-{fname.casefold()}", src, NOW),
            )
            fid = int(cur.lastrowid or 0)
            item_id = f"pdf:{idx:064x}"
            master.connection.execute(
                "INSERT INTO items (id, type, collector, timestamp_utc, content_hash, file_path) "
                "VALUES (?, 'document', 'pdf', ?, ?, ?)",
                (item_id, NOW, f"h{idx}", f"Documents/PDF/2024/X/{idx}.pdf"),
            )
            master.connection.execute(
                "INSERT INTO documents (item_id, format, original_filename, source_sha256, size, "
                "created_at, updated_at) VALUES (?, 'pdf', ?, ?, 10, ?, ?)",
                (item_id, f"{idx}.pdf", f"{idx:064x}", NOW, NOW),
            )
            master.connection.execute(
                "INSERT INTO found_name_items (found_name_id, item_id, role) VALUES (?, ?, 'author')",
                (fid, item_id),
            )
            if fname == "Totally Unknown Org":
                master.connection.execute(
                    "INSERT INTO item_people (item_id, person_id, role) VALUES (?, ?, 'named')",
                    (item_id, p1),
                )
        # Ensure owner doesn't break anything
        assert owner > 0
        master.commit()

        queries: list[str] = []
        master.connection.set_trace_callback(queries.append)
        try:
            listed = id_names.list_names(master)
            followers = id_names.list_names(master, source="follower")
        finally:
            master.connection.set_trace_callback(None)

        by_name = {row["name"]: row for row in listed}
        assert by_name["Banco Atlântico"]["best"]["person_id"] == p1
        assert by_name["Banco Atlântico"]["best"]["sure"] is True
        assert by_name["Banco Atlântico SA"]["best"]["person_id"] == p1
        assert by_name["Banco Atlântico SA"]["best"]["sure"] is True
        assert by_name["Ana"]["best"]["person_id"] == p2
        assert by_name["Ana"]["best"]["reason"] == "close to it"
        assert by_name["Totally Unknown Org"]["best"]["person_id"] == p1
        assert "with it on 1 item" == by_name["Totally Unknown Org"]["best"]["reason"]
        assert followers[0]["best"]["person_id"] == p2
        assert followers[0]["best"]["reason"] == "the same name (username)"
        # Batched queries (not N+1 per person or per found name)
        assert len(queries) <= 20

        target_id = by_name["Banco Atlântico"]["id"]
        single = id_names.list_names(master, status=None, found_id=target_id)
        assert single == [by_name["Banco Atlântico"]]
        only_p1 = master.summary(person_id=p1)
        assert len(only_p1) == 1 and only_p1[0]["id"] == p1


def test_mail_import_handles_more_than_32766_positions(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from types import SimpleNamespace

    from caixa import summaries as _unused_summaries  # noqa: F401
    from caixa.collectors.base import RunResult
    from caixa.mail import index as mail_index
    from caixa.mail import records as mail_records
    from caixa.mail import write as mail_write
    from caixa.service import Service

    box = Box.create(tmp_path / "Box", name="BigMail")
    with box.master() as master:
        ana = master.add_person("Ana Costa")
        master.add_alias(ana, "ana@example.com", "email", service="Mail")
        master.commit()

    mbox = tmp_path / "big.mbox"
    mbox.write_bytes(b"")
    count = 33_500
    with mail_index.MailIndex.for_box(box) as idx:
        cur = idx.connection.execute(
            "INSERT INTO sources (path, member, kind, account, size, mtime_ns, status, mails) "
            "VALUES (?, '', 'original', 'Gmail', 100, 1, 'read', ?)",
            (str(mbox), count),
        )
        source_id = int(cur.lastrowid or 0)
        idx.connection.executemany(
            "INSERT INTO mails (source_id, position, offset, length, sha256, message_id, "
            "thread_key, date_utc, sender_address, sender_name, recipients, subject, by_owner) "
            "VALUES (?, ?, ?, 10, ?, ?, 't1', '2024-01-01T00:00:00+00:00', 'ana@example.com', "
            "'Ana Costa', '[]', 'Hello', 0)",
            [(source_id, p, p * 10, f"sha{p}", f"<m{p}@x>") for p in range(count)],
        )
        idx.connection.execute(
            "INSERT INTO senders (source_id, address, names, mails, size, first_utc, last_utc, "
            "owner_wrote, person, matched_by) VALUES (?, 'ana@example.com', '[\"Ana Costa\"]', ?, "
            "?, '2024-01-01', '2024-01-01', 0, 'Ana Costa', 'address')",
            (source_id, count, count * 10),
        )
        idx.connection.commit()

    queries: list[str] = []
    orig_init = mail_index.MailIndex.__init__

    def traced_init(self, path, read_only=False):
        orig_init(self, path, read_only=read_only)
        self.connection.set_trace_callback(queries.append)

    monkeypatch.setattr(mail_index.MailIndex, "__init__", traced_init)
    monkeypatch.setattr(mail_records, "chattr_database", lambda _box: tmp_path / "chattr.sqlite")
    monkeypatch.setattr(mail_write, "extract", lambda index, src, positions, target: target.write_bytes(b""))
    monkeypatch.setattr(
        mail_records, "record_mail", lambda master, db, acct, seen: {"new": len(seen)}
    )
    fake_collector = SimpleNamespace(run=lambda box, src, opts, prog: RunResult(inserted=count))
    service = Service(roots=[tmp_path])
    service.box_open(str(box.root))
    try:
        monkeypatch.setattr(service, "_collector", lambda _id: fake_collector)
        res = service._mail_import(
            box,
            {
                "id": 1,
                "source": str(mbox),
                "options": {"source": source_id, "translate": False, "summarize": False},
            },
            lambda _p: None,
        )
        assert res["mails"] == count
        assert res["recorded"] == count
        pos_queries = [q for q in queries if "position in (" in q.lower()]
        assert len(pos_queries) >= 67
        for q in pos_queries:
            inside = q.split("(", 1)[1].rsplit(")", 1)[0]
            assert inside.count(",") + 1 <= 500
    finally:
        service.close()


def test_summaries_pending_skips_reading_text_of_already_summarized_threads(tmp_path: Path) -> None:
    from caixa import summaries

    box = Box.create(tmp_path / "Box", name="Sum")
    with box.master() as master:
        master.connection.execute("INSERT INTO accounts (name) VALUES ('Gmail')")
        acc = int(master.connection.execute("SELECT id FROM accounts").fetchone()[0])
        for t in range(5):
            tkey = f"done-{t}"
            item_id = f"mail:done-{t}"
            master.connection.execute(
                "INSERT INTO items (id, type, collector, service, conversation, timestamp_utc, text, content_hash) "
                "VALUES (?, 'email', 'chattr', 'Mail', ?, ?, ?, 'h')",
                (item_id, tkey, NOW, f"Secret body of summarized thread {t}"),
            )
            master.connection.execute(
                "INSERT INTO mail (item_id, account_id, message_id, thread_key, date_utc, sender_address, subject) "
                "VALUES (?, ?, ?, ?, ?, 'ana@example.com', 'Subj')",
                (item_id, acc, f"<done-{t}@x>", tkey, NOW),
            )
            master.connection.execute(
                "INSERT INTO mail_threads (thread_key, account_id, subject, first_utc, last_utc, mails, "
                "summary, summary_hash) VALUES (?, ?, 'Subj', ?, ?, 1, 'Already summarized.', ?)",
                (tkey, acc, NOW, NOW, summaries.mails_hash([item_id])),
            )
        # One thread that still needs summarizing
        master.connection.execute(
            "INSERT INTO items (id, type, collector, service, conversation, timestamp_utc, text, content_hash) "
            "VALUES ('mail:todo-0', 'email', 'chattr', 'Mail', 'todo-0', ?, 'Pending body text', 'h')",
            (NOW,),
        )
        master.connection.execute(
            "INSERT INTO mail (item_id, account_id, message_id, thread_key, date_utc, sender_address, subject) "
            "VALUES ('mail:todo-0', ?, '<todo-0@x>', 'todo-0', ?, 'ana@example.com', 'Subj')",
            (acc, NOW),
        )
        master.connection.execute(
            "INSERT INTO mail_threads (thread_key, account_id, subject, first_utc, last_utc, mails, "
            "summary, summary_hash) VALUES ('todo-0', ?, 'Subj', ?, ?, 1, NULL, NULL)",
            (acc, NOW, NOW),
        )
        master.commit()

    # Check the SQL statements run inside summaries.pending
    queries: list[str] = []
    from caixa.master import Master as _Master

    orig_init = _Master.__init__

    def traced_init(self, path, read_only=False):
        orig_init(self, path, read_only=read_only)
        self._db.set_trace_callback(queries.append)

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(_Master, "__init__", traced_init)
        todo = summaries.pending(box)

    assert [t for t, _, _ in todo] == ["todo-0"]
    assert todo[0][2][0].text == "Pending body text"
    # Step 1 checks thread/item ids without fetching items.text for already-summarized threads
    assert any("items" not in q.lower() and "mail_threads" in q.lower() for q in queries)


def test_maintenance_rows_uses_grouped_aggregation_and_correct_counts(tmp_path: Path) -> None:
    from caixa.documents import maintenance

    box = Box.create(tmp_path / "Box", name="Maint")
    with box.master() as master:
        p1 = master.add_person("Ana Costa")
        master.set_category([p1], "family")
        item1, _ = records.save_document(
            master,
            records.DocumentRecord(
                format="pdf",
                original_filename="scan.pdf",
                source_sha256="a" * 64,
                size=100,
                pages=2,
                file_path="Documents/PDF/2024/Ana Costa/scan.pdf",
                title="Scan",
                author="Ana Costa",
                date="2024-03-01",
                date_precision="day",
                ocr_status="needs_ocr",
                ai_status="pending",
            ),
            None,
        )
        records.set_pages(
            master,
            item1,
            [
                records.PageText(1, "hello", page_class="needs_ocr"),
                records.PageText(2, "world!", page_class="text", quality={"poor": True}),
            ],
        )
        records.set_tags(master, item1, ["Health", "Taxes"], "user_verified")
        records.add_field(master, item1, "named_only", "1", "user_verified")
        master.connection.execute(
            "INSERT INTO chunks (item_id, text, embedding) VALUES (?, 'chunk', zeroblob(4))",
            (item1,),
        )
        master.connection.execute(
            "INSERT INTO document_runs (item_id, stage, result, at) VALUES (?, 'enrich', '{}', ?)",
            (item1, NOW),
        )
        master.connection.execute(
            "UPDATE authors SET person_id = ? WHERE name = 'Ana Costa'", (p1,)
        )
        master.commit()

        queries: list[str] = []
        master.connection.set_trace_callback(queries.append)
        try:
            rows = maintenance._rows(master)
        finally:
            master.connection.set_trace_callback(None)

        assert len(rows) == 1
        assert rows[0]["ocr_pages"] == 2
        assert rows[0]["characters"] == 11
        assert rows[0]["embedded"] == 1
        assert rows[0]["named"] == 1
        assert rows[0]["read"] == 1
        assert sorted(rows[0]["tags"]) == ["health", "taxes"]
        # Grouped aggregation instead of scalar correlated subqueries in SELECT list
        sql_lower = queries[0].lower()
        assert "group by" in sql_lower


def test_unpack_streams_sha256_without_read_bytes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import hashlib
    import zipfile

    from caixa.collectors import inputs

    archive = tmp_path / "export.zip"
    with zipfile.ZipFile(archive, "w") as bundle:
        bundle.writestr("chat/message.txt", "hello world\n" * 1024)
    with open(archive, "rb") as handle:
        expected_prefix = hashlib.sha256(handle.read()).hexdigest()[:10]

    def fail_read_bytes(_self: Path) -> bytes:
        raise AssertionError("unpack should stream SHA-256 rather than calling Path.read_bytes()")

    monkeypatch.setattr(Path, "read_bytes", fail_read_bytes)
    out = inputs.unpack(archive, tmp_path / "work")
    assert out.name == f"export-{expected_prefix}"
    assert (out / "chat" / "message.txt").is_file()
