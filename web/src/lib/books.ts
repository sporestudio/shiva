import type { components } from "./api/schema";

export type BookSummary = components["schemas"]["BookSummary"];
export type Book = components["schemas"]["BookOut"];
export type Edition = components["schemas"]["EditionOut"];
export type FileFormat = components["schemas"]["FileFormat"];

interface FormatInfo {
  value: FileFormat;
  label: string;
  /** What reads it, as shown in the format picker. */
  use: string;
}

/** Every format, in the order the site shows them. */
export const FORMATS: readonly FormatInfo[] = [
  { value: "epub", label: "EPUB", use: "Phone and tablet" },
  { value: "pdf", label: "PDF", use: "Computer and print" },
  { value: "mobi", label: "MOBI", use: "Older Kindle" },
  { value: "azw3", label: "AZW3", use: "Kindle" },
];

export function formatLabel(format: FileFormat): string {
  return format.toUpperCase();
}

const languageNames = new Intl.DisplayNames(["en"], { type: "language" });

/** The English name of a language code, or the code itself when it has none. */
export function languageName(code: string): string {
  return languageNames.of(code) ?? code;
}

const list = new Intl.ListFormat("en", { type: "conjunction" });

/** "Ana, Luis, and Eva". */
export function joinNames(names: readonly string[]): string {
  return list.format(names);
}

/** "Jane Austen, 1813", with only the parts that are known. */
export function authorAndYear(book: Pick<BookSummary, "authors" | "first_published">): string {
  return [joinNames(book.authors), book.first_published?.toString() ?? ""]
    .filter(Boolean)
    .join(", ");
}

const CREDITS = {
  translator: "Translated by",
  illustrator: "Illustrated by",
  contributor: "With texts by",
} as const;

/** "Jane Austen, 1813. In English", with the title of a translation and the people behind it. */
export function editionByline(book: Book, edition: Edition): string {
  const title = edition.title === book.title ? "" : `, as “${edition.title}”`;
  const credits = edition.contributors.map(({ name, role }) => `${CREDITS[role]} ${name}`);
  return [authorAndYear(book), `In ${languageName(edition.language)}${title}`, ...credits]
    .filter(Boolean)
    .join(". ");
}

/** "English, 1813", with a number when others in the list would read the same. */
export function editionLabel(edition: Edition, editions: readonly Edition[]): string {
  const label = ({ language, year }: Edition) =>
    [languageName(language), year].filter(Boolean).join(", ");
  const same = editions.filter((other) => label(other) === label(edition));
  return same.length > 1
    ? `${label(edition)}, edition ${same.indexOf(edition) + 1}`
    : label(edition);
}

/**
 * The edition to show: the one the reader asked for. If none, one they can
 * download, in their language when there is one.
 */
export function chooseEdition(
  book: Book,
  { id, language }: { id?: string; language?: string } = {},
): Edition | undefined {
  const free = book.editions.filter((edition) => edition.files.length > 0);
  return (
    book.editions.find((edition) => edition.id.toString() === id) ??
    free.find((edition) => edition.language === language) ??
    free[0] ??
    book.editions[0]
  );
}
