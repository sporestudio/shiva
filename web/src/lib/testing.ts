import type { Book, BookSummary, Edition } from "./books";

/** A free book for the tests, with the given changes. */
export function bookSummary(changes: Partial<BookSummary> = {}): BookSummary {
  return {
    id: 1,
    title: "Pride and Prejudice",
    authors: ["Jane Austen"],
    first_published: 1813,
    languages: ["en"],
    availability: "free",
    formats: ["epub", "pdf"],
    licence: "",
    ...changes,
  };
}

/** A free edition for the tests, with an original EPUB and a converted AZW3. */
export function bookEdition(changes: Partial<Edition> = {}): Edition {
  return {
    id: 10,
    title: "Pride and Prejudice",
    language: "en",
    year: 1813,
    contributors: [],
    source: {
      name: "Project Gutenberg",
      url: "https://www.gutenberg.org/ebooks/1342",
      notice: "",
      terms_url: "https://www.gutenberg.org/policy/license.html",
    },
    licence: "",
    licence_url: "",
    rights: "free",
    reason: "Jane Austen died in 1817.",
    files: [
      { id: 100, format: "epub", size: 1, converted_from: null, download_url: "/api/files/100" },
      { id: 101, format: "azw3", size: 1, converted_from: "epub", download_url: "/api/files/101" },
    ],
    ...changes,
  };
}

/** A free book with one edition, for the tests. */
export function bookDetails(changes: Partial<Book> = {}): Book {
  return { ...bookSummary(), synopsis: "", editions: [bookEdition()], related: [], ...changes };
}
