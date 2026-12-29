"""A family of made-up videos: moving patterns and tones, by artists and people who do not exist.

There are two folders, as the two purposes need them. Beside each file stands what qvideo should make of
it: the values it gives (`gives`), and its place in a vault (`place`), or why it is not taken (`left`).
Nothing here is real.
"""

from __future__ import annotations

import io
import json
import shutil
import struct
import subprocess
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from PIL import Image

LANTERNS = "The Paper Lanterns"
SAME = ["-map_metadata", "-1", "-fflags", "+bitexact", "-flags:v", "+bitexact", "-flags:a", "+bitexact"]  # fmt: skip

# How FFmpeg makes each kind of video: the picture and the sound.
AVC = ["-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p"]
AAC = ["-c:a", "aac", "-b:a", "48k"]
KINDS: dict[str, list[str]] = {
    "avc": [*AVC, *AAC, "-movflags", "+faststart"],
    "avc-mp3": [*AVC, "-c:a", "libmp3lame", "-b:a", "64k"],
    "silent": [*AVC, "-an"],
    "hevc": ["-c:v", "libx265", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-tag:v", "hvc1",
             "-x265-params", "pools=1:frame-threads=1:log-level=error:info=0", *AAC],
    "vp9": ["-c:v", "libvpx-vp9", "-deadline", "realtime", "-cpu-used", "8", "-b:v", "100k", "-c:a", "libopus", "-b:a", "48k"],
    "av1": ["-c:v", "libaom-av1", "-pix_fmt", "yuv420p", "-cpu-used", "8", "-crf", "40", "-c:a", "libopus", "-b:a", "48k"],
    "mpeg2": ["-c:v", "mpeg2video", "-r", "25", "-b:v", "400k", "-c:a", "mp2", "-b:a", "64k"],
    "mpeg4": ["-c:v", "mpeg4", "-b:v", "200k", "-c:a", "libmp3lame", "-b:a", "64k"],
    "dv": ["-s", "720x576", "-r", "25", "-pix_fmt", "yuv420p", "-c:v", "dvvideo", "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le"],
    "wmv": ["-c:v", "wmv2", "-b:v", "200k", "-c:a", "wmav2", "-b:a", "64k"],
    "ac3": [*AVC, "-c:a", "ac3", "-b:a", "96k"],
}  # fmt: skip

Then = Callable[[Path], None]


@dataclass
class Made:
    """One file: where it lies in the source, what is inside, what is written in it, and what should come of it."""

    path: str
    kind: str
    look: int  # its colour and its tone: each number is another video
    then: Then = lambda path: None
    gives: dict[str, Any] = field(default_factory=dict)
    place: str | None = None  # in the vault; None: it is not taken
    left: str | None = None  # why it is not taken
    seconds: float = 1.2
    dark: float = 0  # seconds of black at its beginning
    plays: str = (
        "yes"  # in every browser; "some": in those that can; "no": in none, or not to be relied on
    )


# --- What is written in a file -------------------------------------------------------------------


def tags(**said: str | list[str]) -> Then:
    """Write tags with exiftool: `Keys_CreationDate="2023:05:06 14:10:00+02:00"`."""
    words = [
        f"-{name.replace('_', ':', 1)}={one}"
        for name, value in said.items()
        for one in ([value] if isinstance(value, str) else value)
    ]

    def write(path: Path) -> None:
        subprocess.run(
            ["exiftool", "-q", "-m", "-overwrite_original", "-api", "QuickTimeUTC=1", *words, str(path)],
            check=True, capture_output=True,
        )  # fmt: skip

    return write


def by_ffmpeg(**said: str) -> Then:
    """Write the tags that exiftool does not write, such as those of an AVI."""

    def write(path: Path) -> None:
        aside = path.with_name("aside" + path.suffix)
        words = [word for name, value in said.items() for word in ("-metadata", f"{name}={value}")]
        subprocess.run(
            ["ffmpeg", "-v", "error", "-i", str(path), "-c", "copy", *SAME, *words, str(aside)],
            check=True,
        )
        aside.replace(path)

    return write


