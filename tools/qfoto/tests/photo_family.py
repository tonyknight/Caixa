"""A small family of made-up photos, drawn and written by this script (`photos/family.json`).

Every picture has a blue bar along its top, and a face with dark eyes above a red mouth, so that a
test can see whether a thumbnail or a cut-out face is upright. exiftool writes what the photos say.

    python tests/photo_family.py <folder>        make the family in a folder
    python tests/photo_family.py --heic          draw photos/*.heic again (needs pillow-heif)
"""

from __future__ import annotations

import io
import json
import random
import shutil
import struct
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent / "photos"
SIZE = (640, 480)
FACE = (0.3, 0.45, 0.2, 0.2667)  # the face's place in the upright picture: centre, width, height
NAMED = "Ana Silva"
BLUE, RED, SKIN, DARK = (20, 60, 200), (200, 30, 40), (235, 190, 160), (30, 20, 20)

# How a picture is stored so that a viewer applying the orientation shows it upright.
STORED = {
    2: Image.Transpose.FLIP_LEFT_RIGHT, 3: Image.Transpose.ROTATE_180, 4: Image.Transpose.FLIP_TOP_BOTTOM,
    5: Image.Transpose.TRANSPOSE, 6: Image.Transpose.ROTATE_90, 7: Image.Transpose.TRANSVERSE,
    8: Image.Transpose.ROTATE_270,
}  # fmt: skip


@dataclass
class Family:
    """Where the photos are, and what the list says of each."""

    folder: Path
    photos: list[dict[str, Any]]
    without: dict[str, str] = field(default_factory=dict)  # files not made, and the tool they need

    def __getitem__(self, name: str) -> Path:
        return self.folder / name

    def entry(self, name: str) -> dict[str, Any]:
        return next(p for p in self.photos if p["file"] == name)


