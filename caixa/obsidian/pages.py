"""The notes of vaults on the box's own pages (Istanbul/Obsidian, D35): the group Obsidian in the left bar, one card for all vaults
on the dashboard with its part of the years, and a row in the find box for each note.

The page of the notes is `caixa.obsidian.reader`'s. What is said here comes from the box's database."""

from __future__ import annotations

import json
from collections import Counter
from typing import Any

from caixa.box import Box
from caixa.vaults.names import plural

from . import FOLDER, store, there

_PAGE = f"{FOLDER}/index.html"


def _counts(box: Box) -> dict[str, int]:
    """The vaults that have notes, and how many each has."""
    if not there(box):
        return {}
    with box.master(read_only=True) as master:
        many = store.counts(master)
        return {one.name: many[one.name] for one in store.vaults(master) if many[one.name]}


def links(box: Box) -> list[dict[str, Any]]:
    """The group in the left bar: each vault, and how many notes it has."""
    entries = [{"label": name, "href": _PAGE + store.page(name), "count": many} for name, many in _counts(box).items()]
    return [{"group": FOLDER, "links": entries}] if entries else []


def sources(box: Box) -> list[dict[str, Any]]:
    """All notes of the box as one source of it, for its dashboard. A note is of the day it was written. Where only the date of its
    file says that, it is counted and not dated: such a date is often that of a copy."""
    counts = _counts(box)
    if not counts:
        return []
    with box.master(read_only=True) as master:
        size = store.size(master)
        days = store.days(master)
    months: Counter[str] = Counter()
    for day, many in days.items():
        months[day[:7]] += many
    line = f"in {next(iter(counts))}" if len(counts) == 1 else f"in {plural(len(counts), 'vault', 'vaults')}"
    first, last = min(days, default=""), max(days, default="")
    if first:
        line += f" · {first[:4]}" + (f"–{last[:4]}" if last[:4] != first[:4] else "")
    many = sum(counts.values())
    return [
        {
            "name": FOLDER, "slug": store.COLLECTOR, "items": many, "files": many, "bytes": size, "months": dict(months),
            "first": first, "last": last, "href": _PAGE + (store.page(next(iter(counts))) if len(counts) == 1 else ""), "line": line,
        }
    ]  # fmt: skip


def found(box: Box) -> list[dict[str, Any]]:
    """The find box's rows: each note by its title and its other names, with the vault and the folder it is in."""
    if not there(box):
        return []
    with box.master(read_only=True) as master:
        notes = store.titles(master)
    return [
        {
            "n": one.title, "k": store.KIND, "h": _PAGE + store.page(one.vault, one.path), "a": json.loads(one.aliases),
            "s": " · ".join(filter(None, (one.vault, one.path.rpartition("/")[0], one.day, "deleted in the vault" if one.gone else ""))),
        }
        for one in notes
    ]  # fmt: skip


__all__ = ["found", "links", "sources"]
