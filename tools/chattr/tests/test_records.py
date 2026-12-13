"""Normalized records get stable, deterministic IDs."""

from __future__ import annotations

from datetime import datetime, timezone

from chattr.records import ConversationRecord, MessageRecord, assign_ids

CONV = ConversationRecord(
    service="WhatsApp", source_id="WhatsApp Chat - Ana Costa", type="individual"
)


def msg(
    minute: int, body: str, sender: str = "Ana Costa", source_id: str | None = None
) -> MessageRecord:
    return MessageRecord(
        timestamp=datetime(2024, 3, 1, 14, minute, tzinfo=timezone.utc),
        sender=sender,
        body=body,
        source_id=source_id,
    )


def test_conversation_id_is_stable_and_service_prefixed() -> None:
    again = ConversationRecord(
        service="WhatsApp", source_id="WhatsApp Chat - Ana Costa", type="individual"
    )
    assert CONV.id == again.id
    assert CONV.id.startswith("whatsapp:")
    other = ConversationRecord(service="WhatsApp", source_id="Someone else", type="individual")
    assert other.id != CONV.id


def test_message_ids_are_deterministic() -> None:
    first = assign_ids(CONV, [msg(1, "Olá"), msg(2, "Tudo bem?")])
    second = assign_ids(CONV, [msg(1, "Olá"), msg(2, "Tudo bem?")])
    assert [m.id for m in first] == [m.id for m in second]
    assert len({m.id for m in first}) == 2


def test_genuine_repeats_get_distinct_ids() -> None:
    records = assign_ids(CONV, [msg(1, "ok"), msg(1, "ok"), msg(1, "ok")])
    assert len({m.id for m in records}) == 3


def test_overlapping_export_reuses_the_ids_of_the_overlap() -> None:
    older = assign_ids(CONV, [msg(1, "a"), msg(2, "b"), msg(3, "ok"), msg(3, "ok")])
    newer = assign_ids(CONV, [msg(3, "ok"), msg(3, "ok"), msg(4, "c")])
    assert {m.id for m in older} & {m.id for m in newer} == {older[2].id, older[3].id}


def test_source_message_ids_take_precedence() -> None:
    a = assign_ids(CONV, [msg(1, "hello", source_id="GUID-1")])[0]
    b = assign_ids(CONV, [msg(9, "edited text", source_id="GUID-1")])[0]
    assert a.id == b.id
    assert a.content_hash != b.content_hash


def test_content_hash_changes_with_the_body() -> None:
    a = assign_ids(CONV, [msg(1, "one")])[0]
    b = assign_ids(CONV, [msg(1, "two")])[0]
    assert a.content_hash != b.content_hash


def test_streaming_sha256_never_calls_read_bytes(tmp_path: Path, monkeypatch) -> None:
    import hashlib
    from pathlib import Path

    from chattr import blobs
    from chattr.parsers.google_voice_parser import GoogleVoiceParser
    from chattr.parsers.voicemail_parser import VoicemailParser
    from chattr.records import records_from_parser

    payload = (b"0123456789abcdef" * 80_000) + b"tail"  # > 1 MiB across chunks
    expected = hashlib.sha256(payload).hexdigest()
    sample = tmp_path / "clip.amr"
    sample.write_bytes(payload)

    def fail_read_bytes(_self: Path) -> bytes:
        raise AssertionError("Path.read_bytes() must not be called when hashing files")

    monkeypatch.setattr(Path, "read_bytes", fail_read_bytes)

    assert blobs.sha256_file(sample) == expected

    recs = records_from_parser(
        [
            {
                "timestamp": datetime(2024, 3, 1, 14, 0, tzinfo=timezone.utc),
                "author": "Ana Costa",
                "message": "audio",
                "attachment_path": str(sample),
                "attachment_name": "clip.amr",
            }
        ]
    )
    assert len(recs[0].attachments) == 1
    assert recs[0].attachments[0].sha256 == expected
    assert recs[0].attachments[0].size == len(payload)

    gv_store = tmp_path / "gv-store"
    gv_att = GoogleVoiceParser(attachments_dir=gv_store)._file(sample)
    assert gv_att.sha256 == expected
    assert gv_att.size == len(payload)
    assert gv_att.storage_path is not None
    with open(gv_store / gv_att.storage_path, "rb") as handle:
        assert handle.read() == payload
    assert GoogleVoiceParser(attachments_dir=None)._file(sample).sha256 == expected

    vm_store = tmp_path / "vm-store"
    vm_att = VoicemailParser(attachments_dir=vm_store)._attachment(sample)
    assert vm_att.sha256 == expected
    assert vm_att.size == len(payload)
    assert vm_att.storage_path is not None
    with open(vm_store / vm_att.storage_path, "rb") as handle:
        assert handle.read() == payload
    assert VoicemailParser(attachments_dir=None)._attachment(sample).sha256 == expected
