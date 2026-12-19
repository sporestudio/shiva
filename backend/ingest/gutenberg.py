"""Connector of Project Gutenberg (docs/sources/project-gutenberg.md).

It reads the offline catalog and copies books from the mirror, both by rsync,
as its mirroring page asks. Its website is for people: nothing here calls it.
"""

from __future__ import annotations

import re
import subprocess
import tarfile
import xml.etree.ElementTree as ET
from typing import TYPE_CHECKING

from catalog.models import ContributorRole, Source
from ingest.records import CatalogItem, Contribution, Person, Record, SourceError

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator
    from pathlib import Path

MIRROR = "rsync://gutenberg.pglaf.org/gutenberg-epub/"
CATALOG = "feeds/rdf-files.tar.bz2"
PUBLIC_DOMAIN = "Public domain in the USA."

MAX_BOOK_SIZE = "100m"
MAX_CATALOG_SIZE = "1g"
IDLE_SECONDS = 120
TRANSFER_SECONDS = 2 * 60 * 60
# rsync copied what it could: a file was missing, or vanished on the way.
PARTIAL_TRANSFER = frozenset({23, 24})

RDF = "{http://www.w3.org/1999/02/22-rdf-syntax-ns#}"
TERMS = "{http://purl.org/dc/terms/}"
GUTENBERG = "{http://www.gutenberg.org/2009/pgterms/}"
RELATOR = "{http://id.loc.gov/vocabulary/relators/}"
MEMBER_OF = "{http://purl.org/dc/dcam/}memberOf"
VALUE = f"{RDF}Description/{RDF}value"

# MARC relators. Any other role counts too, as a contributor with rights.
ROLES = {
    "trl": ContributorRole.TRANSLATOR,
    "ill": ContributorRole.ILLUSTRATOR,
    "art": ContributorRole.ILLUSTRATOR,
    "egr": ContributorRole.ILLUSTRATOR,
    "pht": ContributorRole.ILLUSTRATOR,
}

# How the Library of Congress names the literature of each language.
LITERATURES = {
    "English": "en",
    "American": "en",
    "French": "fr",
    "Spanish": "es",
    "German": "de",
    "Italian": "it",
    "Portuguese": "pt",
    "Dutch": "nl",
    "Finnish": "fi",
    "Hungarian": "hu",
    "Swedish": "sv",
    "Danish": "da",
    "Norwegian": "no",
    "Catalan": "ca",
    "Polish": "pl",
    "Russian": "ru",
    "Chinese": "zh",
}
LITERATURE = re.compile(
    rf"({'|'.join(LITERATURES)}) (?:fiction|poetry|drama|literature|essays|letters|prose literature|wit and humor)\b"
)
ENGLISH_CLASSES = frozenset({"PR", "PS"})
TRANSLATION = re.compile(r"translat|traduc|traduz|tradui|übersetz|vertaal|suomentanut", re.IGNORECASE)

ARTICLES = {
    "en": ("A", "An", "The"),
    "es": ("El", "La", "Los", "Las", "Un", "Una"),
    "fr": ("Le", "La", "Les", "Un", "Une"),
    "de": ("Der", "Die", "Das", "Ein", "Eine"),
    "it": ("Il", "Lo", "La", "I", "Gli", "Le", "Un", "Uno", "Una"),
    "pt": ("O", "A", "Os", "As", "Um", "Uma"),
    "nl": ("De", "Het", "Een"),
}
GENERATION = re.compile(r"(?:Jr|Sr)\.?|[IVX]+")
# "Louis XIV, King of France" is a name with a title, not a surname first.
NOBLE_TITLE = re.compile(r"\bof\b|^(?:Saint|Pope|King|Queen|Emperor|Empress)\b")


def source() -> Source:
    """Return Project Gutenberg as a source, created the first time.

    Returns:
        The row that every edition of the connector points at.
    """
    return Source.objects.update_or_create(
        slug="project-gutenberg",
        defaults={
            "name": "Project Gutenberg",
            "homepage": "https://www.gutenberg.org/",
            "terms_url": "https://www.gutenberg.org/policy/terms_of_use.html",
            "access_method": "Nightly offline catalog (RDF) and files from a mirror, by rsync",
        },
    )[0]


