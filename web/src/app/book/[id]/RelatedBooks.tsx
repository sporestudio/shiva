import Link from "next/link";

import { BookCover } from "@/components/BookCover";
import type { Book } from "@/lib/books";
import { joinNames } from "@/lib/books";

import styles from "./RelatedBooks.module.css";

/** "Meanwhile, free books by the same author". Nothing when there are none. */
export function RelatedBooks({ book }: { book: Book }) {
  if (book.related.length === 0) {
    return null;
  }
  return (
    <section aria-labelledby="related">
      <h2 id="related" className={styles.title}>
        Meanwhile, free books by {joinNames(book.authors)}
      </h2>
      <div className={styles.grid}>
        {book.related.map((other) => (
          <Link key={other.id} href={`/book/${other.id}`} className={styles.book}>
            <BookCover bookId={other.id} title={other.title} size="tiny" />
            <span>{other.title}</span>
          </Link>
        ))}
      </div>
    </section>
  );
}
