"""A small program that builds on qfoto, as Caixa will: it puts photos into a box beside other pages,
gives everyone a page with their faces and photos, and says so to the gallery. It uses nothing of qfoto
but `qfoto.commands`.

    python another_program.py <folder of photos> <box>
"""

from __future__ import annotations

import html
import json
import sys
from pathlib import Path
from urllib.parse import quote

from qfoto import commands

CONTACTS = {"Ana Silva": "Ana Maria Silva"}  # what this program knows better than the photos


def main(source: Path, box: Path) -> None:
    photos = box / "photos"
    seen = []
    result = commands.take_in(
        photos,
        source,
        workers=4,
        progress=lambda done, total, name: seen.append((done, total)),
        time_zone="Europe/Lisbon",
    )
    everyone = commands.people(photos)
    (box / "people").mkdir(exist_ok=True)
    said = []
    links = []
    for number, one in enumerate(everyone, 1):
        page = f"people/{number}.html"
        name = CONTACTS.get(one.name, one.name)
        said.append(commands.Person(name, one.names, f"../{page}"))
        links.append(f'<li><a href="{page}">{html.escape(name)}</a> {one.photos}</li>')
        _person(box / page, name, one, commands.photos_of(photos, one.name))
    commands.write_people(photos, said, commands.Back("My box", "../index.html"))
    _page(box / "index.html", "My box", f'<ul>{"".join(links)}</ul><a href="photos/index.html">Photos</a>')  # fmt: skip
    report = commands.scan(photos)
    print(
        json.dumps(
            {
                "taken": len(result.of("transferred")),
                "failed": len(result.of("failed")),
                "progress": seen[-1],
                "people": {one.name: one.photos for one in commands.people(photos)},
                "changed": len(report.added) + len(report.changed) + len(report.missing),
            }
        )
    )


def _person(path: Path, name: str, one: commands.Someone, photos: list[commands.Photo]) -> None:
    """A person's page, in the folder `people`, so all links go up first."""
    faces = "".join(
        f'<a href="{_to(face.photo)}"><img class="face" src="{_to(face.file)}" alt=""></a>'
        for face in one.faces
    )
    pictures = "".join(
        f'<a href="{_to(photo.link)}"><img src="{_to(photo.thumbnail)}" alt=""> {photo.taken}</a>'
        for photo in photos
        if photo.thumbnail
    )
    _page(path, name, f'{faces}<a class="all" href="{_to(one.gallery)}">All photos</a>{pictures}')


def _to(link: str) -> str:
    path, mark, rest = link.partition("#")
    return html.escape(f"../photos/{quote(path)}{mark}{rest}")


def _page(path: Path, title: str, inside: str) -> None:
    title = html.escape(title)
    head = f'<!DOCTYPE html><meta charset="utf-8"><title>{title}</title><h1>{title}</h1>'
    path.write_text(head + inside, "utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
