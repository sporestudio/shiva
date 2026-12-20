"""The catalog: works, their editions and files, and the rights per country.

A work is the book as an idea; an edition is one published text of it, with
its own language, translator and source; a file is something a reader can
download. Rights belong to an edition in a country, never to a work.
"""

from __future__ import annotations

from typing import ClassVar

from django.contrib.postgres.fields import ArrayField
from django.contrib.postgres.indexes import GinIndex
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models
from django.db.models import Q


class FileFormat(models.TextChoices):
    """Formats a book can be downloaded in."""

    EPUB = "epub", "EPUB"
    PDF = "pdf", "PDF"
    MOBI = "mobi", "MOBI"
    AZW3 = "azw3", "AZW3"


class Licence(models.TextChoices):
    """Open licences that allow anyone to copy and share an edition."""

    CC0 = "cc0", "CC0 1.0"
    CC_BY = "cc-by", "CC BY"
    CC_BY_SA = "cc-by-sa", "CC BY-SA"


class ContributorRole(models.TextChoices):
    """Contributions to an edition that carry rights of their own.

    ``OTHER`` covers introductions, notes and any other text of the edition.
    """

    TRANSLATOR = "translator", "Translator"
    ILLUSTRATOR = "illustrator", "Illustrator"
    OTHER = "contributor", "Contributor"


class Rights(models.TextChoices):
    """Rights of an edition in one country. Only ``FREE`` is downloadable."""

    FREE = "free", "Free"
    COPYRIGHTED = "copyrighted", "In copyright"
    UNKNOWN = "unknown", "Unknown"


class Hideable(models.Model):
    """Something a takedown can remove from the site at once."""

    hidden_at = models.DateTimeField(
        "hidden since", null=True, blank=True, help_text="When set, it disappears from the site in every country."
    )

    class Meta:
        """Abstract: each model gets its own column."""

        abstract = True


class Correctable(models.Model):
    """Something that a source fills in and an admin can correct."""

    corrected_fields = ArrayField(
        models.CharField(max_length=50),
        default=list,
        editable=False,
        help_text="What was changed in the admin site: no source writes it again.",
    )

    class Meta:
        """Abstract: each model gets its own column."""

        abstract = True


class Author(Correctable):
    """A person who wrote a work. The death year decides most rights."""

    name = models.CharField(max_length=300)
    sort_name = models.CharField(max_length=300, help_text='As in an index: "Austen, Jane".')
    birth_year = models.SmallIntegerField(null=True, blank=True)
    death_year = models.SmallIntegerField(
        null=True, blank=True, help_text="Empty when not known for certain: the rights are then unknown."
    )

    class Meta:
        """Ordered as in an index."""

        ordering: ClassVar[list[str]] = ["sort_name"]
        indexes: ClassVar[list[models.Index]] = [models.Index(fields=["sort_name"], name="author_sort_name")]
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.CheckConstraint(
                condition=Q(birth_year__isnull=True)
                | Q(death_year__isnull=True)
                | Q(death_year__gte=models.F("birth_year")),
                name="author_dies_after_birth",
            ),
        ]

    def __str__(self) -> str:
        """Return the name as written on a cover."""
        return self.name


class Work(Hideable, Correctable):
    """A book, whatever the edition or the language."""

    title = models.CharField(max_length=500)
    sort_title = models.CharField(
        max_length=500, help_text='Without the leading article: "Picture of Dorian Gray, The".'
    )
    authors = models.ManyToManyField(Author, related_name="works", blank=True)
    original_language = models.CharField(max_length=3, blank=True, help_text="ISO 639 code, such as en or fr.")
    first_published = models.SmallIntegerField("year of first publication", null=True, blank=True)
    subjects = ArrayField(models.CharField(max_length=200), default=list, blank=True)
    synopsis = models.TextField(blank=True)
    is_featured = models.BooleanField(
        "on the home page", default=False, help_text="Listed on the home page in the countries where it is free."
    )
    search_text = models.TextField(
        blank=True, editable=False, help_text="Normalised titles and authors, kept by catalog.services.index_work."
    )
    popularity = models.PositiveIntegerField(
        default=0, editable=False, help_text="Recent downloads in the sources, kept by catalog.services."
    )

    class Meta:
        """The trigram index serves both substring and typo-tolerant search."""

        ordering: ClassVar[list[str]] = ["sort_title"]
        indexes: ClassVar[list[models.Index]] = [
            GinIndex(fields=["search_text"], opclasses=["gin_trgm_ops"], name="work_search_text_trgm"),
        ]

    def __str__(self) -> str:
        """Return the title."""
        return self.title


