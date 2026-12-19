import type { BookSummary } from "./books";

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
