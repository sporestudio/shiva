"""A small catalog for development, with made-up files.

The books are real, so search and rights can be tried with familiar cases.
The files are not: each one only says that it is a sample. Nothing is
fetched from any source, and the editions say they come from the sample.
"""

from __future__ import annotations

import zipfile
from dataclasses import dataclass, field
from hashlib import sha256
from io import BytesIO
from typing import TYPE_CHECKING

from django.core.files.base import ContentFile
from django.db import transaction

from catalog.models import Author, Contributor, Edition, File, FileFormat, Source, Work
from catalog.services import index_work, refresh_work

if TYPE_CHECKING:
    from datetime import date

SLUG = "development-sample"
NOTICE = "This is a sample file for development. It does not contain the book."


@dataclass(frozen=True)
class SampleAuthor:
    """An author of the sample."""

    name: str
    sort_name: str
    birth_year: int
    death_year: int | None


@dataclass(frozen=True)
class SampleEdition:
    """An edition of the sample. ``translator`` is a name and a death year."""

    title: str
    language: str
    year: int | None = None
    translator: tuple[str, int | None] | None = None
    formats: tuple[FileFormat, ...] = (FileFormat.EPUB, FileFormat.PDF)


@dataclass(frozen=True)
class SampleWork:
    """A work of the sample, with the English edition when none is given."""

    title: str
    author: SampleAuthor
    year: int
    synopsis: str = ""
    original_language: str = "en"
    sort_title: str = ""
    is_featured: bool = False
    editions: tuple[SampleEdition, ...] = field(default=())


AUSTEN = SampleAuthor("Jane Austen", "Austen, Jane", 1775, 1817)
FLAUBERT = SampleAuthor("Gustave Flaubert", "Flaubert, Gustave", 1821, 1880)

WORKS = (
    SampleWork(
        "Pride and Prejudice",
        AUSTEN,
        1813,
        "Elizabeth Bennet is quick to judge, and Mr Darcy is slow to explain himself. Austen turns their "
        "misunderstandings into a sharp comedy about money, marriage and good manners.",
        is_featured=True,
    ),
    SampleWork("Emma", AUSTEN, 1815),
    SampleWork("Persuasion", AUSTEN, 1817, editions=(SampleEdition("Persuasion", "en", formats=(FileFormat.EPUB,)),)),
    SampleWork(
        "Sense and Sensibility",
        AUSTEN,
        1811,
        editions=(
            SampleEdition("Sense and Sensibility", "en"),
            SampleEdition(
                "Raison et Sensibilité", "fr", 1815, ("Isabelle de Montolieu", 1832), formats=(FileFormat.EPUB,)
            ),
        ),
    ),
    SampleWork("Northanger Abbey", AUSTEN, 1817),
    # In copyright: published recently by an author with no year of death.
    SampleWork("Jane Austen: A Life", SampleAuthor("Claire Tomalin", "Tomalin, Claire", 1933, None), 1997),
    SampleWork("Frankenstein", SampleAuthor("Mary Shelley", "Shelley, Mary", 1797, 1851), 1818, is_featured=True),
    SampleWork("Jane Eyre", SampleAuthor("Charlotte Brontë", "Brontë, Charlotte", 1816, 1855), 1847, is_featured=True),
    SampleWork("Moby-Dick", SampleAuthor("Herman Melville", "Melville, Herman", 1819, 1891), 1851, is_featured=True),
    SampleWork("Dracula", SampleAuthor("Bram Stoker", "Stoker, Bram", 1847, 1912), 1897, is_featured=True),
    SampleWork(
        "The Picture of Dorian Gray",
        SampleAuthor("Oscar Wilde", "Wilde, Oscar", 1854, 1900),
        1890,
        sort_title="Picture of Dorian Gray, The",
        is_featured=True,
    ),
    # In copyright in Spain until the end of 2030.
    SampleWork("Nineteen Eighty-Four", SampleAuthor("George Orwell", "Orwell, George", 1903, 1950), 1949),
    # The novel is free; this translation of it is not.
    SampleWork(
        "Madame Bovary",
        FLAUBERT,
        1857,
        original_language="fr",
        editions=(SampleEdition("Madame Bovary", "en", 2010, ("Lydia Davis", None)),),
    ),
    SampleWork(
        "L'Éducation sentimentale",
        FLAUBERT,
        1869,
        original_language="fr",
        sort_title="Éducation sentimentale, L'",
        editions=(SampleEdition("L'Éducation sentimentale", "fr"),),
    ),
    # Unknown: nothing says when the translator died.
    SampleWork(
        "The Adventures of Pinocchio",
        SampleAuthor("Carlo Collodi", "Collodi, Carlo", 1826, 1890),
        1883,
        original_language="it",
        sort_title="Adventures of Pinocchio, The",
        editions=(SampleEdition("The Adventures of Pinocchio", "en", 1925, ("Carol Della Chiesa", None)),),
    ),
)