class Source(models.Model):
    """A legal catalog the editions come from (docs/sources/)."""

    name = models.CharField(max_length=200, unique=True)
    slug = models.SlugField(unique=True)
    homepage = models.URLField()
    terms_url = models.URLField("terms of use")
    notice = models.TextField(blank=True, help_text="A text that its licence asks to show next to every copy.")
    access_method = models.CharField(max_length=200, help_text="How the catalog is read, such as a nightly dump.")
    last_synced_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        """Ordered by name."""

        ordering: ClassVar[list[str]] = ["name"]

    def __str__(self) -> str:
        """Return the name of the catalog."""
        return self.name


class AuthorIdentity(models.Model):
    """An author in a source, with the years that the source last stated.

    Keeping them apart from the author tells a change of the source from a
    correction made here.
    """

    author = models.ForeignKey(Author, on_delete=models.CASCADE, related_name="identities")
    source = models.ForeignKey(Source, on_delete=models.CASCADE, related_name="+")
    identifier = models.CharField(max_length=200)
    birth_year = models.SmallIntegerField(null=True, blank=True)
    death_year = models.SmallIntegerField(null=True, blank=True)

    class Meta:
        """An identifier of a source is one author."""

        verbose_name_plural = "author identities"
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(fields=["source", "identifier"], name="author_unique_in_source"),
        ]

    def __str__(self) -> str:
        """Return the source and the identifier."""
        return f"{self.source} {self.identifier}"


class Edition(Hideable, Correctable):
    """One published text of a work, as a source describes it."""

    work = models.ForeignKey(Work, on_delete=models.CASCADE, related_name="editions")
    title = models.CharField(max_length=500)
    language = models.CharField(max_length=3, help_text="ISO 639 code, such as en or fr.")
    may_be_translated = models.BooleanField(
        default=False, help_text="Whatever the original language says, it then needs a translator to be free."
    )
    publisher = models.CharField(max_length=300, blank=True)
    year = models.SmallIntegerField(null=True, blank=True)
    licence = models.CharField(
        max_length=20, choices=Licence, blank=True, help_text="Only when the source states an open licence."
    )
    licence_url = models.URLField(blank=True, help_text="The exact version of the licence, needed for attribution.")
    source = models.ForeignKey(Source, on_delete=models.PROTECT, related_name="editions")
    source_identifier = models.CharField(max_length=200, help_text="Identifier of the edition in the source.")
    source_url = models.URLField("page in the source", blank=True)
    source_record = models.JSONField(
        default=dict, editable=False, help_text="What the source said the last time, to apply only what it changes."
    )
    source_downloads = models.PositiveIntegerField(
        default=0, editable=False, help_text="Recent downloads in the source: the most read are copied first."
    )
    files_checked_at = models.DateTimeField(null=True, editable=False, help_text="When its files were last asked for.")
    file_problem = models.CharField(
        max_length=300, blank=True, editable=False, help_text="Why its last file was refused or hidden."
    )

    class Meta:
        """A source record maps to exactly one edition, so ingest can upsert."""

        ordering: ClassVar[list[str]] = ["id"]
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(fields=["source", "source_identifier"], name="edition_unique_in_source"),
        ]

    def __str__(self) -> str:
        """Return the title and the language."""
        return f"{self.title} ({self.language})"


class Contributor(models.Model):
    """A translator or illustrator of an edition, with rights of their own."""

    edition = models.ForeignKey(Edition, on_delete=models.CASCADE, related_name="contributors")
    name = models.CharField(max_length=300)
    role = models.CharField(max_length=20, choices=ContributorRole)
    death_year = models.SmallIntegerField(
        null=True, blank=True, help_text="Empty when not known for certain: the rights are then unknown."
    )

    class Meta:
        """A person appears once per role in an edition."""

        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(fields=["edition", "name", "role"], name="contributor_unique_in_edition"),
        ]

    def __str__(self) -> str:
        """Return the name and the role."""
        return f"{self.name} ({self.get_role_display()})"


