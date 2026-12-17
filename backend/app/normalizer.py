from __future__ import annotations

import re
from typing import Optional

_WHITESPACE_RE = re.compile(r"\s+")
_ISBN_CLEAN_RE = re.compile(r"[\s-]+")


def normalize_title(title: str) -> str:
    """Collapse repeated whitespace, trim edges, and casefold for comparison."""
    return _WHITESPACE_RE.sub(" ", title.strip()).casefold()


def normalize_isbn(isbn: Optional[str]) -> Optional[str]:
    """Strip spaces and hyphens and uppercase trailing X check digit."""
    if isbn is None:
        return None
    cleaned = _ISBN_CLEAN_RE.sub("", isbn).upper()
    return cleaned or None


def is_valid_isbn_format(isbn: Optional[str]) -> bool:
    """Accept omitted ISBN, 10-digit ISBN (optional X), or 13-digit ISBN."""
    norm = normalize_isbn(isbn)
    if norm is None:
        return True
    if len(norm) == 10 and norm[:-1].isdigit() and (norm[-1].isdigit() or norm[-1] == "X"):
        return True
    if len(norm) == 13 and norm.isdigit():
        return True
    return False
