"""Admin site for the catalog, with immediate takedowns."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, ClassVar

from django.contrib import admin
from django.contrib.postgres.forms import SimpleArrayField
from django.db.models import Model
from django.forms import Textarea
from django.utils import timezone

from catalog.models import Author, Contributor, Correctable, Edition, File, RightsStatus, Source, TakedownRequest, Work
from catalog.services import index_work, refresh_work

if TYPE_CHECKING:
    from collections.abc import Sequence
    from datetime import datetime

    from django.db.models import Field, QuerySet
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


class KeptAdmin[Item: Model](admin.ModelAdmin[Item]):
    """Admin of what can be hidden but not deleted.

    The ingest would create a deleted book again, visible. Hidden, it stays
    hidden.
    """

    def has_delete_permission(self, request: HttpRequest, obj: Item | None = None) -> bool:  # noqa: ARG002 - Django's signature
        """Forbid deleting."""
        return False


class CorrectableAdmin[Item: Correctable](admin.ModelAdmin[Item]):
    """Admin of what a source fills in: it remembers what was corrected."""

    def save_model(self, request: HttpRequest, obj: Item, form: ModelForm[Item], change: bool) -> None:  # noqa: FBT001 - Django's signature
        """Save the item, and keep the sources from writing what changed."""
        obj.corrected_fields = sorted({*obj.corrected_fields, *form.changed_data})
        super().save_model(request, obj, form, change)


@admin.register(Author)
class AuthorAdmin(CorrectableAdmin[Author]):
    """Admin for authors; the years decide the rights."""

    list_display = ("sort_name", "birth_year", "death_year")
    search_fields = ("name", "sort_name")

    def save_model(self, request: HttpRequest, obj: Author, form: ModelForm[Author], change: bool) -> None:  # noqa: FBT001 - Django's signature
        """Save the author and refresh the rights and the index of the works."""
        super().save_model(request, obj, form, change)
        for work in obj.works.all():
            refresh_work(work, timezone.localdate())

    def has_delete_permission(self, request: HttpRequest, obj: Author | None = None) -> bool:
        """Keep the authors of a source: it would bring them back without their corrections."""
        return super().has_delete_permission(request, obj) and not (obj and obj.identities.exists())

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
    """The editions of a work, to reach them from its page. They are edited in their own."""

    model = Edition
    fields = ("title", "language", "year", "source", "source_identifier", "hidden_at")
    extra = 0
    can_delete = False
    show_change_link = True

    def has_add_permission(self, request: HttpRequest, obj: Work | None = None) -> bool:  # noqa: ARG002 - Django's signature
        """Forbid adding editions here."""
        return False

    def has_change_permission(self, request: HttpRequest, obj: Work | None = None) -> bool:  # noqa: ARG002 - Django's signature
        """Forbid editing them here."""
        return False


@admin.register(Work)
class WorkAdmin(KeptAdmin[Work], CorrectableAdmin[Work]):
    """Admin for works: home page selection and takedowns."""

    list_display = ("title", "first_published", "is_featured", "hidden_at")
    list_filter = ("is_featured", ("hidden_at", admin.EmptyFieldListFilter))
    search_fields = ("title", "authors__name")
    autocomplete_fields = ("authors",)
    inlines = (EditionInline,)
    readonly_fields = ("hidden_at",)  # through the actions, so an old form cannot undo a takedown
    actions = (hide, unhide)

    def formfield_for_dbfield(self, db_field: Field[Any, Any], request: HttpRequest, **kwargs: Any) -> Any:  # noqa: ANN401 - Django's signature
        """Write one subject per line: many of them have commas."""
        field = super().formfield_for_dbfield(db_field, request, **kwargs)
        if isinstance(field, SimpleArrayField):
            field.delimiter = "\n"
            field.widget = Textarea()
            field.help_text = "One per line."
            field.show_hidden_initial = False
        return field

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
class EditionAdmin(KeptAdmin[Edition], CorrectableAdmin[Edition]):
    """Admin for editions: contributors, rights and takedowns."""

    list_display = ("title", "language", "source", "source_identifier", "file_problem", "hidden_at")
    list_filter = (
        "source",
        ("file_problem", admin.EmptyFieldListFilter),
        ("hidden_at", admin.EmptyFieldListFilter),
        "language",
    )
    search_fields = ("title", "source_identifier", "work__title")
    autocomplete_fields = ("work",)
    inlines = (ContributorInline, RightsStatusInline)
    # Hidden through the actions, so an old form cannot undo a takedown.
    readonly_fields = ("hidden_at", "file_problem", "files_checked_at")
    actions = (hide, unhide)

    def get_readonly_fields(self, request: HttpRequest, obj: Edition | None = None) -> tuple[str, ...]:
        """Keep the identifier of an ingested edition: without it, the source would add the book again."""
        fields = tuple(super().get_readonly_fields(request, obj))
        return (*fields, "source", "source_identifier") if obj and obj.source_record else fields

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
class FileAdmin(KeptAdmin[File]):
    """Admin for files and their takedowns.

    They cannot be added or replaced here: the only way in is through the
    inspection.
    """

    list_display = ("edition", "format", "size", "converted_from", "inspected_at", "edition__file_problem", "hidden_at")
    list_filter = ("format", ("hidden_at", admin.EmptyFieldListFilter))
    list_select_related = ("edition", "converted_from__edition")
    search_fields = ("edition__title",)
    readonly_fields = (
        "edition",
        "format",
        "content",
        "size",
        "checksum",
        "converted_from",
        "inspected_at",
        "hidden_at",
    )
    actions = (hide, unhide)

    def has_add_permission(self, request: HttpRequest) -> bool:  # noqa: ARG002 - Django's signature
        """Forbid adding."""
        return False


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
