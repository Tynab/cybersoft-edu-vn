from __future__ import annotations

import unicodedata


def entity_key(name: str) -> str:
    """Return the canonical key used to merge entities that differ only in case, width or spacing."""
    return " ".join(unicodedata.normalize("NFKC", name).casefold().split())