def protected(path: Path) -> None:
    """As shops lock a video: the kinds of its picture and sound say so."""
    path.write_bytes(path.read_bytes().replace(b"avc1\0\0", b"drmi\0\0").replace(b"mp4a\0\0", b"drms\0\0"))  # fmt: skip


def turned(path: Path) -> None:
    """Held upright: the picture is kept lying, with a note to turn it."""
    aside = path.with_name("aside" + path.suffix)
    subprocess.run(
        ["ffmpeg", "-v", "error", "-display_rotation", "90", "-i", str(path), "-c", "copy", *SAME, str(aside)],
        check=True,
    )  # fmt: skip
    aside.replace(path)


def cut_short(path: Path) -> None:
    path.write_bytes(path.read_bytes()[:3000])


def then(*all_of_them: Then) -> Then:
    def write(path: Path) -> None:
        for one in all_of_them:
            one(path)

    return write


# --- Music videos ---------------------------------------------------------------------------------

BUYER = "buyer@example.com"

MUSIC = [
    Made("[The Paper Lanterns] [Night Ferry] [1981].mp4", "avc", 1,
         gives={"artists": [LANTERNS], "title": "Night Ferry", "date": "1981"},
         place="The Paper Lanterns/[The Paper Lanterns] [Night Ferry] [1981].mp4"),
    Made("1980s/[PAPER LANTERNS] [Salt feat. Rui Prado] [1983].mp4", "avc", 2,
         gives={"artists": ["PAPER LANTERNS"], "guests": ["Rui Prado"], "title": "Salt", "date": "1983"},
         place="The Paper Lanterns/[PAPER LANTERNS] [Salt feat. Rui Prado] [1983].mp4"),
    Made("1980s/[The Paper Lanterns & Rui Prado] [Harbour Lights] [1985] [Live].mp4", "avc", 3,
         gives={"artists": ["The Paper Lanterns & Rui Prado"], "title": "Harbour Lights", "date": "1985", "note": "Live"},
         place="The Paper Lanterns & Rui Prado/[The Paper Lanterns & Rui Prado] [Harbour Lights] [1985] [Live].mp4"),
    Made("[Rui Prado] [1999] [2004].mp4", "avc", 4,
         gives={"artists": ["Rui Prado"], "title": "1999", "date": "2004"}, place="Rui Prado/[Rui Prado] [1999] [2004].mp4"),
    Made("Marta Quill - Low Tide (1978).mp4", "avc", 5,
         gives={"artists": ["Marta Quill"], "title": "Low Tide", "date": "1978"}, place="Marta Quill/Marta Quill - Low Tide (1978).mp4"),
    Made("Marta Quill – Undertow [2012].webm", "av1", 6,
         gives={"artists": ["Marta Quill"], "title": "Undertow", "date": "2012"}, place="Marta Quill/Marta Quill – Undertow [2012].webm"),
    Made("[Marta Quill] [Amber].mkv", "avc-mp3", 7, plays="some",
         gives={"artists": ["Marta Quill"], "title": "Amber"}, place="Marta Quill/[Marta Quill] [Amber].mkv"),
    Made("[Marta Quill] [Slow Train] [1991].webm", "vp9", 8,
         gives={"artists": ["Marta Quill"], "title": "Slow Train", "date": "1991"}, place="Marta Quill/[Marta Quill] [Slow Train] [1991].webm"),
    Made("[Marta Quill] [Glass Hour] [2019].mp4", "hevc", 9, plays="some",
         gives={"artists": ["Marta Quill"], "title": "Glass Hour", "date": "2019"}, place="Marta Quill/[Marta Quill] [Glass Hour] [2019].mp4"),
    Made("[Kettle & Flint] [Round the Houses] [2001] [Remastered].mpg", "mpeg2", 10, plays="no",
         gives={"artists": ["Kettle & Flint"], "title": "Round the Houses", "date": "2001", "note": "Remastered"},
         place="Kettle & Flint/[Kettle & Flint] [Round the Houses] [2001] [Remastered].mpg"),
    Made("[Kettle & Flint] [Dark Room].mp4", "avc", 11, dark=1.6, seconds=3.2,
         gives={"artists": ["Kettle & Flint"], "title": "Dark Room"}, place="Kettle & Flint/[Kettle & Flint] [Dark Room].mp4"),
    Made("bought.m4v", "avc", 12,
         then=tags(ItemList_Artist="Marta Quill", ItemList_Title="Paper Boats", ItemList_ContentCreateDate="2006:03:14 08:00:00Z",
                   ItemList_Genre="Folk", ItemList_AppleStoreAccount=BUYER, ItemList_Owner="A Buyer"),
         gives={"artists": ["Marta Quill"], "title": "Paper Boats", "date": "2006-03-14", "genres": ["Folk"]}, place="Marta Quill/bought.m4v"),
    Made("Marta Quill/rehearsal.mp4", "ac3", 13, plays="some",
         gives={"artists": ["Marta Quill"], "title": "rehearsal"}, place="Marta Quill/rehearsal.mp4"),
    Made("loose.avi", "mpeg4", 14, plays="no", gives={"title": "loose"}, place="Unsorted/loose.avi"),
    Made("old/[The Paper Lanterns] [Night Ferry].mp4", "avc", 1, left="there already"),
    Made("[Marta Quill] [Locked] [2008].m4v", "avc", 15, then=protected, left="copy-protected"),
    Made("[Marta Quill] [Broken] [2009].mp4", "avc", 16, then=cut_short, left="cannot be read"),
]  # fmt: skip

