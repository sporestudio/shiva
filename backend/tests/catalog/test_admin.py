"""Tests of the admin site: takedowns work at once, without a deploy."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

import pytest
from django.urls import reverse

from catalog.models import AuthorIdentity, Edition, Rights, TakedownRequest, Work
from tests.catalog.factories import make_author, make_edition

if TYPE_CHECKING:
    from django.test import Client

pytestmark = pytest.mark.django_db


def run_action(client: Client, model: str, action: str, pk: int) -> None:
    """Run an admin action on one record, as a click would."""
    response = client.post(
        reverse(f"admin:catalog_{model}_changelist"), {"action": action, "_selected_action": [pk]}, follow=True
    )
    assert response.status_code == 200


@pytest.mark.parametrize("model", ["work", "edition", "file"])
def test_items_can_be_hidden_and_shown_again(admin_client: Client, model: str) -> None:
    """Every level of the catalog can be taken down on its own."""
    edition = make_edition()
    item = {"work": edition.work, "edition": edition, "file": edition.files.get()}[model]

    run_action(admin_client, model, "hide", item.pk)
    item.refresh_from_db()
    assert item.hidden_at is not None

    run_action(admin_client, model, "unhide", item.pk)
    item.refresh_from_db()
    assert item.hidden_at is None


@pytest.mark.parametrize("model", ["work", "edition", "file"])
def test_items_cannot_be_deleted(admin_client: Client, model: str) -> None:
    """The next ingest would bring them back, visible."""
    edition = make_edition()
    item = {"work": edition.work, "edition": edition, "file": edition.files.get()}[model]

    page = admin_client.post(reverse(f"admin:catalog_{model}_delete", args=[item.pk]), {"post": "yes"})

    assert page.status_code == 403
    item.refresh_from_db()


def test_what_came_from_a_source_keeps_its_identity(admin_client: Client) -> None:
    """Without it, the next ingest would add the book and the author again."""
    edition = make_edition()
    author = edition.work.authors.get()
    page = reverse("admin:catalog_edition_change", args=[edition.pk])
    assert 'name="source_identifier"' in admin_client.get(page).content.decode()

    Edition.objects.update(source_record={"identifier": "1"})
    AuthorIdentity.objects.create(author=author, source=edition.source, identifier="68")

    assert 'name="source_identifier"' not in admin_client.get(page).content.decode()
    data = {"action": "delete_selected", "_selected_action": [author.pk], "post": "yes"}
    admin_client.post(reverse("admin:catalog_author_changelist"), data)
    assert admin_client.post(reverse("admin:catalog_author_delete", args=[author.pk])).status_code == 403
    author.refresh_from_db()


def test_accepting_a_report_hides_the_book(admin_client: Client) -> None:
    """One click handles a rights claim."""
    work = make_edition().work
    report = TakedownRequest.objects.create(work=work, work_title=work.title, reason="copyright", message="Mine")

    run_action(admin_client, "takedownrequest", "accept_and_hide", report.pk)

    report.refresh_from_db()
    work.refresh_from_db()
    assert report.status == TakedownRequest.Status.ACCEPTED
    assert report.handled_at is not None
    assert work.hidden_at is not None


def test_rejecting_a_report_keeps_the_book(admin_client: Client) -> None:
    """A rejected report is closed and nothing else changes."""
    work = make_edition().work
    report = TakedownRequest.objects.create(work=work, work_title=work.title, reason="other", message="Hm")

    run_action(admin_client, "takedownrequest", "reject", report.pk)

    report.refresh_from_db()
    work.refresh_from_db()
    assert report.status == TakedownRequest.Status.REJECTED
    assert work.hidden_at is None


@pytest.mark.parametrize("model", ["author", "source", "work", "edition", "file", "takedownrequest"])
def test_admin_pages_open(admin_client: Client, model: str) -> None:
    """The lists and the edition form render."""
    edition = make_edition()

    assert admin_client.get(reverse(f"admin:catalog_{model}_changelist")).status_code == 200
    assert admin_client.get(reverse("admin:catalog_edition_change", args=[edition.pk])).status_code == 200


def test_works_saved_in_the_admin_are_searchable(admin_client: Client) -> None:
    """The search text follows what is typed in the admin."""
    author = make_author("Mary Shelley")
    data = {
        "title": "Frankenstein",
        "sort_title": "Frankenstein",
        "authors": [author.pk],
        "subjects": "",
        "editions-TOTAL_FORMS": 0,
        "editions-INITIAL_FORMS": 0,
    }

    assert admin_client.post(reverse("admin:catalog_work_add"), data).status_code == 302
    assert Work.objects.get().search_text == "frankenstein mary shelley"

    renamed = {"name": "Mary W. Shelley", "sort_name": "Shelley, Mary W."}
    assert admin_client.post(reverse("admin:catalog_author_change", args=[author.pk]), renamed).status_code == 302
    assert Work.objects.get().search_text == "frankenstein mary w shelley"


def test_subjects_with_commas_stay_whole(admin_client: Client) -> None:
    """The headings of the libraries are full of them."""
    work = make_edition().work
    work.subjects = ["Shakespeare, William, 1564-1616 -- Adaptations", "Drama"]
    work.save()
    page = reverse("admin:catalog_work_change", args=[work.pk])
    text = admin_client.get(page).context["adminform"].form["subjects"].value()
    data = {"title": "X", "sort_title": "X", "subjects": text, "editions-TOTAL_FORMS": 0, "editions-INITIAL_FORMS": 0}

    data["subjects"] = "\r\n".join(text) if isinstance(text, list) else text
    assert admin_client.post(page, data).status_code == 302

    subjects = work.subjects
    work.refresh_from_db()
    assert work.subjects == subjects
    assert "subjects" not in work.corrected_fields


def test_editions_saved_in_the_admin_are_searchable(admin_client: Client) -> None:
    """A title corrected in the admin is found at once."""
    edition = make_edition("Ema")
    data = {
        "work": edition.work.pk,
        "title": "Emma",
        "language": "en",
        "source": edition.source.pk,
        "source_identifier": edition.source_identifier,
        "contributors-TOTAL_FORMS": 0,
        "contributors-INITIAL_FORMS": 0,
        "rights-TOTAL_FORMS": 0,
        "rights-INITIAL_FORMS": 0,
    }

    assert admin_client.post(reverse("admin:catalog_edition_change", args=[edition.pk]), data).status_code == 302
    edition.work.refresh_from_db()
    assert "emma" in edition.work.search_text


def test_correcting_a_death_year_changes_the_rights_at_once(admin_client: Client) -> None:
    """A wrong year must not leave a protected book downloadable."""
    author = make_author("Ana Ruiz", 1900)
    edition = make_edition("A Book", author=author)
    data = {"name": "Ana Ruiz", "sort_name": "Ruiz, Ana", "death_year": 1990}

    assert admin_client.post(reverse("admin:catalog_author_change", args=[author.pk]), data).status_code == 302

    assert edition.rights.get(country="ES").status == Rights.COPYRIGHTED


@pytest.mark.parametrize("bulk", [True, False])
def test_deleting_an_author_changes_the_rights_at_once(admin_client: Client, *, bulk: bool) -> None:
    """Without an author nobody can say that the book is free."""
    author = make_author("Ana Ruiz", 1900)
    edition = make_edition("A Book", author=author)

    if bulk:
        data = {"action": "delete_selected", "_selected_action": [author.pk], "post": "yes"}
        admin_client.post(reverse("admin:catalog_author_changelist"), data)
    else:
        admin_client.post(reverse("admin:catalog_author_delete", args=[author.pk]), {"post": "yes"})

    assert edition.rights.get(country="ES").status == Rights.UNKNOWN
    edition.work.refresh_from_db()
    assert edition.work.search_text == "a book"


def test_a_hidden_edition_is_not_found_by_its_title(admin_client: Client) -> None:
    """The index follows the takedowns of editions."""
    edition = make_edition("Sense and Sensibility")
    french = make_edition("Raison et Sensibilité", work=edition.work, language="fr")

    run_action(admin_client, "edition", "hide", french.pk)
    edition.work.refresh_from_db()
    assert "raison" not in edition.work.search_text

    run_action(admin_client, "edition", "unhide", french.pk)
    edition.work.refresh_from_db()
    assert "raison" in edition.work.search_text


def test_a_form_cannot_undo_a_takedown_or_accept_a_report(admin_client: Client) -> None:
    """Hiding and accepting only happen through the actions, which do the work."""
    edition = make_edition()
    report = TakedownRequest.objects.create(work=edition.work, work_title="X", reason="other", message="Hm")

    for name, pk in (("work", edition.work.pk), ("edition", edition.pk), ("file", edition.files.get().pk)):
        page = admin_client.get(reverse(f"admin:catalog_{name}_change", args=[pk])).content.decode()
        assert re.search(r'name="[^"]*hidden_at', page) is None
    page = admin_client.get(reverse("admin:catalog_takedownrequest_change", args=[report.pk])).content.decode()
    assert 'name="status"' not in page