def draw(seed: str, size: tuple[int, int] = SIZE) -> Image.Image:
    """A picture of its own for each seed: sky, hills, the blue bar and the face."""
    chance = random.Random(seed)
    w, h = size
    image = Image.new("RGB", size)
    pen = ImageDraw.Draw(image)
    top, low = [tuple(chance.randrange(90, 240) for _ in range(3)) for _ in range(2)]
    for y in range(h):
        part = y / h
        pen.line([(0, y), (w, y)], fill=tuple(int(a + (b - a) * part) for a, b in zip(top, low)))
    for _ in range(6):
        x, y, r = (
            chance.randrange(w),
            chance.randrange(h // 2, h),
            chance.randrange(w // 12, w // 4),
        )
        pen.ellipse(
            [x - r, y, x + r, y + r], fill=tuple(chance.randrange(40, 200) for _ in range(3))
        )
    pen.rectangle([0, 0, w, h // 16], fill=BLUE)
    cx, cy, fw, fh = FACE[0] * w, FACE[1] * h, FACE[2] * w * 0.8, FACE[3] * h * 0.8
    pen.ellipse([cx - fw / 2, cy - fh / 2, cx + fw / 2, cy + fh / 2], fill=SKIN)
    for side in (-1, 1):
        ex, ey, er = cx + side * fw / 5, cy - fh / 6, fw / 12
        pen.ellipse([ex - er, ey - er, ex + er, ey + er], fill=DARK)
    pen.rectangle([cx - fw / 5, cy + fh / 6, cx + fw / 5, cy + fh / 4], fill=RED)
    return image


def apple_notes(mark: str) -> bytes:
    """The maker's notes of an iPhone, with nothing but the mark of a Live Photo."""
    text = mark.encode() + b"\0"
    head = b"Apple iOS\0\0\1MM"
    return (
        head
        + struct.pack(">HHHII", 1, 0x11, 2, len(text), len(head) + 18)
        + struct.pack(">I", 0)
        + text
    )


def photo_file(path: Path, taken: str, mark: str | None = None, offset: str | None = None) -> None:
    """A JPEG of its own, taken at `2023:07:04 18:30:05`, with the mark of a Live Photo if it is one."""
    exif = Image.Exif()
    said = exif.get_ifd(0x8769)
    said[0x9003] = taken
    if offset:
        said[0x9011] = offset
    if mark:
        exif[0x010F] = "Apple"
        said[0x927C] = apple_notes(mark)
    path.parent.mkdir(parents=True, exist_ok=True)
    draw(path.name + taken, (160, 120)).save(path, "JPEG", exif=exif)


def video_file(
    path: Path, taken: str | None, seconds: float = 3, mark: str | None = None
) -> Path:
    """A video, taken at `2023:07:04 18:30:05+01:00`; its picture says which one it is."""
    colour = random.Random(f"{path.name}{taken}").randrange(1 << 24)
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=0x{colour:06x}:s=64x48:r=5:d={seconds}",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-threads", "1", str(path)],
        check=True,
    )  # fmt: skip
    words = [f"-Keys:CreationDate={taken}"] if taken else []
    words += [f"-Keys:ContentIdentifier={mark}"] if mark else []
    if words:
        subprocess.run(["exiftool", "-q", "-overwrite_original", *words, str(path)], check=True)
    return path


def region() -> dict[str, Any]:
    """The face as the Metadata Working Group writes it: on the picture as it is seen."""
    x, y, w, h = FACE
    return {
        "AppliedToDimensions": {"W": SIZE[0], "H": SIZE[1], "Unit": "pixel"},
        "RegionList": [
            {
                "Area": {"X": x, "Y": y, "W": w, "H": h, "Unit": "normalized"},
                "Name": NAMED,
                "Type": "Face",
            }
        ],
    }


def _jpeg(image: Image.Image, quality: int = 88) -> bytes:
    out = io.BytesIO()
    image.save(out, "JPEG", quality=quality)
    return out.getvalue()


def dng(image: Image.Image, embedded: bool) -> bytes:
    """A camera RAW file (DNG): one colour a pixel, a small preview, and perhaps a full-size JPEG."""
    w, h = image.size
    raw = bytearray()
    pixels = image.load()
    assert pixels is not None
    for y in range(h):
        for x in range(w):
            channel = (0 if x % 2 == 0 else 1) if y % 2 == 0 else (1 if x % 2 == 0 else 2)
            pixel = pixels[x, y]
            assert isinstance(pixel, tuple)
            raw += struct.pack("<H", int((int(pixel[channel]) / 255) ** 2.2 * 16000))
    small = image.resize((w // 8, h // 8)).tobytes()
    out = bytearray(b"II*\0\0\0\0\0")

    def put(data: bytes) -> int:
        if len(out) % 2:
            out.append(0)
        at = len(out)
        out.extend(data)
        return at

    kinds = {1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 10: 8}

    def directory(tags: list[tuple[int, int, bytes]]) -> int:
        rows = b""
        for tag, kind, data in sorted(tags):
            count = len(data) // kinds[kind]
            rows += struct.pack("<HHI", tag, kind, count)
            rows += data.ljust(4, b"\0") if len(data) <= 4 else struct.pack("<I", put(data))
        return put(struct.pack("<H", len(tags)) + rows + b"\0\0\0\0")

    def short(*values: int) -> bytes:
        return struct.pack(f"<{len(values)}H", *values)

    def long(*values: int) -> bytes:
        return struct.pack(f"<{len(values)}I", *values)

    def parts(*values: float) -> bytes:
        return b"".join(struct.pack("<ii", round(v * 10000), 10000) for v in values)

    subs = [
        directory([
            (254, 4, long(0)), (256, 4, long(w)), (257, 4, long(h)), (258, 3, short(16)), (259, 3, short(1)),
            (262, 3, short(32803)), (273, 4, long(put(bytes(raw)))), (277, 3, short(1)), (278, 4, long(h)),
            (279, 4, long(len(raw))), (284, 3, short(1)), (33421, 3, short(2, 2)), (33422, 1, bytes([0, 1, 1, 2])),
            (50714, 3, short(0)), (50717, 3, short(16000)),
        ])
    ]  # fmt: skip
    if embedded:
        full = _jpeg(image, 92)
        subs.append(
            directory([
                (254, 4, long(1)), (256, 4, long(w)), (257, 4, long(h)), (258, 3, short(8, 8, 8)),
                (259, 3, short(7)), (262, 3, short(6)), (273, 4, long(put(full))), (277, 3, short(3)),
                (278, 4, long(h)), (279, 4, long(len(full))), (284, 3, short(1)),
            ])
        )  # fmt: skip
    first = directory([
        (254, 4, long(1)), (256, 4, long(w // 8)), (257, 4, long(h // 8)), (258, 3, short(8, 8, 8)),
        (259, 3, short(1)), (262, 3, short(2)), (273, 4, long(put(small))), (277, 3, short(3)),
        (278, 4, long(h // 8)), (279, 4, long(len(small))), (284, 3, short(1)), (274, 3, short(1)),
        (330, 4, long(*subs)), (50706, 1, bytes([1, 4, 0, 0])), (50707, 1, bytes([1, 1, 0, 0])),
        (50708, 2, b"Made Up Q2\0"), (50721, 10, parts(3.2405, -1.5371, -0.4985, -0.9693, 1.8760, 0.0416, 0.0556, -0.2040, 1.0572)),
        (50728, 5, parts(1, 1, 1)), (50778, 3, short(21)),
    ])  # fmt: skip
    out[4:8] = struct.pack("<I", first)
    return bytes(out)


def _ffmpeg(path: Path, seed: int) -> None:
    codec = (
        ["-c:v", "mjpeg"]
        if path.suffix.lower() == ".avi"
        else ["-c:v", "libx264", "-pix_fmt", "yuv420p"]
    )
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc=size=320x240:rate=10:duration={1 + seed / 10}",
         *codec, "-threads", "1", "-fflags", "+bitexact", "-flags:v", "+bitexact", "-map_metadata", "-1", str(path)],
        check=True,
    )  # fmt: skip


def _picture(entry: dict[str, Any], path: Path) -> None:
    kind = path.suffix.lower()
    image = draw(entry["file"])
    orientation = entry.get("orientation", 1)
    if orientation in STORED:
        image = image.transpose(STORED[orientation])
    if kind == ".heic":
        shutil.copyfile(HERE / ("turned.heic" if orientation == 6 else "flat.heic"), path)
    elif kind == ".dng":
        path.write_bytes(dng(image, entry["embedded"]))
    elif kind == ".tif":
        image.save(path, "TIFF", compression="tiff_lzw")
    elif entry.get("transparent"):
        image.putalpha(Image.linear_gradient("L").resize(image.size))
        image.save(path)
    elif entry["file"].endswith("really a png.jpg"):
        image.save(path, "PNG")
    elif kind == ".gif":
        frames = [image.rotate(turn).quantize(32) for turn in (0, 5, 10)]
        frames[0].save(path, save_all=True, append_images=frames[1:], duration=100, loop=0)
    elif kind in (".png", ".webp"):
        image.save(path)
    else:
        path.write_bytes(_jpeg(image))


def build(folder: Path) -> Family:
    """Make the whole family in `folder`."""
    photos = json.loads((HERE / "family.json").read_text("utf-8"))["photos"]
    family = Family(folder, photos)
    said: list[dict[str, Any]] = []
    for number, entry in enumerate(photos):
        path = folder / entry["file"]
        path.parent.mkdir(parents=True, exist_ok=True)
        if "text" in entry:
            path.write_text(entry["text"], "utf-8")
        elif path.suffix.lower() in (".mov", ".mp4", ".avi"):
            if not shutil.which("ffmpeg"):
                family.without[entry["file"]] = "ffmpeg"
                continue
            _ffmpeg(path, number % 7)
        elif "copy_of" not in entry:
            _picture(entry, path)
        tags = dict(entry.get("tags", {}))
        turned = entry.get("orientation", 1)
        if entry.get("face"):
            tags["XMP-mwg-rs:RegionInfo"] = region()
        if turned > 1:
            tags["IFD0:Orientation"] = turned
        if tags:
            said.append({"SourceFile": str(path), **tags})
        if "sidecar" in entry:
            said.append(
                {"SourceFile": str(folder / entry["sidecar"]["name"]), **entry["sidecar"]["tags"]}
            )
    _say(folder, said)
    short = folder / "Broken/cut short.jpg"
    short.write_bytes(short.read_bytes()[:-9000])
    for entry in photos:
        if "copy_of" in entry:
            shutil.copyfile(folder / entry["copy_of"], folder / entry["file"])
    return family


def _say(folder: Path, said: list[dict[str, Any]]) -> None:
    """Have exiftool write what each photo says."""
    for one in said:
        if one["SourceFile"].endswith(".xmp"):
            Path(one["SourceFile"]).write_text('<?xpacket begin="" id="W5M0MpCehiHzreSzNTczkc9d"?>'
                '<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"/>'
                '</x:xmpmeta><?xpacket end="w"?>', "utf-8")  # fmt: skip
    listed = folder / "said.json"
    listed.write_text(json.dumps(said), "utf-8")
    done = subprocess.run(
        ["exiftool", "-q", "-n", "-m", "-struct", "-api", "QuickTimeUTC=1", "-overwrite_original",
         f"-json={listed}", *(one["SourceFile"] for one in said)],
        capture_output=True, text=True,
    )  # fmt: skip
    listed.unlink()
    if done.returncode or done.stderr.strip():
        raise RuntimeError(f"exiftool could not write the family: {done.stderr}")


def draw_heic() -> None:
    """Draw the two HEIC pictures. Kept in the repository: writing HEIC needs an encoder few have."""
    import pillow_heif  # type: ignore[import-not-found, unused-ignore]

    pillow_heif.register_heif_opener()
    draw("Camera/IMG_0002.HEIC").save(HERE / "flat.heic", quality=70)
    draw("Camera/IMG_0003.HEIC").transpose(STORED[6]).save(HERE / "turned.heic", quality=70)
    (HERE / "turned.heic").write_bytes(_turn_heic((HERE / "turned.heic").read_bytes(), quarters=3))


def _turn_heic(data: bytes, quarters: int) -> bytes:
    """Say in the file itself, as phones do, that its picture is shown turned (`irot`)."""

    def box(kind: bytes, start: int, end: int, skip: int = 8) -> tuple[int, int]:
        at = start + skip
        while at < end:
            size = int.from_bytes(data[at : at + 4], "big")
            if data[at + 4 : at + 8] == kind:
                return at, at + size
            at += size
        raise ValueError(f"no {kind!r}")

    meta = box(b"meta", 0, len(data), 0)
    places = box(b"iloc", *meta, 12)
    properties = box(b"iprp", *meta, 12)
    every = box(b"ipco", *properties)
    owners = box(b"ipma", *properties)
    assert (
        data[owners[0] + 8] == 0 and data[owners[0] + 11] & 1 == 0
    )  # short item and property numbers
    count, at = 0, every[0] + 8
    while at < every[1]:
        count, at = count + 1, at + int.from_bytes(data[at : at + 4], "big")
    out = bytearray(data)
    first = owners[0] + 16 + 2  # how many properties the first item, the picture, has
    has = out[first]
    out[first] = has + 1
    out[first + 1 + has : first + 1 + has] = bytes([0x80 | (count + 1)])
    out[every[1] : every[1]] = struct.pack(">I4sB", 9, b"irot", quarters)
    for start, more in ((meta[0], 10), (properties[0], 10), (every[0], 9), (owners[0] + 9, 1)):
        out[start : start + 4] = (int.from_bytes(out[start : start + 4], "big") + more).to_bytes(
            4, "big"
        )
    # The picture itself moved by ten bytes: say so where it is (one item, one base offset).
    assert data[places[0] + 8 : places[0] + 16] == bytes([0, 0, 0, 0, 0x44, 0x40, 0, 1])
    base = places[0] + 20
    out[base : base + 4] = (int.from_bytes(data[base : base + 4], "big") + 10).to_bytes(4, "big")
    return bytes(out)


if __name__ == "__main__":
    if sys.argv[1:] == ["--heic"]:
        draw_heic()
    else:
        made = build(Path(sys.argv[1]))
        print(f"{len(made.photos) - len(made.without)} files in {made.folder}")
