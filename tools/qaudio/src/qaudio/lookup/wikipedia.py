"""Wikipedia: the text about someone or something, which is the beginning of its article."""

from __future__ import annotations

from typing import Any, Sequence

from qaudio.lookup.asking import Asker

SOURCE = "Wikipedia"
AT_ONCE = 20  # beginnings of articles it gives in one go
LICENCE = {
    "licence": "CC BY-SA 4.0",
    "licence_link": "https://creativecommons.org/licenses/by-sa/4.0/",
}


def texts(ask: Asker, language: str, titles: Sequence[str]) -> dict[str, dict[str, Any]]:
    """By title; what there is not, or has no text, is left out. `shows` is the picture of the article, when it is a free one."""
    found = {}
    wanted = list(dict.fromkeys(titles))
    for at in range(0, len(wanted), AT_ONCE):
        some = wanted[at : at + AT_ONCE]
        pages = ask.query(
            SOURCE, language, prop="extracts|info|pageimages", exintro=1, explaintext=1, exlimit="max", inprop="url", redirects=1,
            piprop="name", pilicense="free", pilimit="max", titles="|".join(some),
        )  # fmt: skip
        for title, page in pages.items():
            if (page.get("extract") or "").strip():
                found[title] = {
                    "title": page["title"],
                    "language": language,
                    "link": page.get("fullurl") or "",
                    "revision": page.get("lastrevid"),
                    "text": page["extract"].strip(),
                    **LICENCE,
                    **({"shows": shown.replace("_", " ")} if (shown := page.get("pageimage")) else {}),
                }  # fmt: skip
    return found
