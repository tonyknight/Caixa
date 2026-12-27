"""Wikidata: which article and which picture belong to someone, and what is known of a radio show."""

from __future__ import annotations

import re
from typing import Any, Iterable, Sequence

from qaudio import names
from qaudio.lookup.asking import Asker
from qaudio.lookup.matching import Wanted

SOURCE = "Wikidata"
AT_ONCE = 50  # what it answers in one go
LIKE = 20  # of one name
SOME = 3  # pictures of someone that are asked for, as the first may have no licence
SPOKEN = re.compile(
    r"\b(radio|podcast|audio|broadcast)", re.IGNORECASE
)  # in what kind of thing it is
NOT_SPOKEN = re.compile(r"\b(station|network|company|band|channel|telescope|episode)\b", re.IGNORECASE)  # fmt: skip
FACTS = {  # of a show: what is told, and where it stands
    "stations": "P449",
    "hosts": "P371",
    "cast": "P161",
    "creators": "P170",
    "writers": "P58",
    "directors": "P57",
    "producers": "P162",
    "genres": "P136",
    "countries": "P495",
}
BEGAN, ENDED = ("P580", "P571", "P577"), ("P582", "P576")
PICTURE, LOGO, KIND, WEBSITE = "P18", "P154", "P31", "P856"


def entities(ask: Asker, ids: Iterable[str], languages: Sequence[str], props: str = "claims|sitelinks") -> dict[str, dict[str, Any]]:  # fmt: skip
    """What is known of each."""
    wanted, found = sorted(set(ids)), {}
    for at in range(0, len(wanted), AT_ONCE):
        said = ask.json(
            SOURCE, action="wbgetentities", ids="|".join(wanted[at : at + AT_ONCE]), props=props, languages="|".join(languages),
            sitefilter="|".join(f"{one}wiki" for one in languages), format="json", formatversion=2,
        )  # fmt: skip
        for one, it in ((said or {}).get("entities") or {}).items():
            if "missing" not in it:
                found[one] = it
    return found


def entity(links: dict[str, list[str]]) -> str | None:
    """Which one it is, from the pages MusicBrainz knows."""
    for address in links.get("wikidata", []):
        if found := re.search(r"/(Q\d+)$", address):
            return found[1]
    return None


def articles(it: dict[str, Any], languages: Sequence[str]) -> list[tuple[str, str]]:
    """Its articles at Wikipedia, by language and title, the wanted language first."""
    pages = it.get("sitelinks") or {}
    return [(one, pages[f"{one}wiki"]["title"]) for one in languages if f"{one}wiki" in pages]


def pictures(it: dict[str, Any], kind: str = PICTURE) -> list[str]:
    """The names of pictures, or logos, at Wikimedia Commons, the best first."""
    return [value for value in values(it, kind) if isinstance(value, str)][:SOME]


def values(it: dict[str, Any], what: str) -> list[Any]:
    """What is said of it, the preferred before the rest; what was found to be wrong is left out."""
    said = [one for one in (it.get("claims") or {}).get(what, []) if one.get("rank") != "deprecated"]  # fmt: skip
    said.sort(key=lambda one: one.get("rank") != "preferred")
    found = []
    for one in said:
        value = (one["mainsnak"].get("datavalue") or {}).get("value")
        if isinstance(value, dict):
            value = value.get("id") or value.get("time")
        if value:
            found.append(value)
    return found


def year(it: dict[str, Any], kinds: Iterable[str]) -> int | None:
    for kind in kinds:
        for value in values(it, kind):
            if found := re.match(r"\+(\d{4})-", str(value)):
                return int(found[1])
    return None


# --- Shows -----------------------------------------------------------------------------------------------


