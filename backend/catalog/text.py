"""Text normalisation shared by the search index and the search queries."""

from __future__ import annotations

import re
import unicodedata

NOT_WORD = re.compile(r"[^\w]+")


def normalize(text: str) -> str:
    """Reduce a text to lowercase words without accents or punctuation.

    Both sides of a search go through this function, so "Brontë", "bronte"
    and "BRONTË" are the same word.

    Args:
        text: Any text, such as a title or what the reader typed.

    Returns:
        The words separated by single spaces; empty when there are none.
    """
    decomposed = unicodedata.normalize("NFKD", text)
    without_accents = "".join(char for char in decomposed if not unicodedata.combining(char))
    return NOT_WORD.sub(" ", without_accents.casefold()).strip()
