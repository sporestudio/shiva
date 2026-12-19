"""Operations on the catalog that the admin, the ingest and the API share."""

from __future__ import annotations

from typing import TYPE_CHECKING

from catalog.text import normalize

if TYPE_CHECKING:
    from catalog.models import Work


def index_work(work: Work) -> None:
    """Refresh the text a work is found by: its titles and its authors.

    Call it after changing a title, an edition or an author. It covers the
    edition titles, so a translation is found by its own title.

    Args:
        work: The work to index, already saved with its authors.
    """
    titles = [work.title, *work.editions.order_by("id").values_list("title", flat=True)]
    names = work.authors.order_by("id").values_list("name", flat=True)
    parts = dict.fromkeys(normalize(part) for part in (*titles, *names))
    work.search_text = " ".join(part for part in parts if part)
    work.save(update_fields=["search_text"])
