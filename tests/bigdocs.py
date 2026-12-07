"""A box with any number of synthetic documents, for the PDF page's rows (InterfaceUpdates, ticket
20261202-04): `python tests/bigdocs.py <folder> [count]` draws `<folder>/Box/Documents/PDF/PDF.html`
and its pieces. No PDF is made: the page is drawn from the records alone."""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]

from caixa.box import Box  # noqa: E402
from caixa.documents import records  # noqa: E402
from caixa.documents.pages import draw_documents  # noqa: E402

CATEGORIES = ("family", "friends", "business", "acquaintance", None)
TYPES = ("statement", "invoice", "letter", "receipt", "contract")
TAGS = ("Taxes", "Insurance", "Travel", "Health", "Home", "Car")


def build(folder: Path, count: int = 2000, authors: int = 120) -> Box:
    box = Box.create(folder / "Box", name="Big documents box")
    with box.master() as master:
        for n in range(authors):
            if n % 7 == 6:
                continue  # (a name nobody has matched)
            person = master.add_person(f"Author {n:03d}")
            category = CATEGORIES[n % len(CATEGORIES)]
            if category:
                master.set_category([person], category)
        for n in range(count):
            year, month, day = 2000 + n % 25, 1 + n % 12, 1 + n % 27
            author = f"Author {n % authors:03d}"
            item, _ = records.save_document(
                master,
                records.DocumentRecord(
                    format="pdf", original_filename=f"scan {n}.pdf", source_sha256=f"{n:064x}",
                    size=1000 + n, pages=1 + n % 5,
                    file_path=f"Documents/PDF/{year}/{author}/({year}-{month:02d}-{day:02d}) Statement {n}.pdf",
                    title=f"{TYPES[n % 5].capitalize()} number {n}", author=author,
                    type=TYPES[n % 5], date=f"{year}-{month:02d}-{day:02d}", date_precision="day",
                    summary="A summary of the document that says what it is about in a sentence. " * 2,
                ),
                None,
            )
            records.set_tags(master, item, [TAGS[n % 6], TAGS[(n // 6) % 6]], "user")
        master.connection.execute(
            "UPDATE authors SET person_id = (SELECT id FROM people WHERE people.name = authors.name)"
        )
        master.commit()
    draw_documents(box)
    return box


if __name__ == "__main__":
    made = build(Path(sys.argv[1]), *(int(a) for a in sys.argv[2:]))
    print(made.root)
