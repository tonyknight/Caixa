"""A family of made-up audio files: tones, by people and shows that do not exist.

Each file is written with its raw tags, and beside them stands what qaudio should make of it: the
values it gives (`gives`), and its place in a vault (`place`). Nothing here is real.
"""

from __future__ import annotations

import io
import shutil
import struct
import subprocess
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from mutagen import aiff, asf, flac, id3, mp4, oggopus, oggvorbis, wave
from PIL import Image

LANTERNS = "The Paper Lanterns"

# Numbers such as MusicBrainz gives, made up.
ID = {
    "Rui Prado": "11111111-aaaa-4aaa-8aaa-000000000001",
    "Ana Reis": "11111111-aaaa-4aaa-8aaa-000000000002",
    LANTERNS: "11111111-aaaa-4aaa-8aaa-000000000003",
    "release": "22222222-bbbb-4bbb-8bbb-000000000001",
    "group": "33333333-cccc-4ccc-8ccc-000000000001",
    "recording": "44444444-dddd-4ddd-8ddd-000000000001",
    "track": "55555555-eeee-4eee-8eee-000000000001",
}

# How FFmpeg makes each kind of sound: the ending, and what it is told.
KINDS: dict[str, tuple[str, list[str]]] = {
    "mp3": ("mp3", ["-c:a", "libmp3lame", "-b:a", "64k", "-id3v2_version", "0"]),
    "aac": ("m4a", ["-c:a", "aac", "-b:a", "64k", "-movflags", "+faststart"]),
    "alac": ("m4a", ["-c:a", "alac"]),
    "flac": ("flac", ["-c:a", "flac"]),
    "wav": ("wav", ["-c:a", "pcm_s16le"]),
    "wav24": ("wav", ["-c:a", "pcm_s24le"]),
    "aiff": ("aiff", ["-c:a", "pcm_s16be"]),
    "wma": ("wma", ["-c:a", "wmav2", "-b:a", "64k"]),
    "vorbis": ("ogg", ["-c:a", "libvorbis", "-q:a", "2"]),
    "opus": ("opus", ["-c:a", "libopus", "-b:a", "48k"]),
    "wavpack": ("wv", ["-c:a", "wavpack"]),
    "adts": ("aac", ["-c:a", "aac", "-b:a", "64k", "-f", "adts"]),
}


@dataclass
class Made:
    """One file: where it lies in the source, what sounds, its tags, and what should come of it."""

    path: str
    kind: str
    tone: int  # how high it sounds: each number is another recording
    tag: Callable[[Path], None] = lambda path: None
    gives: dict[str, Any] = field(default_factory=dict)
    place: str | None = None  # in the vault; None: it is not taken
    left: str | None = None  # why it is not taken
    seconds: float = 0.6
    same_as: str | None = None  # the file whose bytes it begins with


# --- Writing tags --------------------------------------------------------------------------------


