"""Tests of the checks, with files made to pass for a book."""

from __future__ import annotations

import io
import zipfile
from typing import TYPE_CHECKING

import pytest

from catalog.sample import sample_epub, sample_pdf
from inspector import check as inspection
from inspector.check import RefusedError, check
from tests.ingest.mirror import epub

if TYPE_CHECKING:
    from pathlib import Path

PNG = b"\x89PNG\r\n\x1a\n"


def verdict(folder: Path, content: bytes, file_format: str = "epub") -> str:
    """Return why a file is refused, or an empty string."""
    path = folder / "file"
    path.write_bytes(content)
    try:
        check(path, file_format)
    except RefusedError as error:
        return str(error)
    return ""


def page(body: str, head: str = "") -> bytes:
    """Build an EPUB with a page of our own."""
    return epub(files={"text.xhtml": f"<html><head>{head}</head><body>{body}</body></html>"})


def archive(*entries: tuple[zipfile.ZipInfo | str, bytes]) -> bytes:
    """Build an EPUB with more entries, written as they come."""
    buffer = io.BytesIO(epub())
    with zipfile.ZipFile(buffer, "a") as book:
        for entry, content in entries:
            book.writestr(entry, content)
    return buffer.getvalue()


def link() -> zipfile.ZipInfo:
    """Return an entry that is a symbolic link."""
    entry = zipfile.ZipInfo("link.css")
    entry.external_attr = 0o120777 << 16
    return entry


def test_a_book_says_what_it_is(tmp_path: Path) -> None:
    """Its number and its language are compared with the catalog later."""
    path = tmp_path / "file"
    path.write_bytes(epub(number=84, language="en-GB"))

    assert check(path, "epub") == {"identifiers": ["http://www.gutenberg.org/84"], "languages": ["en-GB"]}


@pytest.mark.parametrize(
    "content",
    [
        sample_epub("Emma"),
        page('<a href="https://example.org">A link</a> <a href="#note">1</a> <img src="cover.jpg"/>'),
        page("<p style='color: red'>Red</p>", "<style>p { background: url(data:image/png;base64,AA) }</style>"),
        epub(files={"cover.jpg": PNG, "main.css": "p { scroll-behavior: smooth; background: url('cover.jpg') }"}),
    ],
    ids=["sample", "links", "styles", "pictures"],
)
def test_a_normal_book_passes(tmp_path: Path, content: bytes) -> None:
    """Strict does not mean that good books are refused."""
    assert not verdict(tmp_path, content)


@pytest.mark.parametrize(
    ("content", "reason"),
    [
        (b"", "It is not an EPUB."),
        (b"MZ" + epub(), "It is not an EPUB."),
        (sample_pdf(), "It is not an EPUB."),
        (epub() + b"<script>", "something after its end"),
        (epub()[:-30], "cut short"),
        (epub().replace(b"truth", b"trust"), "broken"),
        (epub(files={"setup.exe": b"MZ"}), "setup.exe is not a text"),
        (epub(files={"code.js": "alert(1)"}), "code.js is not a text"),
        (epub(files={"cover.jpg": b"MZ"}), "cover.jpg is not a text"),
        (epub(files={"text.xhtml": "<html><p></html>"}), "not well-formed"),
        (archive(("../../.bashrc", b"")), "outside its folder"),
        (archive(("/etc/passwd", b"")), "outside its folder"),
        (archive(("TEXT.xhtml", b"<html/>")), "a file twice"),
        (archive((link(), b"/etc/passwd")), "symbolic link"),
        (archive(("META-INF/encryption.xml", b"<encryption/>")), "encrypted"),
        (epub(files={"book.opf": "<package/>"}), "has no text"),
        (archive().replace(b"book.opf", b"look.opf", 1), "broken"),
        (
            epub().replace(b'full-path="book.opf"', b'full-path="none.opf"'),
            "broken",
        ),
    ],
)
def test_a_file_that_is_not_a_whole_book_is_refused(tmp_path: Path, content: bytes, reason: str) -> None:
    """Whatever its name says."""
    assert reason in verdict(tmp_path, content)


def test_a_book_without_a_package_is_refused(tmp_path: Path) -> None:
    """Nobody could open it."""
    container = "<container><rootfiles><rootfile full-path='none.opf'/></rootfiles></container>"

    assert "where its text is" in verdict(tmp_path, epub(files={"META-INF/container.xml": container}))


@pytest.mark.parametrize(
    "content",
    [
        page("<script>alert(1)</script>"),
        page("<svg:script xmlns:svg='http://www.w3.org/2000/svg'/>"),
        page("<iframe src='page.html'/>"),
        page("<img src='x.png' onerror='alert(1)'/>"),
        page("<a href='java&#10;script:alert(1)'>Next</a>"),
        page("<a href='file:///etc/passwd'>Next</a>"),
        page("<img src='https://example.org/reader.png'/>"),
        page("<img src='//example.org/reader.png'/>"),
        page("<p style='background: url(https://example.org/a.png)'>Text</p>"),
        page("", "<style>@import 'https://example.org/a.css';</style>"),
        page("", "<meta http-equiv='refresh' content='0; url=https://example.org'/>"),
        epub(files={"text.xhtml": "<?xml-stylesheet href='https://example.org/a.css'?><html/>"}),
        epub(files={"text.xhtml": "<!DOCTYPE html [<!ENTITY a 'aaaa'>]><html>&a;</html>"}),
        epub(files={"text.xhtml": "<html><body><script>alert(1)</script></body></html>".encode("utf-16")}),
        epub(files={"picture.svg": "<svg onload='alert(1)'/>"}),
        epub(files={"main.css": "p { background: u\\72l(https://example.org/a.png) }"}),
        epub(files={"main.css": "p { background: url(/**/https://example.org/a.png) }"}),
    ],
)
def test_a_book_that_does_something_is_refused(tmp_path: Path, content: bytes) -> None:
    """A book never runs anything, nor tells anybody that it is being read."""
    assert verdict(tmp_path, content)


@pytest.mark.parametrize("limit", ["MAX_ENTRIES", "MAX_UNPACKED", "MAX_ENTRY"])
def test_a_book_that_fills_the_disk_is_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, limit: str) -> None:
    """The sizes are read before anything is unpacked."""
    monkeypatch.setattr(inspection, limit, 3)

    assert "too large" in verdict(tmp_path, epub())


@pytest.mark.parametrize(
    ("content", "file_format", "is_good"),
    [
        (sample_pdf(), "pdf", True),
        (epub(), "pdf", False),
        (sample_pdf()[:-20], "pdf", False),
        (sample_pdf().replace(b"/Type /Catalog", b"/Type /Catalog /OpenAction << /S /Java#53cript >>"), "pdf", False),
        (b"\0" * 60 + b"BOOKMOBI", "mobi", True),
        (b"\0" * 60 + b"BOOKMOBI", "azw3", True),
        (epub(), "mobi", False),
        (b"hello", "txt", False),
    ],
)
def test_other_formats(tmp_path: Path, content: bytes, file_format: str, is_good: bool) -> None:  # noqa: FBT001 - a case
    """Only their signature is checked, and what a PDF can run."""
    assert (verdict(tmp_path, content, file_format) == "") is is_good