# --- Home videos ----------------------------------------------------------------------------------

TOLD = {"Keys_CreationDate": "2023:05:06 14:10:00+02:00"}

HOME = [
    Made("2004/(2004-07-04) 18-30-05 [Ana Cruz].mp4", "avc", 21,
         gives={"date": "2004-07-04", "time": "18:30:05", "tags": ["Ana Cruz"]}, place="2004/(2004-07-04) 18-30-05 [Ana Cruz].mp4"),
    Made("2004/(2004-07-04) [Rui Prado] [Lake House] The boat.avi", "dv", 22, plays="no", then=by_ffmpeg(date="2009-02-01"),
         gives={"date": "2004-07-04", "tags": ["Rui Prado", "Lake House"], "title": "The boat"},
         place="2004/(2004-07-04) [Rui Prado] [Lake House] The boat.avi"),
    Made("2004/(2004-07-04) 18-41-00 (Ana Cruz) (Harbour Regatta).mov", "avc", 23,
         gives={"date": "2004-07-04", "time": "18:41:00", "tags": ["Ana Cruz", "Harbour Regatta"]},
         place="2004/(2004-07-04) 18-41-00 (Ana Cruz) (Harbour Regatta).mov"),
    Made("2004/(2004-07-04) 18-30-05 [042] [Ana Cruz].mov", "avc", 24,
         gives={"date": "2004-07-04", "time": "18:30:05", "tags": ["Ana Cruz"]}, place="2004/(2004-07-04) 18-30-05 [042] [Ana Cruz].mov"),
    Made("tapes/(1994) Summer at the lake [Ana Cruz].mpg", "mpeg2", 25, plays="no",
         gives={"date": "1994", "tags": ["Ana Cruz"], "title": "Summer at the lake"}, place="1994/(1994) Summer at the lake [Ana Cruz].mpg"),
    Made("tapes/(1994-08) [Teo Cruz].mp4", "avc", 26,
         gives={"date": "1994-08", "tags": ["Teo Cruz"]}, place="1994/(1994-08) [Teo Cruz].mp4"),
    Made("tapes/1994/tape 3.avi", "mpeg4", 27, plays="no", then=by_ffmpeg(date="2009-02-01"),
         gives={"date": "1994", "title": "tape 3"}, place="1994/tape 3.avi"),
    Made("phone/IMG_1234.MOV", "hevc", 28, plays="some",
         then=tags(**TOLD, Keys_GPSCoordinates="41.15, -8.61, 12", Keys_Make="Pocket", Keys_Model="Pocket Cam 7"),
         gives={"date": "2023-05-06", "time": "14:10:00", "offset": "+02:00", "place": (41.15, -8.61), "camera": "Pocket Cam 7"},
         place="2023/IMG_1234.MOV"),
    Made("phone/IMG_1235.MOV", "avc", 29, then=tags(QuickTime_CreateDate="2023:01:06 23:30:00Z"),
         gives={"date": "2023-01-06", "time": "23:30:00", "offset": "+00:00"}, place="2023/IMG_1235.MOV"),
    Made("phone/upright.mp4", "avc", 30, then=then(turned, tags(Keys_CreationDate="2023:05:07 09:00:00+02:00")),
         gives={"date": "2023-05-07", "time": "09:00:00", "offset": "+02:00", "title": "upright", "size": (120, 160)}, place="2023/upright.mp4"),
    Made("phone/IMG_2001.MOV", "silent", 31, then=tags(Keys_ContentIdentifier="AAAA1111-0000-4000-8000-000000000001", **TOLD),
         left="part of the photo IMG_2001.JPG"),
    Made("regatta.mp4", "avc", 32,
         then=tags(XMP_PersonInImage=["Ana Cruz", "Teo Cruz"], XMP_Subject=["Harbour Regatta", "sailing"], XMP_Description="All the boats came home.",
                   **{"XMP-lr_HierarchicalSubject": "People|Family|Ana Cruz"}, Keys_CreationDate="2010:06:05 10:00:00+01:00"),
         gives={"date": "2010-06-05", "time": "10:00:00", "offset": "+01:00", "title": "regatta", "people": ["Ana Cruz", "Teo Cruz"],
                "subjects": ["Harbour Regatta", "sailing"], "caption": "All the boats came home."}, place="2010/regatta.mp4"),
    Made("boat.mov", "avc", 33, gives={"date": "2011-08-09", "time": "12:00:00", "title": "boat", "people": ["Rui Prado"]}, place="2011/boat.mov"),
    Made("(2004-02-30) [Ana Cruz].mp4", "avc", 34, gives={"date": "2004-02", "tags": ["Ana Cruz"]}, place="2004/(2004-02-30) [Ana Cruz].mp4"),
    Made("[2004] [12] [Ana Cruz] notes.mp4", "avc", 35, gives={"date": "2004", "tags": ["Ana Cruz"], "title": "notes"}, place="2004/[2004] [12] [Ana Cruz] notes.mp4"),
    Made("(2010-06-05) 10-00-00 [Ana Cruz, Rui Prado].mp4", "avc", 36,
         gives={"date": "2010-06-05", "time": "10:00:00", "tags": ["Ana Cruz", "Rui Prado"]}, place="2010/(2010-06-05) 10-00-00 [Ana Cruz, Rui Prado].mp4"),
    Made("(2010-06-05) 10-00-00 [José Árbol] [Ana & Teo].webm", "vp9", 37,
         gives={"date": "2010-06-05", "time": "10:00:00", "tags": ["José Árbol", "Ana & Teo"]},
         place="2010/(2010-06-05) 10-00-00 [José Árbol] [Ana & Teo].webm"),
    Made("clip.mp4", "avc", 38, gives={"title": "clip"}, place="Undated/clip.mp4"),
    Made("other/clip.mp4", "avc", 39, gives={"title": "clip"}, place="Undated/clip 2.mp4"),
    Made("other/clip again.mp4", "avc", 38, left="there already"),
    Made("old computer/party.wmv", "wmv", 40, plays="no", gives={"title": "party"}, place="Undated/party.wmv"),
]  # fmt: skip


