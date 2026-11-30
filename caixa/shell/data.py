"""A section's lists as data files beside its page (InterfaceUpdates R3, D6, D11).

A list is written as pieces of at most `MAX_PIECE` bytes in a hidden `.data/` folder beside the page
that shows it, `<key>-<n>.js`, each the text

    Caixa.piece({"key": "identities", "n": 1, "of": 3, "rows": [...]});

From disk the page loads them with script tags (browsers refuse to `fetch` local files); served by
`caixa serve` it fetches them and reads the JSON between `Caixa.piece(` and `);`. A row larger than
the limit is a piece of its own, never split. An empty list is one piece with no rows, so the page
knows it is empty rather than missing.
"""

from __future__ import annotations

import json
from typing import Any, Sequence

#: A piece's largest size in bytes (R15).
MAX_PIECE = 2 * 1024 * 1024
#: The folder beside a page that holds its data (D11): hidden, so Finder does not show it.
FOLDER = ".data"
PREFIX, SUFFIX = "Caixa.piece(", ");\n"


def _text(key: str, n: int, of: int, rows: Sequence[Any]) -> str:
    body = json.dumps({"key": key, "n": n, "of": of, "rows": list(rows)},
                      ensure_ascii=False, separators=(",", ":"))  # fmt: skip
    return PREFIX + body.replace("</", "<\\/") + SUFFIX


def pieces(key: str, rows: Sequence[Any], limit: int = MAX_PIECE) -> list[tuple[str, str]]:
    """`[(file name, text)]`: the list split into pieces of at most `limit` bytes."""
    overhead = len(_text(key, 999_999, 999_999, []).encode("utf-8"))
    groups: list[list[Any]] = [[]]
    size = overhead
    for row in rows:
        width = len(json.dumps(row, ensure_ascii=False, separators=(",", ":")).encode("utf-8")) + 1
        if groups[-1] and size + width > limit:
            groups.append([])
            size = overhead
        groups[-1].append(row)
        size += width
    of = len(groups)
    return [(f"{key}-{n}.js", _text(key, n, of, group)) for n, group in enumerate(groups, start=1)]


__all__ = ["FOLDER", "MAX_PIECE", "pieces"]
