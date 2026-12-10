"""The shape every social reader produces (Social, ticket 20261210-03, D7, D18)."""

from __future__ import annotations

from pathlib import Path

from caixa.social.model import Album, Export, Media, Post, seconds, without_ips


def _media(source_id: str, created: int | None = None) -> Media:
    return Media(platform="facebook", source_id=source_id, uri=f"m/{source_id}.jpg",
                 path=Path(f"/x/m/{source_id}.jpg"), kind="photo", created=created)  # fmt: skip


def _post(source_id: str, when: int, media: list[str]) -> Post:
    return Post(platform="facebook", source_id=source_id, kind="post", timestamp=when, media=media)


def test_timestamps_in_seconds_or_milliseconds() -> None:
    assert seconds(1467678600) == 1467678600
    assert seconds(1467678600123) == 1467678600  # over 10^12: milliseconds
    assert seconds("1467678600") == 1467678600
    assert seconds(None) is None and seconds("") is None and seconds("soon") is None


def test_ip_addresses_are_taken_out_of_metadata() -> None:
    metadata = {"photo_metadata": {"exif_data": [
        {"upload_ip": "192.0.2.10", "taken_timestamp": 1, "latitude": 44.2},
        {"ip_address": "192.0.2.11"}, {"source_type": "library"}]}}  # fmt: skip
    assert without_ips(metadata) == {"photo_metadata": {"exif_data": [
        {"taken_timestamp": 1, "latitude": 44.2}, {"source_type": "library"}]}}  # fmt: skip
    assert "192.0.2" not in str(without_ips(metadata))


def test_a_pictures_date_is_its_earliest_posts() -> None:
    """D7: always the post's date (the export's taken time is not trusted over it); the earliest
    post when several show the picture; its own creation time when no post shows it."""
    export = Export(platform="facebook", roots=[Path("/x")])
    export.media = {m.source_id: m for m in (_media("a", 900), _media("b", 950), _media("c", 1000))}
    export.posts = [_post("p2", 2000, ["a"]), _post("p1", 1500, ["a", "b"])]
    export.albums = [Album(platform="facebook", source_id="Mobile_1", name="Mobile uploads",
                           kind="album", media=["a", "c"])]  # fmt: skip
    assert export.dates() == {"a": 1500, "b": 1500, "c": 1000}


def test_what_an_export_holds_is_counted() -> None:
    export = Export(platform="facebook", roots=[Path("/x")])
    export.media = {"a": _media("a"), "v": Media(platform="facebook", source_id="v", uri="v.mp4",
                                                 path=Path("/x/v.mp4"), kind="video")}  # fmt: skip
    export.left_out.update({"status": 2, "link": 1})
    assert export.pictures() == ["a"] and export.videos() == ["v"]
    assert dict(export.left_out) == {"status": 2, "link": 1}
