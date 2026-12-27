"""Wikimedia Commons: where a picture is, who made it, and under which licence it may be shown."""

from __future__ import annotations

import html
import re
from typing import Any, Sequence

from qaudio.lookup.asking import Asker

SOURCE = "Wikimedia Commons"
WIDTH = 1280  # pixels: one of the few widths that Wikimedia has ready
AT_ONCE = 50
SAID = {"by": ("Artist", "Credit"), "licence": ("LicenseShortName", "UsageTerms"), "licence_link": ("LicenseUrl",)}  # fmt: skip


def pictures(ask: Asker, files: Sequence[str]) -> dict[str, dict[str, Any]]:
    """By the name of the file. One without a licence is left out."""
    found = {}
    wanted = list(dict.fromkeys(files))
    for at in range(0, len(wanted), AT_ONCE):
        some = wanted[at : at + AT_ONCE]
        titles = "|".join(f"File:{one}" for one in some)
        pages = ask.query(SOURCE, prop="imageinfo", iiprop="url|extmetadata|mime", iiurlwidth=WIDTH, titles=titles)  # fmt: skip
        for title, page in pages.items():
            about = next(iter(page.get("imageinfo") or []), None)
            if not about:
                continue
            more = about.get("extmetadata") or {}
            kept = {
                "address": about.get("thumburl") or about.get("url"),
                "link": about.get("descriptionurl"),
                **{key: next((text for one in keys if (text := _text(more.get(one)))), None) for key, keys in SAID.items()},
            }  # fmt: skip
            if kept["licence"] and kept["address"]:
                found[title.removeprefix("File:")] = {
                    key: value for key, value in kept.items() if value
                }
    return found


def _text(said: dict[str, Any] | None) -> str:
    """What stands there, without its HTML."""
    bare = re.sub(r"<(style|script)\b.*?</\1>|<[^>]*>", " ", str((said or {}).get("value") or ""), flags=re.DOTALL)  # fmt: skip
    return " ".join(html.unescape(bare).split())
