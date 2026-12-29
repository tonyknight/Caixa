"""An artist who is both in the audio and in the videos of a box (Istanbul/QVideo, D37): each page leads to the other, and what
qaudio found out about them is not looked up again for the videos.

They are the same when both tools compare their names as one. Artists are no identities, so nothing of this is in the box's
own database: the links are in the vaults, beside those that a person wrote there, which stay.
"""

from __future__ import annotations

import traceback
from collections import defaultdict
from pathlib import Path
from typing import TYPE_CHECKING, Any, Iterator, NamedTuple

from caixa import undo
from caixa.audio import AUDIO
from caixa.vaults import INDEX, Vaults, pages
from caixa.video import VIDEO

if TYPE_CHECKING:
    from caixa.box import Box


class _Vault(NamedTuple):
    kind: Vaults
    path: Path
    artists: list[Any]


def meet(box: "Box") -> None:
    """Bring the links in step with who is in the vaults now, and hand over what is known. Whatever is wrong with a vault, the
    others are seen to, and so are the box's pages."""
    music, films = list(_open(AUDIO, box)), list(_open(VIDEO, box))
    _hand_over(music, films)
    for here, there in ((music, films), (films, music)):
        to: dict[str, list[str]] = defaultdict(list)
        for vault in there:
            for one in vault.artists:
                link = pages.address(vault.kind, vault.path.name)
                to[one.key].append(f"../../{link}&{one.link.partition('#')[2]}")
        for vault in here:
            _lead(box, vault, to)


def _open(kind: Vaults, box: "Box") -> Iterator[_Vault]:
    for path, _ in pages.shown(kind, box) if kind.installed else ():
        try:
            yield _Vault(kind, path, kind.artists(path))
        except (kind.error, OSError):
            continue  # (Settings says what is wrong with it)
        except Exception:
            traceback.print_exc()


def _hand_over(music: list[_Vault], films: list[_Vault]) -> None:
    try:
        if music and any(vault.artists for vault in films):
            known = [one for vault in music for one in AUDIO.commands.found_out(vault.path)]
            for vault in films if known else ():
                VIDEO.when_free(VIDEO.commands.learn, vault.path, known)
    except (AUDIO.error, VIDEO.error, OSError):
        return
    except Exception:
        traceback.print_exc()


def _lead(box: "Box", vault: _Vault, to: dict[str, list[str]]) -> None:
    """Write the links of a vault that are not as they should be."""
    ours = tuple(f"../../{kind.folder}/{Path(INDEX).name}#vault=" for kind in (AUDIO, VIDEO))
    links = {}
    for one in vault.artists:
        now, wanted = [link for link in one.pages if link.startswith(ours)], to.get(one.key, [])
        if now != wanted:
            links[one.name] = [link for link in one.pages if link not in now] + wanted
    if not links:
        return
    kind, by_person = vault.kind, vault.kind.commands.by_person
    try:
        before = by_person(vault.path)
        kind.when_free(kind.write_links, box, vault.path, links)
        undo.not_by_a_person(box, kind, vault.path, before, by_person(vault.path))
    except (kind.error, OSError):
        return
    except Exception:
        traceback.print_exc()


__all__ = ["meet"]