def picture(colour: tuple[int, int, int], size: tuple[int, int] = (160, 120)) -> bytes:
    out = io.BytesIO()
    image = Image.new("RGB", size, colour)
    image.paste((255, 255, 255), (size[0] // 4, size[1] // 4, size[0] // 2, size[1] // 2))
    image.save(out, "JPEG")
    return out.getvalue()


def live_photo(mark: str) -> bytes:
    """A picture as a phone takes it with a clip: the same mark stands in both."""
    text = mark.encode() + b"\0"
    head = b"Apple iOS\0\0\x01MM"  # then a list of one value, at the end of the list
    notes = head + struct.pack(">HHHIII", 1, 0x11, 2, len(text), len(head) + 2 + 12 + 4, 0) + text
    image = Image.new("RGB", (160, 120), (90, 120, 160))
    exif = image.getexif()
    exif.get_ifd(0x8769)[0x927C] = notes
    exif.get_ifd(0x8769)[0x9003] = "2023:05:06 14:10:00"
    out = io.BytesIO()
    image.save(out, "JPEG", exif=exif)
    return out.getvalue()


SIDECAR = """<?xpacket begin='' id='W5M0MpCehiHzreSzNTczkc9d'?>
<x:xmpmeta xmlns:x='adobe:ns:meta/'><rdf:RDF xmlns:rdf='http://www.w3.org/1999/02/22-rdf-syntax-ns#'>
<rdf:Description rdf:about='' xmlns:exif='http://ns.adobe.com/exif/1.0/' xmlns:e='http://iptc.org/std/Iptc4xmpExt/2008-02-29/'
 exif:DateTimeOriginal='2011-08-09T12:00:00'><e:PersonInImage><rdf:Bag><rdf:li>Rui Prado</rdf:li></rdf:Bag></e:PersonInImage>
</rdf:Description></rdf:RDF></x:xmpmeta>
<?xpacket end='w'?>
"""

# What lies beside the videos, and what is none.
WITH_MUSIC: dict[str, bytes] = {
    "[The Paper Lanterns] [Night Ferry] [1981].jpg": picture((160, 60, 40)),
    "[The Paper Lanterns] [Night Ferry] [1981].en.srt": b"1\n00:00:00,100 --> 00:00:01,000\nThe last ferry\n",
    "notes.txt": b"not a video",
    "._[Rui Prado] [1999] [2004].mp4": b"what a Mac leaves on a stick",
}
WITH_HOME: dict[str, bytes] = {
    "phone/IMG_2001.JPG": live_photo("AAAA1111-0000-4000-8000-000000000001"),
    "boat.xmp": SIDECAR.encode(),
    "2004/Thumbs.db": b"not a video",
}


@dataclass
class Family:
    root: Path

    @property
    def music(self) -> Path:
        return self.root / "music videos"

    @property
    def home(self) -> Path:
        return self.root / "home videos"


def film(path: Path, kind: str, look: int, seconds: float = 1.2, dark: float = 0) -> None:
    """A moving pattern in a colour of its own, and a tone."""
    path.parent.mkdir(parents=True, exist_ok=True)
    seen = f"testsrc2=size=160x120:rate=10:duration={seconds},hue=h={look * 47 % 360}"
    if dark:
        seen += f",drawbox=color=black:t=fill:enable='lt(t,{dark})'"
    heard = f"sine=frequency={220 + 20 * look}:sample_rate=48000:duration={seconds}"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", seen, "-f", "lavfi", "-i", heard, "-threads", "1", *KINDS[kind], *SAME, str(path)],
        check=True, stdin=subprocess.DEVNULL,
    )  # fmt: skip


def make(made: Made, folder: Path) -> None:
    path = folder / made.path
    path.parent.mkdir(parents=True, exist_ok=True)
    # exiftool and FFmpeg would read some of these names as their own language: made beside, then named.
    aside = path.with_name(f"made {made.look} {abs(hash(made.path))}{path.suffix}")
    film(aside, made.kind, made.look, made.seconds, made.dark)
    made.then(aside)
    aside.replace(path)


def build(root: Path) -> Family:
    family = Family(root)
    with ThreadPoolExecutor(4) as workers:
        list(workers.map(lambda made: make(made, family.music), MUSIC))
        list(workers.map(lambda made: make(made, family.home), HOME))
    for folder, others in ((family.music, WITH_MUSIC), (family.home, WITH_HOME)):
        for name, content in others.items():
            (folder / name).write_bytes(content)
    return family


def available() -> bool:
    return shutil.which("ffmpeg") is not None and shutil.which("exiftool") is not None


def probe(path: Path) -> dict[str, Any]:
    """What FFmpeg says of a file, for the tests of the family itself."""
    ran = subprocess.run(
        ["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", f"file:{path}"],
        capture_output=True, check=True,
    )  # fmt: skip
    said: dict[str, Any] = json.loads(ran.stdout)
    return said
