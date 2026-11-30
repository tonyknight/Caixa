"""The section contract (InterfaceUpdates R2): one way for every source to land in the box.

A `Section` says where it sits in the sidebar (`group`, `order`, and `parent` for an entry under
another), how many it holds (`count`), its dashboard `card` (a fixed shape, so no source can make
its card grow), its `page` in the box and how to `draw` it, the lists it writes as `data`, the
`roles` by which its items link to identities, and the service methods its page uses when Caixa is
running (`served`). A source not imported yet is `planned`: its card is drawn dashed.

`register` adds one, `sections` gives them all in sidebar order (by group, then order), and
`unregister` takes one away (for tests).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Mapping, Optional, Sequence, Union

#: The sidebar's groups, in order (D2): Caixa (everyone), Identities (the categories), Collections.
GROUPS = ("caixa", "identities", "collections")
GROUP_LABELS = {"caixa": "Caixa", "identities": "Identities", "collections": "Collections"}
#: A card's sparkline and its identities with the most items, at most.
SPARK, TOP = 16, 3


@dataclass(frozen=True)
class Card:
    """A dashboard card: always the same shape, whatever the section holds."""

    count: int
    line: str
    spark: Sequence[float] = ()
    top: Sequence[str] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "spark", tuple(self.spark)[-SPARK:])
        object.__setattr__(self, "top", tuple(self.top)[:TOP])


@dataclass(frozen=True)
class Child:
    """An entry under a section that each box has its own of: a subcategory, a mail account."""

    key: str
    label: str
    page: str
    count: int
    depth: int = 1  # 1 just under the section, 2 under one of those
    category: Optional[str] = None  # an identity category's drop target (`data-category`)
    sub: Optional[int] = None  # and its subcategory (`data-sub`)


@dataclass(frozen=True)
class Section:
    """One entry of the sidebar, its card, its page and its data (see the module text)."""

    key: str
    label: str
    group: str
    order: int
    page: str
    count: Callable[[Any], int]
    card: Optional[Callable[[Any], Card]] = None
    #: one page's content, or `{path: (heading, content)}` for several, or None (drawn elsewhere)
    draw: Optional[Callable[[Any, Any], Union[None, str, Mapping[str, tuple[str, str]]]]] = None
    data: Optional[Callable[[Any], Mapping[str, list[Any]]]] = None
    roles: tuple[str, ...] = ()
    served: tuple[str, ...] = ()
    parent: Optional[str] = None
    planned: bool = False
    hidden: bool = False  # drawn, but in neither the sidebar nor the dashboard
    children: Optional[Callable[[Any], Sequence[Child]]] = None
    category: Optional[str] = None  # the identity category it shows: a drop target when served
    extra: Mapping[str, Any] = field(default_factory=dict)

    @property
    def path(self) -> str:
        """The page's file in the box, without its view (`#family`)."""
        return self.page.split("#", 1)[0]


_REGISTRY: dict[str, Section] = {}


def register(section: Section) -> None:
    if section.group not in GROUPS:
        raise ValueError(f"A section's group is one of {', '.join(GROUPS)}, not '{section.group}'.")
    _REGISTRY[section.key] = section


def unregister(key: str) -> None:
    _REGISTRY.pop(key, None)


def sections() -> list[Section]:
    """Every section, in sidebar order."""
    from caixa.shell import builtin  # noqa: F401  (the box's own register on import)

    return sorted(_REGISTRY.values(), key=lambda s: (GROUPS.index(s.group), s.order, s.key))


__all__ = [
    "Card",
    "Child",
    "GROUPS",
    "GROUP_LABELS",
    "Section",
    "register",
    "sections",
    "unregister",
]