def picture(colour: tuple[int, int, int], size: int = 40, form: str = "JPEG") -> bytes:
    out = io.BytesIO()
    image = Image.new("RGB", (size, size), colour)
    image.paste((255, 255, 255), (size // 4, size // 4, size // 2, size // 2))
    image.save(out, form)
    return out.getvalue()


BLUE, SAND, MOSS = picture((40, 70, 120)), picture((200, 170, 110)), picture((70, 110, 60))


def by_id3(*frames: Any, version: int = 4, old: bool = False) -> Callable[[Path], None]:
    """Tags as ID3v2.3 or 2.4; `old` adds an ID3v1 tag at the end."""

    def write(path: Path) -> None:
        made: Any = {".wav": wave.WAVE, ".aiff": aiff.AIFF}.get(path.suffix)
        if made is not None:
            file = made(path)
            file.add_tags()
            for frame in frames:
                file.tags.add(frame)
            file.save()
            return
        tags = id3.ID3()
        for frame in frames:
            tags.add(frame)
        if version == 3:
            tags.update_to_v23()
            for frame in frames:
                if frame.FrameID == "TSOP":  # which mutagen leaves out, and other programs do not
                    tags.add(frame)
        tags.save(path, v2_version=version, v1=2 if old else 0, v23_sep=None)

    return write


def by_id3v22(*frames: tuple[str, bytes]) -> Callable[[Path], None]:
    """The oldest ID3v2, which only old programs wrote: three letters, three bytes for the size."""

    def write(path: Path) -> None:
        body = b"".join(
            name.encode() + struct.pack(">I", len(data))[1:] + data for name, data in frames
        )
        size = len(body)
        head = b"ID3\x02\x00\x00" + bytes((size >> shift) & 0x7F for shift in (21, 14, 7, 0))
        path.write_bytes(head + body + path.read_bytes())

    return write


def t(text: str) -> bytes:
    """A text of ID3v2.2: Latin-1."""
    return b"\0" + text.encode("latin-1")


def only_id3v1(
    title: str, artist: str, album: str, year: str, track: int, genre: int
) -> Callable[[Path], None]:
    def write(path: Path) -> None:
        def put(text: str, length: int) -> bytes:
            return text.encode("latin-1")[:length].ljust(length, b"\0")

        tag = b"TAG" + put(title, 30) + put(artist, 30) + put(album, 30) + put(year, 4)
        path.write_bytes(path.read_bytes() + tag + put("", 28) + b"\0" + bytes([track, genre]))

    return write


def by_mp4(**atoms: Any) -> Callable[[Path], None]:
    """Tags of an MP4 file. `c_` in a name stands for the ©, and `free_` for a free tag."""

    def write(path: Path) -> None:
        file = mp4.MP4(path)
        if file.tags is None:
            file.add_tags()
        assert file.tags is not None
        file.tags.clear()
        for name, value in atoms.items():
            if name.startswith("free_"):
                several = value if isinstance(value, list) else [value]
                key = "----:com.apple.iTunes:" + name[5:].replace("_", " ")
                file.tags[key] = [mp4.MP4FreeForm(one.encode()) for one in several]
            else:
                file.tags[name.replace("c_", "\xa9")] = value
        file.save()

    return write


def by_vorbis(cover: bytes | None = None, **tags: Any) -> Callable[[Path], None]:
    def write(path: Path) -> None:
        file: Any = {".flac": flac.FLAC, ".ogg": oggvorbis.OggVorbis, ".opus": oggopus.OggOpus}[
            path.suffix
        ](path)
        file.delete()
        file = type(file)(path)
        for name, value in tags.items():
            file[name] = value if isinstance(value, list) else [value]
        if cover and path.suffix == ".flac":
            shown = flac.Picture()
            shown.type, shown.mime, shown.data = 3, "image/jpeg", cover
            file.add_picture(shown)
        file.save()

    return write


def by_asf(**tags: Any) -> Callable[[Path], None]:
    def write(path: Path) -> None:
        file = asf.ASF(path)
        for name, value in tags.items():
            file[name.replace("_", "/")] = value
        file.save()

    return write


def protected(then: Callable[[Path], None]) -> Callable[[Path], None]:
    """Says of itself that it is copy-protected, as songs from before 2009 do."""

    def write(path: Path) -> None:
        then(path)
        data = path.read_bytes()
        at = data.index(b"mp4a", data.index(b"stsd"))
        path.write_bytes(data[:at] + b"drms" + data[at + 4 :])

    return write


def F(name: str, *text: str, **more: Any) -> Any:
    """An ID3 frame."""
    return getattr(id3, name)(encoding=3, text=list(text), **more)


def X(name: str, *text: str) -> Any:
    """A free ID3 frame."""
    return id3.TXXX(encoding=3, desc=name, text=list(text))


def cover(data: bytes, kind: int = 3) -> Any:
    return id3.APIC(encoding=0, mime="image/jpeg", type=kind, desc="", data=data)


# --- One album that says everything, in every kind of tag ------------------------------------------

LYRICS = "The lights go out\nalong the quay"
EVERYTHING: dict[str, Any] = {
    "cx_subtitle": "Take two",
    "cx_album": "All There Is",
    "cx_disc_number": 1,
    "cx_disc_count": 1,
    "cx_track_count": 6,
    "cx_is_compilation": 0,
    "cx_grouping": "Harbour suite",
    "cx_comment": "From the quay",
    "cx_description": "Six ways to say the same",
    "cx_language": "eng",
    "cx_isrc": "ZZABC7600001",
    "cx_bpm": 96.0,
    "cx_stars": 4.0,
    "cx_date_released": "1981-05-14",
    "cx_date_first_released": "1976-03",
    "cx_date_recorded": "1975-11-02",
    "cx_date": "1976-03",
    "cx_label": "Quayside",
    "cx_release_type": "album",
    "musicbrainz_release_id": ID["release"],
    "musicbrainz_release_group_id": ID["group"],
    "cx_musicbrainz_recording_id": ID["recording"],
    "cx_musicbrainz_track_id": ID["track"],
    "credits": {
        ("artist", "Rui Prado", None),
        ("artist", "Ana Reis", None),
        ("album_artist", LANTERNS, None),
        ("composer", "Inês Lobo", None),
        ("lyricist", "Tomás Vale", None),
        ("conductor", "Greta Holm", None),
        ("performer", "Olle Brandt", "cello"),
        ("performer", "Ana Reis", "voice"),
        ("producer", "Marta Quist", None),
        ("arranger", "Jonas Weil", None),
        ("engineer", "Pia Storm", None),
        ("remixer", "DJ Kelp", None),
    },
    "genres": ["Jazz", "Folk"],
    "lyrics": LYRICS,
    "sort_names": {
        "Rui Prado": "Prado, Rui",
        "Ana Reis": "Reis, Ana",
        LANTERNS: "Paper Lanterns, The",
    },
    "musicbrainz_ids": {name: ID[name] for name in ("Rui Prado", "Ana Reis", LANTERNS)},
}


def all_id3(track: int, version: int) -> Callable[[Path], None]:
    dates = [F("TDRC", "1975-11-02"), F("TDRL", "1981-05-14"), F("TDOR", "1976-03")]
    if version == 3:  # which has no frame for a release, and only a year for the first one
        dates = [
            F("TDRC", "1981-05-14"),
            X("RECORDINGDATE", "1975-11-02"),
            X("ORIGINALDATE", "1976-03"),
        ]
    crew = [["producer", "Marta Quist"], ["arranger", "Jonas Weil"], ["engineer", "Pia Storm"]]
    return by_id3(
        F("TIT2", f"Salt and Rope {track}"), F("TIT3", "Take two"), F("TPE1", "Rui Prado", "Ana Reis"),
        F("TPE2", LANTERNS), F("TALB", "All There Is"), F("TCOM", "Inês Lobo"), F("TEXT", "Tomás Vale"),
        F("TPE3", "Greta Holm"), F("TPE4", "DJ Kelp"), F("TPOS", "1/1"), F("TRCK", f"{track}/6"),
        F("TCMP", "0"), F("GRP1", "Harbour suite"), id3.COMM(encoding=3, lang="eng", desc="", text=["From the quay"]),
        X("DESCRIPTION", "Six ways to say the same"), F("TLAN", "eng"), F("TSRC", "ZZABC7600001"),
        F("TBPM", "96"), id3.POPM(email="no-one@example.invalid", rating=196, count=3), F("TPUB", "Quayside"),
        F("TCON", "Jazz", "Folk"), id3.USLT(encoding=3, lang="eng", desc="", text=LYRICS), *dates,
        id3.TMCL(encoding=3, people=[["cello", "Olle Brandt"], ["voice", "Ana Reis"]]),
        id3.TIPL(encoding=3, people=crew), F("TSOP", "Prado, Rui", "Reis, Ana"), F("TSO2", "Paper Lanterns, The"),
        X("MusicBrainz Album Type", "album"), X("MusicBrainz Album Id", ID["release"]),
        X("MusicBrainz Release Group Id", ID["group"]), X("MusicBrainz Release Track Id", ID["track"]),
        X("MusicBrainz Artist Id", ID["Rui Prado"], ID["Ana Reis"]), X("MusicBrainz Album Artist Id", ID[LANTERNS]),
        id3.UFID(owner="http://musicbrainz.org", data=ID["recording"].encode()), cover(BLUE), version=version,
    )  # fmt: skip


def all_mp4(track: int) -> Callable[[Path], None]:
    return by_mp4(
        c_nam=[f"Salt and Rope {track}"], free_SUBTITLE="Take two", c_ART=["Rui Prado", "Ana Reis"], aART=[LANTERNS],
        c_alb=["All There Is"], c_wrt=["Inês Lobo"], free_LYRICIST="Tomás Vale", free_CONDUCTOR="Greta Holm",
        free_REMIXER="DJ Kelp", free_PRODUCER="Marta Quist", free_ARRANGER="Jonas Weil", free_ENGINEER="Pia Storm",
        free_PERFORMER=["Olle Brandt (cello)", "Ana Reis (voice)"], disk=[(1, 1)], trkn=[(track, 6)], cpil=False,
        c_grp=["Harbour suite"], c_cmt=["From the quay"], desc=["Six ways"], ldes=["Six ways to say the same"],
        free_LANGUAGE="eng", free_ISRC="ZZABC7600001", tmpo=[96], free_RATING="80", c_day=["1981-05-14T07:00:00Z"],
        free_ORIGINALDATE="1976-03", free_RECORDINGDATE="1975-11-02", free_LABEL="Quayside", c_gen=["Jazz", "Folk"],
        c_lyr=[LYRICS], soar=["Prado, Rui", "Reis, Ana"], soaa=["Paper Lanterns, The"],
        free_MusicBrainz_Album_Type="album", free_MusicBrainz_Album_Id=ID["release"],
        free_MusicBrainz_Release_Group_Id=ID["group"], free_MusicBrainz_Release_Track_Id=ID["track"],
        free_MusicBrainz_Track_Id=ID["recording"], free_MusicBrainz_Artist_Id=[ID["Rui Prado"], ID["Ana Reis"]],
        free_MusicBrainz_Album_Artist_Id=ID[LANTERNS], covr=[mp4.MP4Cover(BLUE)],
    )  # fmt: skip


def all_vorbis(track: int) -> Callable[[Path], None]:
    return by_vorbis(
        BLUE, TITLE=f"Salt and Rope {track}", SUBTITLE="Take two", ARTIST=["Rui Prado", "Ana Reis"], ALBUMARTIST=LANTERNS,
        ALBUM="All There Is", COMPOSER="Inês Lobo", LYRICIST="Tomás Vale", CONDUCTOR="Greta Holm", REMIXER="DJ Kelp",
        PRODUCER="Marta Quist", ARRANGER="Jonas Weil", ENGINEER="Pia Storm", DISCNUMBER="1", DISCTOTAL="1",
        PERFORMER=["Olle Brandt (cello)", "Ana Reis (voice)"], TRACKNUMBER=str(track), TRACKTOTAL="6", COMPILATION="0",
        GROUPING="Harbour suite", COMMENT="From the quay", DESCRIPTION="Six ways to say the same", LANGUAGE="eng",
        ISRC="ZZABC7600001", BPM="96", RATING="80", DATE="1981-05-14", ORIGINALDATE="1976-03", RECORDINGDATE="1975-11-02",
        LABEL="Quayside", GENRE=["Jazz", "Folk"], LYRICS=LYRICS, ARTISTSORT=["Prado, Rui", "Reis, Ana"],
        ALBUMARTISTSORT="Paper Lanterns, The", RELEASETYPE="album", MUSICBRAINZ_ALBUMID=ID["release"],
        MUSICBRAINZ_RELEASEGROUPID=ID["group"], MUSICBRAINZ_RELEASETRACKID=ID["track"], MUSICBRAINZ_TRACKID=ID["recording"],
        MUSICBRAINZ_ARTISTID=[ID["Rui Prado"], ID["Ana Reis"]], MUSICBRAINZ_ALBUMARTISTID=ID[LANTERNS],
    )  # fmt: skip


def everything(track: int, kind: str, tag: Callable[[Path], None], ending: str) -> Made:
    return Made(
        f"All There Is/{track}.{KINDS[kind][0]}", kind, 200 + track, tag,
        {**EVERYTHING, "cx_title": f"Salt and Rope {track}", "cx_track_number": track},
        f"{LANTERNS}/1976 All There Is/{track:02} Salt and Rope {track}.{ending}",
    )  # fmt: skip


def by(*names: str, **roles: str) -> set[tuple[str, str, None]]:
    """Credits: the artists, and others by their role."""
    return {("artist", name, None) for name in names} | {
        (role, name, None) for role, name in roles.items()
    }


# --- The music folder ------------------------------------------------------------------------------

MUSIC: list[Made] = [
    everything(1, "mp3", all_id3(1, 4), "mp3"),
    everything(2, "mp3", all_id3(2, 3), "mp3"),
    everything(3, "aac", all_mp4(3), "m4a"),
    everything(4, "flac", all_vorbis(4), "flac"),
    everything(5, "vorbis", all_vorbis(5), "m4a"),
    everything(6, "alac", all_mp4(6), "flac"),
    # An album whose songs write its artist in three ways.
    Made(
        "Night Ferry/01.mp3", "mp3", 301,
        by_id3(F("TIT2", "Night Ferry"), F("TPE1", LANTERNS), F("TALB", "Night Ferry"), F("TRCK", "1/3"),
               F("TDRC", "1976"), F("TCON", "Folk"), cover(SAND), version=3, old=True),
        {"cx_title": "Night Ferry", "cx_album": "Night Ferry", "cx_track_number": 1, "cx_track_count": 3,
         "cx_date": "1976", "credits": by(LANTERNS), "genres": ["Folk"]},
        f"{LANTERNS}/1976 Night Ferry/01 Night Ferry.mp3",
    ),
    Made(
        "Night Ferry/02.mp3", "mp3", 302,
        by_id3(F("TIT2", "Salt (feat. Rui Prado & Ana Reis)"), F("TPE1", "Paper Lanterns"), F("TALB", "Night Ferry"),
               F("TRCK", "2"), F("TDRC", "1976"), cover(SAND)),
        {"cx_title": "Salt", "cx_album": "Night Ferry", "cx_track_number": 2, "cx_date": "1976",
         "credits": by("Paper Lanterns") | {("guest", "Rui Prado", None), ("guest", "Ana Reis", None)}},
        f"{LANTERNS}/1976 Night Ferry/02 Salt.mp3",
    ),
    Made(
        "Night Ferry/03.mp3", "mp3", 303,
        by_id3v22(("TT2", t("Low Tide")), ("TP1", t("THE PAPER LANTERNS ft. Tomás Vale")), ("TAL", t("Night Ferry")),
                  ("TRK", t("3")), ("TYE", t("1976")), ("TCO", t("(80)"))),
        {"cx_title": "Low Tide", "cx_album": "Night Ferry", "cx_track_number": 3, "cx_date": "1976",
         "credits": by("THE PAPER LANTERNS", guest="Tomás Vale"), "genres": ["Folk"]},
        f"{LANTERNS}/1976 Night Ferry/03 Low Tide.mp3",
    ),
    # Two discs, in two folders, told apart only by the album's name on the second.
    Made(
        "Two Harbours/CD1/01 Salt.m4a", "aac", 311,
        by_mp4(c_nam=["Salt"], c_ART=[LANTERNS], c_alb=["Two Harbours"], trkn=[(1, 2)], disk=[(1, 2)], c_day=["1981"]),
        {"cx_title": "Salt", "cx_album": "Two Harbours", "cx_track_number": 1, "cx_disc_number": 1,
         "cx_disc_count": 2, "cx_date": "1981", "credits": by(LANTERNS)},
        f"{LANTERNS}/1981 Two Harbours/1-01 Salt.m4a",
    ),
    Made(
        "Two Harbours/CD2/01 Fog.m4a", "aac", 312,
        by_mp4(c_nam=["Fog"], c_ART=[LANTERNS], c_alb=["Two Harbours (Disc 2)"], trkn=[(1, 2)], c_day=["1981"]),
        {"cx_title": "Fog", "cx_album": "Two Harbours", "cx_track_number": 1, "cx_disc_number": 2, "cx_date": "1981",
         "credits": by(LANTERNS)},
        f"{LANTERNS}/1981 Two Harbours/2-01 Fog.m4a",
    ),
    # Of many artists: one says so, the others only show it.
    Made(
        "Harbour Songs/1.m4a", "aac", 321,
        by_mp4(c_nam=["Salt"], c_ART=["Rui Prado"], c_alb=["Harbour Songs"], trkn=[(1, 0)], cpil=True, c_day=["1981"]),
        {"cx_title": "Salt", "cx_album": "Harbour Songs", "cx_track_number": 1, "cx_is_compilation": 1, "cx_date": "1981",
         "credits": by("Rui Prado")},
        "Various Artists/1981 Harbour Songs/01 Rui Prado - Salt.m4a",
    ),
    Made(
        "Harbour Songs/2.flac", "flac", 322,
        by_vorbis(TITLE="Rain", ARTIST="Tin/Drum", ALBUM="Harbour Songs", TRACKNUMBER="2/3", DATE="1981"),
        {"cx_title": "Rain", "cx_album": "Harbour Songs", "cx_track_number": 2, "cx_track_count": 3, "cx_date": "1981",
         "credits": by("Tin/Drum")},
        "Various Artists/1981 Harbour Songs/02 Tin-Drum - Rain.flac",
    ),
    Made(
        "Harbour Songs/3.mp3", "mp3", 323,
        by_id3(F("TIT2", "What? A: Song"), F("TPE1", "Ana Reis & Olle Brandt"), F("TALB", "Harbour Songs"), F("TRCK", "3"),
               F("TDRC", "1981")),
        {"cx_title": "What? A: Song", "cx_album": "Harbour Songs", "cx_track_number": 3, "cx_date": "1981",
         "credits": by("Ana Reis & Olle Brandt")},
        "Various Artists/1981 Harbour Songs/03 Ana Reis & Olle Brandt - What A - Song.mp3",
    ),
    # Every other format.
    Made("Tapes/a.wav", "wav24", 331, by_id3(F("TIT2", "Wave"), F("TPE1", "Olle Brandt"), F("TALB", "Tapes")),
         {"cx_title": "Wave", "cx_album": "Tapes", "credits": by("Olle Brandt")}, "Olle Brandt/1999 Tapes/Wave.flac"),
    Made("Tapes/b.aiff", "aiff", 332, by_id3(F("TIT2", "Swell"), F("TPE1", "Olle Brandt"), F("TALB", "Tapes")),
         {"cx_title": "Swell", "cx_album": "Tapes", "credits": by("Olle Brandt")}, "Olle Brandt/1999 Tapes/Swell.flac"),
    Made("Tapes/c.wma", "wma", 333, by_asf(Title="Eddy", Author="Olle Brandt", WM_AlbumTitle="Tapes", WM_Year="1999"),
         {"cx_title": "Eddy", "cx_album": "Tapes", "cx_date": "1999", "credits": by("Olle Brandt")},
         "Olle Brandt/1999 Tapes/Eddy.m4a"),
    Made("Tapes/d.opus", "opus", 334, by_vorbis(TITLE="Neap", ARTIST="Olle Brandt", ALBUM="Tapes"),
         {"cx_title": "Neap", "cx_album": "Tapes", "credits": by("Olle Brandt")}, "Olle Brandt/1999 Tapes/Neap.m4a"),
    Made("Tapes/e.wv", "wavpack", 335, gives={"cx_title": None}, place="Unsorted/e.m4a"),
    Made("Tapes/f.aac", "adts", 336, by_id3(F("TIT2", "Spring"), F("TPE1", "Olle Brandt"), F("TALB", "Tapes")),
         {"cx_title": "Spring", "cx_album": "Tapes", "credits": by("Olle Brandt")}, "Olle Brandt/1999 Tapes/Spring.m4a"),
    # Little, wrong or strange.
    Made("Loose/old.mp3", "mp3", 341, only_id3v1("Anchor Chain", "Ana Reis", "Ropes", "1998", 7, 80),
         {"cx_title": "Anchor Chain", "cx_album": "Ropes", "cx_track_number": 7, "cx_date": "1998", "credits": by("Ana Reis"),
          "genres": ["Folk"]}, "Ana Reis/1998 Ropes/07 Anchor Chain.mp3"),
    Made("Loose/recording 14.mp3", "mp3", 342, gives={"cx_title": None}, place="Unsorted/recording 14.mp3"),
    Made("Loose/single.mp3", "mp3", 343, by_id3(F("TIT2", "Lighthouse"), F("TPE1", "Paper Lanterns, The")),
         {"cx_title": "Lighthouse", "credits": by("Paper Lanterns, The")}, f"{LANTERNS}/Lighthouse.mp3"),
    Made("Loose/nobody.mp3", "mp3", 344, by_id3(F("TIT2", "Track 3"), F("TALB", "Summer tape"), F("TRCK", "3")),
         {"cx_title": "Track 3", "cx_album": "Summer tape", "cx_track_number": 3}, "Unsorted/Summer tape/03 Track 3.mp3"),
    Made("Loose/nonsense.mp3", "mp3", 345,
         by_id3(F("TIT2", "  Zero  "), F("TPE1", "Ana Reis"), F("TRCK", "0/0"), F("TDRC", "0000"), F("TBPM", "fast"),
                F("TPOS", "-1"), F("TCON", "")),
         {"cx_title": "Zero", "cx_track_number": None, "cx_date": None, "cx_bpm": None, "cx_disc_number": None,
          "credits": by("Ana Reis"), "genres": []}, "Ana Reis/Zero.mp3"),
    Made("Loose/named wrong.wav", "mp3", 346, by_id3(F("TIT2", "Compass"), F("TPE1", "Ana Reis")),
         {"cx_title": "Compass", "credits": by("Ana Reis")}, "Ana Reis/Compass.mp3"),
    Made("Loose/disagrees.mp3", "mp3", 347,
         by_id3(F("TIT2", "Two Minds"), F("TPE1", "Ana Reis"), F("TDRC", "2001"), X("ORIGINALYEAR", "1977"), X("ORIGINALDATE", "1976-02-00")),
         {"cx_title": "Two Minds", "cx_date": "1976-02", "cx_date_released": "2001", "credits": by("Ana Reis"),
          "conflicts": {("cx_date_first_released", "1977")}}, "Ana Reis/Two Minds.mp3"),
    # Bought: it carries the name of the one who bought it, whom no one may see.
    Made("Bought/01 Pilot.m4a", "aac", 351,
         by_mp4(c_nam=["Pilot"], c_ART=["Ana Reis"], c_alb=["Beacon"], trkn=[(1, 1)], c_day=["2008-02-01T08:00:00Z"],
                apID=["buyer@example.invalid"], ownr=["Buyer Person"], purd=["2009-04-01 10:20:30"]),
         {"cx_title": "Pilot", "cx_album": "Beacon", "cx_track_number": 1, "cx_date": "2008-02-01", "cx_date_purchased": "2009-04-01",
          "credits": by("Ana Reis")}, "Ana Reis/2008 Beacon/01 Pilot.m4a"),
    Made("Bought/02 Locked.m4p", "aac", 352, protected(by_mp4(c_nam=["Locked"], c_ART=["Ana Reis"], c_alb=["Beacon"])),
         left="protected"),
    # The sound of Night Ferry again, under another name and with fewer tags.
    Made("Again/copy.mp3", "mp3", 301, by_id3(F("TIT2", "night ferry"), F("TPE1", "Paper lanterns")), left="duplicate"),
]  # fmt: skip

# What is no audio, or no longer: the name, what is in it, and whether it is worth a word.
OTHERS: dict[str, bytes] = {
    "Night Ferry/cover.jpg": picture((200, 170, 110), 60),
    "Night Ferry/notes.txt": b"Recorded on a boat.",
    "Loose/broken.mp3": b"this is no sound at all " * 40,
    "Loose/empty.mp3": b"",
    "Night Ferry/.DS_Store": b"\0",
    "Night Ferry/._01.mp3": b"\0\5\x16\7",
}
FAILS = ("Loose/broken.mp3", "Loose/empty.mp3")

LIST = "#EXTM3U\n#EXTINF:1,Paper Lanterns - Salt\n02.mp3\n../Loose/single.mp3\n../gone.mp3\n"


# --- The radio folder ------------------------------------------------------------------------------


def episode(
    name: str, tone: int, place: str, date: str | None, title: str, *frames: Any, **more: Any
) -> Made:
    credits = {("show", "The Harbour Watch", None), *more.pop("credits", set())}
    return Made(
        f"Harbour Watch/{name}.mp3", "mp3", tone, by_id3(F("TALB", "The Harbour Watch"), *frames),
        {"cx_title": title, "cx_date": date, "credits": credits, **more}, f"The Harbour Watch/{place}.mp3",
    )  # fmt: skip


RADIO: list[Made] = [
    episode("hw001", 401, "1942/1942-06-17 The Last Boat", "1942-06-17", "The Last Boat", F("TIT2", "The Last Boat"),
            F("TDRC", "1942-06-17"), X("STATION", "WXYQ"), X("HOST", "Edna Marsh"), X("CAST", "Walter Finch", "Edna Marsh"),
            F("TRCK", "12"), cx_track_number=12,
            credits={("station", "WXYQ", None), ("host", "Edna Marsh", None), ("cast", "Walter Finch", None),
                     ("cast", "Edna Marsh", None)}),
    episode("Harbour Watch 42-06-24 Fog", 402, "1942/1942-06-24 Fog", "1942-06-24", "Fog", F("TIT2", "42-06-24 Fog"),
            F("TDRC", "1942")),
    episode("1943-01-05 The Bell", 403, "1943/1943-01-05 The Bell", "1943-01-05", "The Bell"),
    episode("HW 430112 Cold Water (ep 31)", 404, "1943/1943-01-12 Cold Water", "1943-01-12", "Cold Water", F("TIT2", "Cold Water")),
    episode("hw 06-29-1943", 405, "1943/1943-06-29 The Stranger", "1943-06-29", "The Stranger", F("TIT2", "The Stranger")),
    episode("a year only", 406, "1944/1944 Salvage", "1944", "Salvage", F("TIT2", "Salvage"), F("TDRC", "1944")),
    episode("lost", 407, "Undated/The Fog", None, "The Fog", F("TIT2", "The Fog")),
    Made("Kettle/1.mp3", "mp3", 411,
         by_id3(F("TIT2", "Bread"), F("TPE1", "Captain Nettle's Kitchen"), F("TDRC", "1951-10-02"), F("TCON", "Comedy")),
         {"cx_title": "Bread", "cx_date": "1951-10-02", "credits": {("show", "Captain Nettle's Kitchen", None)},
          "genres": ["Comedy"]}, "Captain Nettle's Kitchen/1951/1951-10-02 Bread.mp3"),
    Made("unknown.mp3", "mp3", 412, gives={"cx_title": None}, place="Unsorted/unknown.mp3"),
]  # fmt: skip


# --- Making them -----------------------------------------------------------------------------------


@dataclass
class Family:
    root: Path

    @property
    def music(self) -> Path:
        return self.root / "music"

    @property
    def radio(self) -> Path:
        return self.root / "radio"


def sound(path: Path, kind: str, tone: int, seconds: float) -> None:
    """A tone of its own for each number, two channels apart, with a soft start and end."""
    path.parent.mkdir(parents=True, exist_ok=True)
    heard = (
        f"aevalsrc=0.25*sin(2*PI*{tone}*t)|0.25*sin(2*PI*{tone * 1.5}*t):s=44100:d={seconds},"
        f"afade=in:d=0.05,afade=out:st={seconds - 0.05}:d=0.05"
    )
    made = path.with_name(path.name + "." + KINDS[kind][0])  # (FFmpeg goes by the ending)
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", heard, "-map_metadata", "-1", "-fflags", "+bitexact",
         "-flags:a", "+bitexact", *KINDS[kind][1], str(made)], check=True,
    )  # fmt: skip
    made.replace(path)


def make(made: Made, folder: Path) -> None:
    path = folder / made.path
    sound(path, made.kind, made.tone, made.seconds)
    wanted = path.with_suffix("." + KINDS[made.kind][0])
    if wanted != path:  # (the ending lies: the tags are written under the true one)
        path.rename(wanted)
    made.tag(wanted)
    if wanted != path:
        wanted.rename(path)


def build(root: Path) -> Family:
    family = Family(root)
    with ThreadPoolExecutor() as workers:
        list(workers.map(lambda made: make(made, family.music), MUSIC))
        list(workers.map(lambda made: make(made, family.radio), RADIO))
    for name, content in OTHERS.items():
        (family.music / name).parent.mkdir(parents=True, exist_ok=True)
        (family.music / name).write_bytes(content)
    (family.music / "Night Ferry" / "On the water.m3u8").write_text(LIST, encoding="utf-8")
    return family


def available() -> bool:
    return shutil.which("ffmpeg") is not None