def copy_from_mirror(paths: Iterable[str], folder: Path, *, max_size: str) -> None:
    """Copy files of the mirror into a folder, keeping their paths.

    A file that the mirror does not have is left out.

    Args:
        paths: The files, relative to the root of the mirror.
        folder: Where to write them.
        max_size: Larger files are left out; as rsync writes it, such as ``1g``.

    Raises:
        SourceError: The mirror did not answer.
    """
    command = [
        "rsync",
        "--times",
        f"--timeout={IDLE_SECONDS}",
        f"--max-size={max_size}",
        "--files-from=-",
        MIRROR,
        str(folder),
    ]
    try:
        result = subprocess.run(  # noqa: S603 - a fixed command; the paths go through the standard input
            command, input="\n".join(paths), capture_output=True, text=True, check=False, timeout=TRANSFER_SECONDS
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        msg = f"rsync did not finish: {error}"
        raise SourceError(msg) from error
    if result.returncode not in {0, *PARTIAL_TRANSFER}:
        msg = f"rsync failed with code {result.returncode}: {result.stderr.strip()[-500:]}"
        raise SourceError(msg)


def fetch_catalog(folder: Path) -> Path:
    """Copy the offline catalog.

    Args:
        folder: Where to write it.

    Returns:
        The path of the archive.

    Raises:
        SourceError: The mirror does not have it.
    """
    copy_from_mirror([CATALOG], folder, max_size=MAX_CATALOG_SIZE)
    path = folder / CATALOG
    if not path.is_file():
        msg = f"The mirror does not have {CATALOG}."
        raise SourceError(msg)
    return path


def fetch_books(identifiers: Iterable[str], folder: Path) -> dict[str, Path]:
    """Copy the EPUB without images of some books.

    Args:
        identifiers: The numbers of the books.
        folder: Where to write them.

    Returns:
        The files by book number, without the ones that do not exist.
    """
    paths = {identifier: f"{identifier}/pg{identifier}.epub" for identifier in identifiers}
    copy_from_mirror(paths.values(), folder, max_size=MAX_BOOK_SIZE)
    return {identifier: folder / path for identifier, path in paths.items() if (folder / path).is_file()}


def read_catalog(path: Path) -> Iterator[CatalogItem]:
    """Read the books of the offline catalog that we can use.

    Args:
        path: The archive. It is read as a stream and never unpacked.

    Yields:
        One item per book.
    """
    with tarfile.open(path, "r|bz2") as archive:
        for member in archive:
            file = archive.extractfile(member) if member.isfile() and member.name.endswith(".rdf") else None
            if file is None:
                continue
            item = read_book(file.read())
            if item is not None:
                yield item


def read_book(content: bytes) -> CatalogItem | None:
    """Read the RDF file of one book.

    Args:
        content: The file.

    Returns:
        The book, or None when it is not a text in one language in the
        public domain of the United States.
    """
    book = ET.fromstring(content).find(f"{GUTENBERG}ebook")  # noqa: S314 - expat limits entities and loads none
    if book is None:
        return None
    languages = [node.findtext(VALUE, "") for node in book.findall(f"{TERMS}language")]
    title = ": ".join(line.strip() for line in book.findtext(f"{TERMS}title", "").splitlines() if line.strip())
    if (
        book.findtext(f"{TERMS}type/{VALUE}") != "Text"
        or book.findtext(f"{TERMS}rights") != PUBLIC_DOMAIN
        or len(languages) != 1
        or re.fullmatch(r"[a-z]{2,3}", languages[0]) is None
        or not title
    ):
        return None
    [language] = languages
    title = title[:500]
    identifier = book.get(f"{RDF}about", "").rpartition("/")[2]
    contributors = tuple(read_contributors(book))
    subjects = [
        (node.find(MEMBER_OF), node.findtext(f"{RDF}value", ""))
        for node in book.findall(f"{TERMS}subject/{RDF}Description")
    ]
    headings = tuple(
        value[:200] for kind, value in subjects if kind is not None and kind.get(f"{RDF}resource", "").endswith("LCSH")
    )
    classes = {value for _, value in subjects} - set(headings)
    is_translated = any(person.role == ContributorRole.TRANSLATOR for person in contributors) or any(
        TRANSLATION.search(text) for text in (title, *headings)
    )
    record = Record(
        identifier=identifier,
        title=title,
        sort_title=sort_title(title, language)[:500],
        language=language,
        original_language="" if is_translated else original_language(language, headings, classes),
        authors=tuple(read_person(node) for node in book.findall(f"{TERMS}creator/{GUTENBERG}agent")),
        contributors=contributors,
        subjects=headings,
        url=f"https://www.gutenberg.org/ebooks/{identifier}",
    )
    return CatalogItem(record, downloads=read_year(book, "downloads") or 0)


def original_language(language: str, headings: Iterable[str], classes: set[str]) -> str:
    """Infer the language a book was written in, when its subjects settle it.

    Args:
        language: The language of the text.
        headings: Its Library of Congress subject headings.
        classes: Its Library of Congress classes.

    Returns:
        The same language when the book belongs to that literature, or an
        empty string: then nobody can tell whether it is a translation.
    """
    literatures = {LITERATURES[found[1]] for heading in headings if (found := LITERATURE.match(heading))}
    if not literatures and classes & ENGLISH_CLASSES:
        literatures = {"en"}
    return language if literatures == {language} else ""


def read_contributors(book: ET.Element) -> Iterator[Contribution]:
    """Read everybody in a book who is not its author.

    Args:
        book: The element of the book.

    Yields:
        Each person once per role.
    """
    seen = set()
    for node in book:
        agent = node.find(f"{GUTENBERG}agent")
        if agent is None or not node.tag.startswith(RELATOR):
            continue
        person = read_person(agent)
        role = ROLES.get(node.tag.removeprefix(RELATOR), ContributorRole.OTHER)
        if (person.name, role) not in seen:
            seen.add((person.name, role))
            yield Contribution(person, role)


def read_person(agent: ET.Element) -> Person:
    """Read a person.

    Args:
        agent: The element of the person.

    Returns:
        The person. Years that contradict each other are left out, which
        makes the rights unknown.
    """
    sort_name = " ".join(agent.findtext(f"{GUTENBERG}name", "").split())[:300]
    birth, death = read_year(agent, "birthdate"), read_year(agent, "deathdate")
    if birth is not None and death is not None and death < birth:
        birth = death = None
    return Person(
        identifier=agent.get(f"{RDF}about", "").rpartition("/")[2],
        name=display_name(sort_name),
        sort_name=sort_name,
        birth_year=birth,
        death_year=death,
    )


def read_year(node: ET.Element, name: str) -> int | None:
    """Read a number of the Gutenberg vocabulary.

    Args:
        node: The element that holds it.
        name: Its name.

    Returns:
        The number, or None when it is missing or is not a number.
    """
    text = node.findtext(f"{GUTENBERG}{name}", "").strip()
    return int(text) if re.fullmatch(r"-?\d{1,9}", text) else None


def display_name(sort_name: str) -> str:
    """Turn a name of an index into the one of a cover.

    Args:
        sort_name: Such as ``Hall, J. Lesslie (John Lesslie)``.

    Returns:
        Such as ``J. Lesslie Hall``.
    """
    surname, *rest = [part.strip() for part in re.sub(r"\s*\([^)]*\)", "", sort_name).split(",")]
    if not rest or NOBLE_TITLE.search(rest[0]):
        return ", ".join([surname, *rest]) or sort_name
    generation = next((part for part in rest[1:] if GENERATION.fullmatch(part)), "")
    return f"{rest[0]} {surname}" + (f", {generation}" if generation else "")


def sort_title(title: str, language: str) -> str:
    """Move the leading article of a title to its end.

    Args:
        title: Such as ``The Raven``.
        language: The language of the title, which decides its articles.

    Returns:
        Such as ``Raven, The``.
    """
    first, _, rest = title.partition(" ")
    return f"{rest}, {first}" if rest and first in ARTICLES.get(language, ()) else title
