"""Made-up home videos, for the tests of who and what is in them: `videos(folder, name, …)`."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Mapping, Sequence

from video_family import film, tags


def videos(
    folder: Path,
    *names: str,
    people: Mapping[str, Sequence[str]] = {},
    keywords: Mapping[str, Sequence[str]] = {},
) -> Path:
    """A folder with a video of each of these names, each a film of its own. `people` and `keywords` are what the files of some
    of them have in their fields."""

    def make(name: str) -> None:
        film(folder / name, "avc", sum(name.encode()), 0.4)
        said = {
            "XMP_PersonInImage": list(people.get(name, ())),
            "XMP_Subject": list(keywords.get(name, ())),
        }
        if any(said.values()):
            tags(**{field: them for field, them in said.items() if them})(folder / name)

    folder.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(4) as workers:
        list(workers.map(make, names))
    return folder
