"""Checks that one file is what it says it is, and that it does nothing.

It runs alone, in a process with little memory and time, because the file may
be made to break whoever opens it: ``python -I check.py <file> <format>``. It
prints what it found as JSON.
"""

from __future__ import annotations

import json
import re
import resource
import stat
import sys
import zipfile
import zlib
from pathlib import Path, PurePosixPath
from xml.etree import ElementTree as ET
from xml.parsers import expat

MEMORY = 1024**3
CPU_SECONDS = 60

MAX_ENTRIES = 20_000
MAX_UNPACKED = 512 * 1024**2
MAX_ENTRY = 128 * 1024**2

ZIP_HEAD = b"PK\x03\x04"
ZIP_END = b"PK\x05\x06"
ZIP_END_SIZE = 22
EPUB_HEAD = slice(30, 58)  # after the header of the first file: its name and its content, not compressed
PDF_END = 1024

MARKUP = frozenset({".html", ".htm", ".xhtml", ".xml", ".opf", ".ncx", ".svg"})
SIGNATURES = {
    **dict.fromkeys((".jpg", ".jpeg", ".png", ".gif"), (b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n", b"GIF87a", b"GIF89a")),
    **dict.fromkeys((".ttf", ".otf", ".woff", ".woff2"), (b"\x00\x01\x00\x00", b"true", b"OTTO", b"wOFF", b"wOF2")),
}

ACTIVE_TAGS = frozenset({"script", "iframe", "frame", "object", "embed", "applet", "form", "base"})
LINKS = frozenset({"a", "area"})  # only followed when the reader wants to
ADDRESSES = frozenset({"href", "src", "srcset", "srcdoc", "data", "action", "formaction", "poster", "background"})
HAS_SCHEME = re.compile(r"(?:[a-z][a-z0-9+.-]*:|//|\\\\)")
PICTURE = re.compile(r"data:image/(?:png|jpeg|gif)[;,]")
SAFE_LINK = re.compile(r"(?:https?:|mailto:|//)")
CSS_ESCAPE = re.compile(r"\\([0-9a-f]{1,6})\s?|\\(.)", re.IGNORECASE)
CSS_COMMENT = re.compile(r"/\*.*?\*/", re.DOTALL)
CSS_ACTIVE = re.compile(
    r"(?:@import|url\()[\s\"'(url]*(?!data:(?:image|font)/)(?:[a-z][a-z0-9+.-]*:|//)"
    r"|expression\s*\(|javascript:|-moz-binding|(?<![\w-])behavior\s*:",
    re.IGNORECASE,
)

DC = "{http://purl.org/dc/elements/1.1/}"
PDF_ACTIVE = re.compile(rb"/(?:JavaScript|JS|Launch|EmbeddedFiles?|RichMedia|XFA|Encrypt)\b")
PDF_ESCAPE = re.compile(rb"#([0-9a-fA-F]{2})")


class RefusedError(Exception):
    """The file is not what it says, or it could do something."""


def check(path: Path, file_format: str) -> dict[str, list[str]]:
    """Check a file.

    Args:
        path: The file.
        file_format: What it should be: ``epub``, ``pdf``, ``mobi`` or ``azw3``.

    Returns:
        What the file says about itself; nothing for a format whose metadata
        are not read.

    Raises:
        RefusedError: It has to be refused, with the reason.
    """
    if file_format == "epub":
        return check_epub(path)
    content = path.read_bytes()
    if file_format == "pdf":
        check_pdf(content)
    elif file_format not in {"mobi", "azw3"} or content[60:68] != b"BOOKMOBI":
        msg = f"It is not a file in the format {file_format}."
        raise RefusedError(msg)
    return {"identifiers": [], "languages": []}


def check_pdf(content: bytes) -> None:
    """Check the ends of a PDF, and the names of what can run in it.

    It does not look inside compressed objects.

    Args:
        content: The file.

    Raises:
        RefusedError: It is not a PDF, or it does more than show pages.
    """
    if re.match(rb"%PDF-[12]\.\d", content) is None or b"%%EOF" not in content[-PDF_END:]:
        msg = "It is not a whole PDF."
        raise RefusedError(msg)
    names = PDF_ESCAPE.sub(lambda found: bytes([int(found[1], 16)]), content)
    if found := PDF_ACTIVE.search(names):
        msg = f"The PDF has {found[0].decode()}."
        raise RefusedError(msg)


def check_epub(path: Path) -> dict[str, list[str]]:
    """Check an EPUB: the archive, every file in it, and its package.

    Args:
        path: The file.

    Returns:
        The identifiers and the languages of the book.

    Raises:
        RefusedError: Something is not as it should be.
    """
    check_ends(path)
    try:
        with zipfile.ZipFile(path) as book:
            check_entries(book.infolist())
            for entry in book.infolist():
                if not entry.is_dir():
                    check_entry(entry.filename, book.read(entry))
            return read_package(book)
    except (zipfile.BadZipFile, zlib.error, EOFError, NotImplementedError, RuntimeError) as error:
        msg = "The EPUB is broken."
        raise RefusedError(msg) from error


def check_ends(path: Path) -> None:
    """Check that the file is an EPUB from its first byte to its last one.

    A file can be two things at once, such as a program with a ZIP after it.

    Args:
        path: The file.

    Raises:
        RefusedError: There is something else before or after the archive.
    """
    with path.open("rb") as file:
        head = file.read(EPUB_HEAD.stop)
        file.seek(-min(ZIP_END_SIZE, path.stat().st_size), 2)
        end = file.read()
    if not head.startswith(ZIP_HEAD) or head[EPUB_HEAD] != b"mimetypeapplication/epub+zip":
        msg = "It is not an EPUB."
        raise RefusedError(msg)
    if not end.startswith(ZIP_END):
        msg = "The EPUB is cut short, or has something after its end."
        raise RefusedError(msg)


def check_entries(entries: list[zipfile.ZipInfo]) -> None:
    """Check the list of files of an archive, before opening any.

    Args:
        entries: The files.

    Raises:
        RefusedError: Opening them would fill the memory, or write outside
            their folder.
    """
    names = [entry.filename for entry in entries]
    if len(names) > MAX_ENTRIES or sum(entry.file_size for entry in entries) > MAX_UNPACKED:
        msg = "The EPUB is too large once unpacked."
        raise RefusedError(msg)
    if names[0] != "mimetype" or entries[0].header_offset != 0 or len({name.casefold() for name in names}) < len(names):
        msg = "The EPUB has a file twice."
        raise RefusedError(msg)
    for entry in entries:
        path = PurePosixPath(entry.filename)
        if path.is_absolute() or ".." in path.parts or re.search(r"[\\:\x00-\x1f]", entry.filename):
            msg = "The EPUB has a file outside its folder."
        elif entry.file_size > MAX_ENTRY:
            msg = "The EPUB is too large once unpacked."
        elif stat.S_ISLNK(entry.external_attr >> 16):
            msg = "The EPUB has a symbolic link."
        elif entry.flag_bits & 1 or entry.filename == "META-INF/encryption.xml":
            msg = "The EPUB is encrypted."
        else:
            continue
        raise RefusedError(msg)


def check_entry(name: str, content: bytes) -> None:
    """Check one file of an EPUB by its content.

    Args:
        name: Its path in the archive.
        content: What it has.

    Raises:
        RefusedError: Books do not have files like this one.
    """
    suffix = PurePosixPath(name).suffix.lower()
    if suffix in MARKUP:
        Markup(name).read(content)
    elif suffix == ".css":
        check_css(name, content.decode("utf-8", "replace"))
    elif not (name == "mimetype" or content.startswith(SIGNATURES.get(suffix, ()))):
        msg = f"{name} is not a text, a picture or a font."
        raise RefusedError(msg)


def check_css(name: str, text: str) -> None:
    """Check a style sheet.

    Args:
        name: The file it is in.
        text: The styles.

    Raises:
        RefusedError: They run something, or ask for something from outside.
    """
    plain = CSS_ESCAPE.sub(lambda found: chr(min(int(found[1], 16), 0x10FFFF)) if found[1] else found[2], text)
    if "\x00" in text or CSS_ACTIVE.search(CSS_COMMENT.sub("", text)) or CSS_ACTIVE.search(CSS_COMMENT.sub("", plain)):
        msg = f"{name} has styles that run something or call outside."
        raise RefusedError(msg)


class Markup:
    """Reads a file of XML looking for what is not text."""

    def __init__(self, name: str) -> None:
        """Start.

        Args:
            name: The file, for the messages.
        """
        self.name = name
        self.style: list[str] | None = None

    def read(self, content: bytes) -> None:
        """Read the whole file.

        Args:
            content: The file.

        Raises:
            RefusedError: It is broken, or has something active.
        """
        parser = expat.ParserCreate()
        parser.StartElementHandler = self.start
        parser.EndElementHandler = self.end
        parser.CharacterDataHandler = self.text
        parser.EntityDeclHandler = self.entity
        parser.ProcessingInstructionHandler = self.instruction
        try:
            parser.Parse(content, True)  # noqa: FBT003 - expat takes no keywords
        except (expat.ExpatError, LookupError, ValueError) as error:
            msg = f"{self.name} is not well-formed."
            raise RefusedError(msg) from error

    def refuse(self, what: str) -> None:
        """Stop reading.

        Args:
            what: What the file has.

        Raises:
            RefusedError: Always.
        """
        msg = f"{self.name} has {what}."
        raise RefusedError(msg)

    def entity(self, *_declaration: object) -> None:
        """Refuse the entities that a file declares: they can grow without end, or read other files."""
        self.refuse("entities of its own")

    def instruction(self, _target: str, data: str) -> None:
        """Check an instruction, which can name a style sheet."""
        if "//" in data:
            self.refuse("a resource from outside")

    def start(self, tag: str, attributes: dict[str, str]) -> None:
        """Check an element and its attributes."""
        tag = tag.rpartition(":")[2].lower()
        if tag in ACTIVE_TAGS:
            self.refuse(f"<{tag}>")
        if tag == "style":
            self.style = []
        for full_name, value in attributes.items():
            name = full_name.rpartition(":")[2].lower()
            address = re.sub(r"[\x00-\x20]+", "", value).lower()
            if name.startswith("on") or (name == "http-equiv" and address == "refresh"):
                self.refuse(f"the attribute {name}")
            elif name == "style":
                check_css(self.name, value)
            elif name in ADDRESSES and HAS_SCHEME.match(address):
                allowed = SAFE_LINK if tag in LINKS else PICTURE
                if allowed.match(address) is None:
                    self.refuse("an address that runs something or calls outside")

    def end(self, tag: str) -> None:
        """Check the styles of the page when they end."""
        if self.style is not None and tag.rpartition(":")[2].lower() == "style":
            check_css(self.name, "".join(self.style))
            self.style = None

    def text(self, data: str) -> None:
        """Keep the text of the styles."""
        if self.style is not None:
            self.style.append(data)


def read_package(book: zipfile.ZipFile) -> dict[str, list[str]]:
    """Read what an EPUB says about itself.

    Args:
        book: The archive, whose files are already checked.

    Returns:
        The identifiers and the languages of its package.

    Raises:
        RefusedError: It has no package, or one without text.
    """
    try:
        container = ET.fromstring(book.read("META-INF/container.xml"))  # noqa: S314 - no entities: Markup read it
        rootfile = container.find(".//{*}rootfile")
        package = ET.fromstring(book.read(rootfile.get("full-path", "") if rootfile is not None else ""))  # noqa: S314
    except (KeyError, ET.ParseError) as error:
        msg = "The EPUB does not say where its text is."
        raise RefusedError(msg) from error
    if package.find(".//{*}spine/{*}itemref") is None:
        msg = "The EPUB has no text."
        raise RefusedError(msg)
    return {
        key: [(node.text or "").strip() for node in package.iter(f"{DC}{tag}")]
        for key, tag in (("identifiers", "identifier"), ("languages", "language"))
    }


def main() -> None:
    """Check the file named in the command line, and print the result."""
    resource.setrlimit(resource.RLIMIT_AS, (MEMORY, MEMORY))
    resource.setrlimit(resource.RLIMIT_CPU, (CPU_SECONDS, CPU_SECONDS))
    resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
    [name, file_format] = sys.argv[1:]
    try:
        result = {"problem": "", **check(Path(name), file_format)}
    except RefusedError as error:
        result = {"problem": str(error)}
    sys.stdout.write(json.dumps(result))


if __name__ == "__main__":
    main()