def sample_epub(title: str) -> bytes:
    """Build the smallest valid EPUB, with a notice instead of the book.

    Args:
        title: The title to write in it.

    Returns:
        The file.
    """
    container = (
        '<?xml version="1.0"?><container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
        '<rootfiles><rootfile full-path="book.opf" media-type="application/oebps-package+xml"/></rootfiles></container>'
    )
    package = (
        '<?xml version="1.0"?><package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="id">'
        '<metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:identifier id="id">sample</dc:identifier>'
        f"<dc:title>{title}</dc:title><dc:language>en</dc:language>"
        '<meta property="dcterms:modified">2026-01-01T00:00:00Z</meta></metadata>'
        '<manifest><item id="text" href="text.xhtml" media-type="application/xhtml+xml" properties="nav"/></manifest>'
        '<spine><itemref idref="text"/></spine></package>'
    )
    text = (
        '<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops"><head>'
        f"<title>{title}</title></head><body><h1>{title}</h1><p>{NOTICE}</p>"
        f'<nav epub:type="toc"><ol><li><a href="text.xhtml">{title}</a></li></ol></nav></body></html>'
    )
    buffer = BytesIO()
    with zipfile.ZipFile(buffer, "w") as book:
        book.writestr(zipfile.ZipInfo("mimetype"), "application/epub+zip")
        for name, content in (("META-INF/container.xml", container), ("book.opf", package), ("text.xhtml", text)):
            book.writestr(zipfile.ZipInfo(name), content)
    return buffer.getvalue()


def sample_pdf() -> bytes:
    """Build a one-page PDF with a notice instead of the book.

    Returns:
        The file.
    """
    stream = f"BT /F1 14 Tf 60 760 Td ({NOTICE}) Tj ET"
    objects = (
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        (
            "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R "
            "/Resources << /Font << /F1 << /Type /Font /Subtype /Type1 /BaseFont /Times-Roman >> >> >> >>"
        ),
        f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream",
    )
    body = "%PDF-1.4\n"
    offsets = []
    for number, content in enumerate(objects, start=1):
        offsets.append(len(body))
        body += f"{number} 0 obj\n{content}\nendobj\n"
    table = "".join(f"{offset:010} 00000 n \n" for offset in offsets)
    size = len(objects) + 1
    body += f"xref\n0 {size}\n0000000000 65535 f \n{table}trailer\n<< /Size {size} /Root 1 0 R >>\n"
    return (body + f"startxref\n{body.index('xref')}\n%%EOF\n").encode("ascii")


@transaction.atomic
def load_sample(on: date) -> int:
    """Create or update the sample. Running it again duplicates nothing.

    Args:
        on: The date to compute the rights for.

    Returns:
        The number of works in the sample.
    """
    source, _ = Source.objects.update_or_create(
        slug=SLUG,
        defaults={
            "name": "Development sample",
            "homepage": "https://github.com/sporestudio/shiva",
            "terms_url": "https://github.com/sporestudio/shiva",
            "access_method": "Written by hand (make seed)",
        },
    )
    for item in WORKS:
        author, _ = Author.objects.update_or_create(
            name=item.author.name,
            defaults={
                "sort_name": item.author.sort_name,
                "birth_year": item.author.birth_year,
                "death_year": item.author.death_year,
            },
        )
        editions = item.editions or (SampleEdition(item.title, "en"),)
        known = Edition.objects.filter(source=source, source_identifier=f"{item.title}:0").first()
        work = known.work if known else Work()
        work.title = item.title
        work.sort_title = item.sort_title or item.title
        work.first_published = item.year
        work.original_language = item.original_language
        work.synopsis = item.synopsis
        work.is_featured = item.is_featured
        work.save()
        work.authors.set([author])
        for number, details in enumerate(editions):
            load_edition(work, details, source, f"{item.title}:{number}")
        refresh_work(work, on)
    return len(WORKS)


@transaction.atomic
def remove_sample() -> int:
    """Delete the sample, with its files and its places in the libraries.

    A work that a real source also has stays, with its real editions.

    Returns:
        The number of works deleted.
    """
    editions = Edition.objects.filter(source__slug=SLUG)
    for file in File.objects.filter(edition__in=editions):
        file.content.delete(save=False)
    works = list(editions.values_list("work", flat=True).distinct())
    editions.delete()
    Source.objects.filter(slug=SLUG).delete()
    _, deleted = Work.objects.filter(pk__in=works, editions=None).delete()
    for work in Work.objects.filter(pk__in=works):
        index_work(work)
    return deleted.get("catalog.Work", 0)


def load_edition(work: Work, details: SampleEdition, source: Source, identifier: str) -> None:
    """Create or update one edition of the sample with its files.

    Args:
        work: The work it belongs to.
        details: The edition to load.
        source: The sample's source.
        identifier: A stable identifier, so it can be updated later.
    """
    edition, _ = Edition.objects.update_or_create(
        source=source,
        source_identifier=identifier,
        defaults={"work": work, "title": details.title, "language": details.language, "year": details.year},
    )
    if details.translator:
        name, death_year = details.translator
        Contributor.objects.update_or_create(
            edition=edition, name=name, role="translator", defaults={"death_year": death_year}
        )
    for file_format in details.formats:
        if edition.files.filter(format=file_format).exists():
            continue
        content = sample_pdf() if file_format == FileFormat.PDF else sample_epub(details.title)
        File.objects.create(
            edition=edition,
            format=file_format,
            content=ContentFile(content, name=f"sample-{edition.pk}.{file_format}"),
            size=len(content),
            checksum=sha256(content).hexdigest(),
        )