def show(ask: Asker, wanted: Wanted, languages: Sequence[str]) -> dict[str, Any]:
    """Which show it is: `state` is `found`, `check` (the owner has to choose) or `nobody`."""
    if wanted.entity:
        ids, by = [wanted.entity], "chosen"
    else:
        ids, by = _alike(ask, wanted.name, languages), "name"
    known = entities(ask, ids, languages, "labels|aliases|descriptions|claims|sitelinks")
    called = _names_of(ask, known.values(), languages)
    if by == "name":
        known = {one: it for one, it in known.items() if _is_called(it, wanted.keys) and _is_spoken(it, called)}  # fmt: skip
    if not known:
        return {"state": "nobody"}
    fitting = [one for one, it in known.items() if by == "chosen" or _fits(it, wanted.years)]
    if len(fitting) != 1:
        return {"state": "check", "candidates": [_candidate(one, it, called) for one, it in known.items()]}  # fmt: skip
    one = fitting[0]
    return {"state": "found", "by": by, "wikidata": one, "facts": _facts(known[one], called), "entity": known[one]}  # fmt: skip


def _alike(ask: Asker, name: str, languages: Sequence[str]) -> list[str]:
    """It finds what begins with the words asked for, so `The` is tried and left out."""
    bare = re.sub(r"^the\s+(?=\S)", "", name, flags=re.IGNORECASE)
    found: dict[str, None] = {}
    for language in languages:
        for asked in (bare, f"The {bare}"):
            said = ask.json(
                SOURCE, action="wbsearchentities", search=asked, language=language, uselang=language, type="item", limit=LIKE,
                format="json", formatversion=2,
            )  # fmt: skip
            found.update({one["id"]: None for one in (said or {}).get("search", [])})
    return list(found)[:AT_ONCE]


def _names_of(ask: Asker, all: Iterable[dict[str, Any]], languages: Sequence[str]) -> dict[str, str]:  # fmt: skip
    """What everything is called that these are said to be, or to have."""
    ids = {
        value for it in all for kind in (KIND, *FACTS.values()) for value in values(it, kind)
        if re.fullmatch(r"Q\d+", str(value))
    }  # fmt: skip
    found = {}
    for one, it in entities(ask, ids, languages, "labels").items():
        labels = it.get("labels") or {}
        for language in languages:
            if language in labels:
                found[one] = labels[language]["value"]
                break
    return found


def _is_called(it: dict[str, Any], keys: Iterable[str]) -> bool:
    said = [one["value"] for one in (it.get("labels") or {}).values()]
    said += [one["value"] for some in (it.get("aliases") or {}).values() for one in some]
    return not {names.key(one) for one in said}.isdisjoint(keys)


def _is_spoken(it: dict[str, Any], called: dict[str, str]) -> bool:
    kinds = [called.get(one, "") for one in values(it, KIND)]
    return any(SPOKEN.search(one) and not NOT_SPOKEN.search(one) for one in kinds)


def _fits(it: dict[str, Any], years: tuple[int, int] | None) -> bool:
    """Whether the episodes here are from the time it ran; a year more or less is let pass."""
    began, ended = year(it, BEGAN), year(it, ENDED)
    if years is None:
        return True
    return (began is None or years[1] >= began - 1) and (ended is None or years[0] <= ended + 1)


def _facts(it: dict[str, Any], called: dict[str, str]) -> dict[str, Any]:
    facts: dict[str, Any] = {"began": year(it, BEGAN), "ended": year(it, ENDED)}
    for what, where in FACTS.items():
        facts[what] = [called[one] for one in values(it, where) if one in called]
    facts["website"] = next(iter(values(it, WEBSITE)), None)
    return {key: value for key, value in facts.items() if value}


def _candidate(one: str, it: dict[str, Any], called: dict[str, str]) -> dict[str, Any]:
    labels, about = it.get("labels") or {}, it.get("descriptions") or {}
    facts = _facts(it, called)
    kept = {
        "id": one,
        "name": next((said["value"] for said in labels.values()), one),
        "about": next((said["value"] for said in about.values()), None),
        **{key: facts.get(key) for key in ("began", "ended", "stations")},
    }
    return {key: value for key, value in kept.items() if value}
