import Link from "next/link";

import type { BookSummary } from "@/lib/books";
import { joinNames } from "@/lib/books";

import styles from "./FeaturedBooks.module.css";

/** "For our next meeting": a programme of free books. Nothing when there are none. */
export function FeaturedBooks({ books }: { books: readonly BookSummary[] }) {
  if (books.length === 0) {
    return null;
  }
  return (
    <section aria-labelledby="featured" className={styles.section}>
      <h2 id="featured" className={styles.title}>
        For our next meeting
      </h2>
      <ul className={styles.list}>
        {books.map((book) => (
          <li key={book.id} className={styles.item}>
            <span className={styles.book}>{book.title}</span>
            <span className={styles.author}>{joinNames(book.authors)}</span>
            <span aria-hidden="true" className={styles.leader} />
            <Link
              href={`/book/${book.id}`}
              aria-label={`Download free: ${book.title}`}
              className={styles.link}
            >
              Download free
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}
