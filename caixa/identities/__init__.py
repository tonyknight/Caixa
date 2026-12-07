"""Identities: the people, businesses and organizations of the box, and the names found for them.

Every person of the box (`people`) is an identity with a kind. Imports find names that could be
identities (a document's author, a tag in a file name, later a photo's tag): each is matched to an
identity, made into a new one, or kept as a plain tag (`found_names`). See `authors` for documents'
authors.
"""

from __future__ import annotations

import unicodedata

#: The kinds of identity (migration 8).
KINDS = ("person", "business", "organization")


def fold(name: str) -> str:
    """A name with case, spacing and accents aside: how names are compared and found names keyed."""
    decomposed = unicodedata.normalize("NFKD", name or "")
    bare = "".join(c for c in decomposed if not unicodedata.combining(c))
    return " ".join(bare.casefold().split())


__all__ = ["KINDS", "fold"]
