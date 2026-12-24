"""Other sizes of the small thumbnail beside a very large library's own, for the speed trial.

    python tests/speed/thumbnails.py <Master Folder> 400x55 512x60

Each goes in `.qfoto/thumbs/small-<size>/`, drawn from the large ones as qfoto draws them.
"""

from __future__ import annotations

import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image


def main(root: Path, sizes: list[tuple[int, int]]) -> None:
    pool, thumbs = root / ".qfoto/drawn", root / ".qfoto/thumbs"
    for longest, quality in sizes:
        by_file = {}
        for large in pool.glob("*-1080.jpg"):
            with Image.open(large) as image:
                image.thumbnail((longest, longest), Image.Resampling.LANCZOS)
                small = large.with_name(large.name.replace("-1080", f"-{longest}"))
                image.save(small, quality=quality)
            by_file[large.stat().st_ino] = small
        sizes_of = [p.stat().st_size for p in by_file.values()]
        to = thumbs / f"small-{longest}"
        for folder, _, _ in os.walk(thumbs / "large"):
            (to / os.path.relpath(folder, thumbs / "large")).mkdir(parents=True, exist_ok=True)

        def link(entry: str) -> None:
            os.link(by_file[os.stat(entry).st_ino], to / os.path.relpath(entry, thumbs / "large"))

        entries = [f"{f}/{n}" for f, _, names in os.walk(thumbs / "large") for n in names]
        with ThreadPoolExecutor(8) as linking:
            list(linking.map(link, entries, chunksize=1000))
        print(f"{longest} px at {quality}: {sum(sizes_of) / len(sizes_of) / 1024:.1f} KB each")


if __name__ == "__main__":
    main(Path(sys.argv[1]), [(int(a), int(b)) for a, b in (s.split("x") for s in sys.argv[2:])])
