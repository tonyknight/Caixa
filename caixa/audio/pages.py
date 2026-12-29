"""The box's audio on the box's own pages (`caixa.vaults.pages`, for this one kind of vaults)."""

from __future__ import annotations

from functools import partial

from caixa.audio import AUDIO
from caixa.vaults import pages
from caixa.vaults.pages import long, size

about, address = partial(pages.about, AUDIO), partial(pages.address, AUDIO)
links, sources = partial(pages.links_of, AUDIO), partial(pages.sources_of, AUDIO)

__all__ = ["about", "address", "links", "long", "size", "sources"]
