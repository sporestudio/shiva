import type { Book } from "./books";

/*
 * Where to borrow or buy a book that we cannot offer. Provisional choices
 * (docs/roadmap.md, open items): the author has not picked the providers yet.
 * The links carry the title and the author, and nothing about the reader.
 */

function query(book: Pick<Book, "title" | "authors">): string {
  return [book.title, ...book.authors].join(" ");
}

/** WorldCat: lists the libraries that hold the book, in any country. */
export function libraryLink(book: Pick<Book, "title" | "authors">): string {
  return `https://search.worldcat.org/search?${new URLSearchParams({ q: query(book) })}`;
}

/** Todos tus libros: the search engine of the Spanish independent bookshops. */
export function bookshopLink(book: Pick<Book, "title" | "authors">): string {
  return `https://www.todostuslibros.com/busquedas?${new URLSearchParams({ keyword: query(book) })}`;
}
