"""Admin site for the catalog, with immediate takedowns."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, ClassVar

from django.contrib import admin
from django.utils import timezone

from catalog.models import Author, Contributor, Edition, File, RightsStatus, Source, TakedownRequest, Work
from catalog.services import index_work, refresh_work

if TYPE_CHECKING:
    from collections.abc import Sequence
    from datetime import datetime

    from django.db.models import QuerySet
    from django.forms import BaseInlineFormSet, ModelForm
    from django.http import HttpRequest


def set_hidden(queryset: QuerySet[Any], when: datetime | None) -> None:
    """Hide or show items, and keep the titles of hidden editions unfindable.

    Args:
        queryset: Works, editions or files.
        when: The time of the takedown, or None to undo it.
    """
    keys = list(queryset.values_list("pk", flat=True))
    queryset.model.objects.filter(pk__in=keys).update(hidden_at=when)
    if queryset.model is Edition:
        for work in Work.objects.filter(editions__in=keys).distinct():
            index_work(work)


@admin.action(description="Hide from the site now")
def hide(_admin: admin.ModelAdmin[Any], _request: HttpRequest, queryset: QuerySet[Any]) -> None:
    """Take the selected items down, in every country."""
    set_hidden(queryset.filter(hidden_at=None), timezone.now())


@admin.action(description="Show on the site again")
def unhide(_admin: admin.ModelAdmin[Any], _request: HttpRequest, queryset: QuerySet[Any]) -> None:
    """Undo a takedown of the selected items."""
    set_hidden(queryset.exclude(hidden_at=None), None)


@admin.register(Author)
class AuthorAdmin(admin.ModelAdmin[Author]):
    """Admin for authors; the years decide the rights."""

    list_display = ("sort_name", "birth_year", "death_year")
    search_fields = ("name", "sort_name")

    def save_model(self, request: HttpRequest, obj: Author, form: ModelForm[Author], change: bool) -> None:  # noqa: FBT001 - Django's signature
        """Save the author and refresh the rights and the index of the works."""
        super().save_model(request, obj, form, change)
        for work in obj.works.all():
            refresh_work(work, timezone.localdate())

    def delete_model(self, request: HttpRequest, obj: Author) -> None:
        """Delete the author; the rights of the works depended on it."""
        works = list(obj.works.all())
        super().delete_model(request, obj)
        for work in works:
            refresh_work(work, timezone.localdate())

    def delete_queryset(self, request: HttpRequest, queryset: QuerySet[Author]) -> None:
        """Delete several authors, with the same care."""
        works = list(Work.objects.filter(authors__in=queryset).distinct())
        super().delete_queryset(request, queryset)
        for work in works:
            refresh_work(work, timezone.localdate())


class EditionInline(admin.TabularInline[Edition, Work]):
    """The editions of a work, to reach them from its page."""

    model = Edition
    fields = ("title", "language", "year", "source", "source_identifier", "hidden_at")
    readonly_fields = ("hidden_at",)
    extra = 0
    show_change_link = True


@admin.register(Work)
class WorkAdmin(admin.ModelAdmin[Work]):
    """Admin for works: home page selection and takedowns."""

    list_display = ("title", "first_published", "is_featured", "hidden_at")
    list_filter = ("is_featured", ("hidden_at", admin.EmptyFieldListFilter))
    search_fields = ("title", "authors__name")
    autocomplete_fields = ("authors",)
    inlines = (EditionInline,)
    readonly_fields = ("hidden_at",)  # through the actions, so an old form cannot undo a takedown
    actions = (hide, unhide)

    def save_related(
        self,
        request: HttpRequest,
        form: ModelForm[Work],
        formsets: list[BaseInlineFormSet[Any, Work, Any]],
        change: bool,  # noqa: FBT001 - Django's signature
    ) -> None:
        """Save the authors and editions, then refresh the rights and the index."""
        super().save_related(request, form, formsets, change)
        refresh_work(form.instance, timezone.localdate())


@admin.register(Source)
class SourceAdmin(admin.ModelAdmin[Source]):
    """Admin for the legal catalogs."""

    list_display = ("name", "access_method", "last_synced_at")
    prepopulated_fields: ClassVar[dict[str, Sequence[str]]] = {"slug": ("name",)}


class ContributorInline(admin.TabularInline[Contributor, Edition]):
    """Translators and illustrators of an edition."""

    model = Contributor
    extra = 0


class RightsStatusInline(admin.TabularInline[RightsStatus, Edition]):
    """The computed rights of an edition. Read-only: the rules decide."""

    model = RightsStatus
    extra = 0
    can_delete = False
    readonly_fields = ("country", "status", "reason", "calculated_on")

    def has_add_permission(self, request: HttpRequest, obj: Edition | None = None) -> bool:  # noqa: ARG002 - Django's signature
        """Forbid adding a status by hand."""
        return False


@admin.register(Edition)
class EditionAdmin(admin.ModelAdmin[Edition]):
    """Admin for editions: contributors, rights and takedowns."""

    list_display = ("title", "language", "source", "source_identifier", "hidden_at")
    list_filter = ("source", "language", ("hidden_at", admin.EmptyFieldListFilter))
    search_fields = ("title", "source_identifier", "work__title")
    autocomplete_fields = ("work",)
    inlines = (ContributorInline, RightsStatusInline)
    readonly_fields = ("hidden_at",)  # through the actions, so an old form cannot undo a takedown
    actions = (hide, unhide)

    def save_related(
        self,
        request: HttpRequest,
        form: ModelForm[Edition],
        formsets: list[BaseInlineFormSet[Any, Edition, Any]],
        change: bool,  # noqa: FBT001 - Django's signature
    ) -> None:
        """Save the contributors, then refresh the rights and the index."""
        super().save_related(request, form, formsets, change)
        refresh_work(form.instance.work, timezone.localdate())


@admin.register(File)
class FileAdmin(admin.ModelAdmin[File]):
    """Admin for files and their takedowns."""

    list_display = ("edition", "format", "size", "converted_from", "hidden_at")
    list_filter = ("format", ("hidden_at", admin.EmptyFieldListFilter))
    list_select_related = ("edition", "converted_from__edition")
    search_fields = ("edition__title",)
    autocomplete_fields = ("edition", "converted_from")
    readonly_fields = ("hidden_at",)  # through the actions, so an old form cannot undo a takedown
    actions = (hide, unhide)


@admin.action(description="Accept, and hide the book now")
def accept_and_hide(_admin: admin.ModelAdmin[Any], _request: HttpRequest, queryset: QuerySet[TakedownRequest]) -> None:
    """Accept the selected reports and take their books down."""
    now = timezone.now()
    Work.objects.filter(takedown_requests__in=queryset, hidden_at=None).update(hidden_at=now)
    queryset.update(status=TakedownRequest.Status.ACCEPTED, handled_at=now)


@admin.action(description="Reject")
def reject(_admin: admin.ModelAdmin[Any], _request: HttpRequest, queryset: QuerySet[TakedownRequest]) -> None:
    """Close the selected reports without changing the books."""
    queryset.update(status=TakedownRequest.Status.REJECTED, handled_at=timezone.now())


@admin.register(TakedownRequest)
class TakedownRequestAdmin(admin.ModelAdmin[TakedownRequest]):
    """Admin for the problems that readers and rights holders report."""

    list_display = ("work_title", "reason", "status", "created_at", "handled_at")
    list_filter = ("status", "reason")
    search_fields = ("work_title", "message", "contact_email")
    # The status only changes through the actions: accepting also hides the book.
    readonly_fields = (
        "work",
        "work_title",
        "reason",
        "message",
        "contact_email",
        "created_at",
        "status",
        "handled_at",
    )
    actions = (accept_and_hide, reject)
