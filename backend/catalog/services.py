"""Operations on the catalog that the admin, the ingest and the API share."""

from __future__ import annotations

from typing import TYPE_CHECKING

from django.db import transaction
from django.db.models import Exists, F, OuterRef, Q, Subquery, Sum
from django.db.models.functions import Coalesce

from catalog.models import Edition, RightsStatus, TakedownRequest, Work
from catalog.rights import COUNTRIES, RightsHolder, assess
from catalog.text import normalize

if TYPE_CHECKING:
    from datetime import date


def index_work(work: Work) -> None:
    """Refresh the text a work is found by: its titles and its authors.

    Call it after changing a title, an edition or an author. It covers the
    edition titles, so a translation is found by its own title, unless a takedown hides it.

    Args:
        work: The work to index, already saved with its authors.
    """
    titles = [work.title, *work.editions.filter(hidden_at=None).order_by("id").values_list("title", flat=True)]
    names = work.authors.order_by("id").values_list("name", flat=True)
    parts = dict.fromkeys(normalize(part) for part in (*titles, *names))
    work.search_text = " ".join(part for part in parts if part)
    work.save(update_fields=["search_text"])


def update_rights(edition: Edition, on: date) -> None:
    """Compute and store the rights of an edition in every known country.

    Running it again for the same date leaves the same rows.

    Args:
        edition: The edition, already saved with its contributors.
        on: The date to decide for.
    """
    work = edition.work
    holders = [
        RightsHolder(author.name, "author", author.death_year, work.first_published) for author in work.authors.all()
    ]
    holders += [
        RightsHolder(person.name, person.role, person.death_year, edition.year) for person in edition.contributors.all()
    ]
    # Without the original language nobody can tell, so a translator is needed.
    is_translation = edition.may_be_translated or edition.language != work.original_language
    licence = edition.get_licence_display() if edition.licence else ""
    for country in COUNTRIES:
        result = assess(holders, is_translation=is_translation, open_licence=licence, country=country, on=on)
        RightsStatus.objects.update_or_create(
            edition=edition,
            country=country,
            defaults={"status": result.status, "reason": result.reason, "calculated_on": on},
        )


def refresh_work(work: Work, on: date) -> None:
    """Bring everything computed from a work up to date.

    Call it after any change to the work, its authors, its editions or their
    contributors: a corrected year of death must change the rights at once.

    Args:
        work: The work, already saved.
        on: The date to decide the rights for.
    """
    index_work(work)
    for edition in work.editions.all():
        update_rights(edition, on)


def refresh_outdated_rights(on: date) -> int:
    """Compute again the rights that were decided in another year.

    Each work is locked before it is read: a correction made meanwhile in the
    admin site is either seen here or computed after this.

    Copyright ends on 1 January, so one pass a year is enough. It also covers
    the editions without a status in a country, after adding its table.

    Args:
        on: The date to decide for.

    Returns:
        How many editions were computed.
    """
    outdated = Q()
    for country in COUNTRIES:
        of_this_year = RightsStatus.objects.filter(edition=OuterRef("pk"), country=country, calculated_on__year=on.year)
        outdated |= Q(~Exists(of_this_year))
    keys = list(Edition.objects.filter(outdated).values_list("pk", "work_id"))
    for edition_id, work_id in keys:
        with transaction.atomic():
            work = Work.objects.select_for_update().get(pk=work_id)
            edition = Edition.objects.defer("source_record").filter(pk=edition_id, work=work).first()
            if edition is not None:  # If it was moved to another work, that computed its rights.
                edition.work = work
                update_rights(edition, on)
    return len(keys)


def refresh_popularity() -> int:
    """Bring how much each work is read up to date, to order the results.

    Call it after changing the downloads of many editions.

    Returns:
        How many works changed.
    """
    downloads = (
        Edition.objects.filter(work=OuterRef("pk")).order_by().values("work").annotate(total=Sum("source_downloads"))
    )
    works = Work.objects.annotate(downloads=Coalesce(Subquery(downloads.values("total")), 0))
    return works.exclude(popularity=F("downloads")).update(popularity=F("downloads"))


def report_problem(work: Work, reason: TakedownRequest.Reason, message: str, contact_email: str = "") -> None:
    """Keep a report for the admin site, where the book can be hidden at once.

    Args:
        work: The book it is about. Its title is kept, in case it is deleted.
        reason: What the report is about.
        message: The explanation.
        contact_email: Where to answer; empty when the person did not say.
    """
    TakedownRequest.objects.create(
        work=work, work_title=work.title, reason=reason, message=message, contact_email=contact_email
    )
