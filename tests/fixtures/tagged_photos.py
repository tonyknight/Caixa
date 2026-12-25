"""Made-up photos with people in them, as a photo program tags them: `tagged(folder, …)`."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any, Sequence

from PIL import Image


def tagged(folder: Path, *photos: Sequence[Any]) -> Path:
    """`(file name, the people in it, its nested tags)` for each photo; the folder they are in. Each is a
    picture of its own, taken on a day of its own, or on the one that stands fourth (`2023:07:04`; "" for none). Fifth may stand the faces marked in it: whose, and
    how wide each is (of 1)."""
    folder.mkdir(parents=True, exist_ok=True)
    said = []
    for name, people, tags, *more in photos:
        shade = sum(name.encode()) * 7919 % (1 << 24)
        Image.new("RGB", (96, 64), (shade >> 16, shade >> 8 & 255, shade & 255)).save(folder / name)
        date = more[0] if more else f"2023:07:{shade % 28 + 1:02}"
        faces = more[1] if len(more) > 1 else {}
        said.append({
            "SourceFile": str(folder / name), "XMP-iptcExt:PersonInImage": list(people),
            "XMP-lr:HierarchicalSubject": list(tags),
            **({"ExifIFD:DateTimeOriginal": f"{date} 10:{shade % 60:02}:00"} if date else {}),
            **({"XMP-mwg-rs:RegionInfo": {
                "AppliedToDimensions": {"W": 96, "H": 64, "Unit": "pixel"},
                "RegionList": [
                    {"Name": who, "Type": "Face", "Area": {"X": .5, "Y": .5, "W": wide, "H": wide, "Unit": "normalized"}}
                    for who, wide in faces.items()
                ],
            }} if faces else {}),
        })  # fmt: skip
    listed = folder / "said.json"
    listed.write_text(json.dumps(said), encoding="utf-8")
    subprocess.run(
        ["exiftool", "-q", "-overwrite_original", "-codedcharacterset=utf8", f"-json={listed}", str(folder)],
        check=True, capture_output=True,
    )  # fmt: skip
    listed.unlink()
    return folder