class File(Hideable):
    """A copy of an edition in one format, served from our own storage."""

    edition = models.ForeignKey(Edition, on_delete=models.CASCADE, related_name="files")
    format = models.CharField(max_length=10, choices=FileFormat)
    content = models.FileField(upload_to="books/%Y/%m")
    size = models.PositiveBigIntegerField(help_text="In bytes.")
    checksum = models.CharField("SHA-256", max_length=64)
    inspected_at = models.DateTimeField(
        "last inspected", null=True, editable=False, help_text="When its content was last checked."
    )
    converted_from = models.ForeignKey(
        "self",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="conversions",
        help_text="The file this one was converted from; empty for a file of the source.",
    )

    class Meta:
        """One file per format: the reader chooses a format, not a file."""

        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(fields=["edition", "format"], name="file_unique_format_in_edition"),
            models.CheckConstraint(
                condition=Q(converted_from__isnull=True) | ~Q(converted_from=models.F("id")),
                name="file_not_converted_from_itself",
            ),
        ]

    def __str__(self) -> str:
        """Return the edition and the format."""
        return f"{self.edition} {self.get_format_display()}"

    def clean(self) -> None:
        """Check that a conversion hangs directly from its original.

        A takedown of the original hides its conversions, one level down and
        within the edition; code that creates files has to call this.

        Raises:
            ValidationError: The original is a conversion or belongs to
                another edition.
        """
        original = self.converted_from
        if original is None:
            return
        if original.converted_from_id is not None:
            raise ValidationError({"converted_from": "That file is itself a conversion: choose the original."})
        if original.edition_id != self.edition_id:
            raise ValidationError({"converted_from": "That file belongs to another edition."})


class RightsStatus(models.Model):
    """The rights of an edition in one country, computed by catalog.rights."""

    edition = models.ForeignKey(Edition, on_delete=models.CASCADE, related_name="rights")
    country = models.CharField(
        max_length=2, validators=[RegexValidator(r"^[A-Z]{2}$")], help_text="ISO 3166-1 code, such as ES."
    )
    status = models.CharField(max_length=20, choices=Rights, default=Rights.UNKNOWN)
    reason = models.TextField(help_text='Shown to readers under "Why it is free".')
    calculated_on = models.DateField(help_text="The date the rules were applied for.")

    class Meta:
        """One status per edition and country, with a valid country code."""

        verbose_name_plural = "rights statuses"
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(fields=["edition", "country"], name="rights_unique_per_country"),
            models.CheckConstraint(condition=Q(country__regex=r"^[A-Z]{2}$"), name="rights_country_is_iso_code"),
        ]
        indexes: ClassVar[list[models.Index]] = [
            models.Index(fields=["country", "status"], name="rights_country_status"),
        ]

    def __str__(self) -> str:
        """Return the edition, the country and the status."""
        return f"{self.edition}, {self.country}: {self.get_status_display()}"


class TakedownRequest(models.Model):
    """A problem reported with a book, from a wrong date to a rights claim."""

    class Reason(models.TextChoices):
        """What the report is about."""

        COPYRIGHT = "copyright", "It should not be free"
        WRONG_DETAILS = "wrong-details", "The details are wrong"
        BROKEN_FILE = "broken-file", "The file does not work"
        OTHER = "other", "Something else"

    class Status(models.TextChoices):
        """How far the report has been handled."""

        OPEN = "open", "Open"
        ACCEPTED = "accepted", "Accepted"
        REJECTED = "rejected", "Rejected"

    work = models.ForeignKey(Work, on_delete=models.SET_NULL, null=True, related_name="takedown_requests")
    work_title = models.CharField(max_length=500, help_text="Kept if the work is deleted later.")
    reason = models.CharField(max_length=20, choices=Reason)
    message = models.TextField(max_length=4000)
    contact_email = models.EmailField(blank=True, help_text="Optional: only to answer this report.")
    status = models.CharField(max_length=20, choices=Status, default=Status.OPEN)
    created_at = models.DateTimeField(auto_now_add=True)
    handled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        """Newest first, as the admin handles them."""

        ordering: ClassVar[list[str]] = ["-created_at"]

    def __str__(self) -> str:
        """Return the reason and the title."""
        return f"{self.get_reason_display()}: {self.work_title}"
