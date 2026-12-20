"""A made-up mirror of Project Gutenberg, in place of rsync."""

from __future__ import annotations

import io
import subprocess
import tarfile
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

# The fake replaces it in the whole process, and the inspector needs the real one.
real_run = subprocess.run
AUSTEN = ("68", "Austen, Jane", 1775, 1817)

HEADER = """<?xml version="1.0" encoding="utf-8"?>
<rdf:RDF xml:base="http://www.gutenberg.org/" xmlns:dcterms="http://purl.org/dc/terms/"
  xmlns:pgterms="http://www.gutenberg.org/2009/pgterms/" xmlns:dcam="http://purl.org/dc/dcam/"
  xmlns:marcrel="http://id.loc.gov/vocabulary/relators/" xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">"""


def described(tag: str, value: str, kind: str = "") -> str:
    """Write a value the way the catalog does."""
    member = f'<dcam:memberOf rdf:resource="http://purl.org/dc/terms/{kind}"/>' if kind else ""
    return f"<dcterms:{tag}><rdf:Description>{member}<rdf:value>{value}</rdf:value></rdf:Description></dcterms:{tag}>"


def agent(tag: str, person: tuple[str, str, int | None, int | None]) -> str:
    """Write a person with a role."""
    identifier, name, birth, death = person
    years = "".join(
        f"<pgterms:{kind}>{year}</pgterms:{kind}>"
        for kind, year in (("birthdate", birth), ("deathdate", death))
        if year is not None
    )
    return (
        f'<{tag}><pgterms:agent rdf:about="2009/agents/{identifier}"><pgterms:name>{name}</pgterms:name>{years}'
        f"</pgterms:agent></{tag}>"
    )


def rdf(number: int, title: str = "Emma", **changes: Any) -> bytes:  # noqa: ANN401 - each detail has its own type
    """Write the record of a book: by default, a novel by Jane Austen."""
    book: dict[str, Any] = {
        "authors": [AUSTEN],
        "others": [],
        "languages": ["en"],
        "headings": ["England -- Fiction"],
        "classes": ["PR"],
        "kind": "Text",
        "rights": "Public domain in the USA.",
        "downloads": 10,
        "more": "",
        **changes,
    }
    parts = [
        f"<dcterms:title>{escape(title)}</dcterms:title><dcterms:rights>{book['rights']}</dcterms:rights>",
        f"<pgterms:downloads>{book['downloads']}</pgterms:downloads>",
        *(agent("dcterms:creator", person) for person in book["authors"]),
        *(agent(f"marcrel:{role}", person) for role, person in book["others"]),
        *(described("language", language) for language in book["languages"]),
        *(described("subject", heading, "LCSH") for heading in book["headings"]),
        *(described("subject", value, "LCC") for value in book["classes"]),
        described("type", book["kind"], "DCMIType"),
        book["more"],
    ]
    return f'{HEADER}<pgterms:ebook rdf:about="ebooks/{number}">{"".join(parts)}</pgterms:ebook></rdf:RDF>'.encode()


CONTAINER = """<container xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles>
  <rootfile full-path="book.opf" media-type="application/oebps-package+xml"/></rootfiles></container>"""


def epub(
    text: str = "It is a truth", number: int = 158, language: str = "en", files: dict[str, str | bytes] | None = None
) -> bytes:
    """Build an EPUB that passes the checks.

    Args:
        text: What the book says.
        number: Its number in Project Gutenberg.
        language: Its language.
        files: More files, or others in place of the usual ones.
    """
    package = f"""<package xmlns="http://www.idpf.org/2007/opf" xmlns:dc="http://purl.org/dc/elements/1.1/"><metadata>
      <dc:identifier>http://www.gutenberg.org/{number}</dc:identifier><dc:language>{language}</dc:language></metadata>
      <manifest><item id="text" href="text.xhtml"/></manifest><spine><itemref idref="text"/></spine></package>"""
    page = f"<html><body><p>{text}</p></body></html>"
    entries: dict[str, str | bytes] = {"META-INF/container.xml": CONTAINER, "book.opf": package, "text.xhtml": page}
    entries |= files or {}
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as book:
        # Without a date of its own, two copies made in different seconds differ.
        book.writestr(zipfile.ZipInfo("mimetype"), "application/epub+zip")
        for name, content in entries.items():
            book.writestr(zipfile.ZipInfo(name), content)
    return buffer.getvalue()


@dataclass
class Mirror:
    """Answers the calls to rsync. The tests change what it holds."""

    records: dict[int, bytes] = field(default_factory=dict)
    books: dict[int, bytes] = field(default_factory=dict)
    code: int = 0
    asked: list[str] = field(default_factory=list)

    def run(self, command: list[str], **options: Any) -> subprocess.CompletedProcess[str]:  # noqa: ANN401 - as subprocess.run
        """Write the files asked for, as rsync would."""
        if command[0] != "rsync":
            return real_run(command, **options)
        folder = Path(command[-1])
        if self.code:
            return subprocess.CompletedProcess(command, self.code, "", "rsync error: timeout")
        code = 0
        for path in options["input"].splitlines():
            self.asked.append(path)
            content = self.archive() if path.startswith("feeds/") else self.books.get(int(path.split("/")[0]))
            if content is None:
                code = 23
                continue
            (folder / path).parent.mkdir(parents=True, exist_ok=True)
            (folder / path).write_bytes(content)
        return subprocess.CompletedProcess(command, code, "", "")

    def archive(self) -> bytes:
        """Pack the records like the offline catalog."""
        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode="w:bz2") as archive:
            for number, content in self.records.items():
                entry = tarfile.TarInfo(f"cache/epub/{number}/pg{number}.rdf")
                entry.size = len(content)
                archive.addfile(entry, io.BytesIO(content))
        return buffer.getvalue()
