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
