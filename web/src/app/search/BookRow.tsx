import Link from "next/link";

import { BookCover } from "@/components/BookCover";
import buttons from "@/components/buttons.module.css";
import type { BookSummary } from "@/lib/books";
import { authorAndYear, formatLabel, languageName } from "@/lib/books";

import styles from "./BookRow.module.css";

function note(book: BookSummary): string {
  switch (book.availability) {
    case "free":
      return `${book.licence || "Public domain"}. ${book.formats.map(formatLabel).join(", ")}`;
    case "copyrighted":
      return "In copyright: borrow, buy or get an alert";
    case "unknown":
      return "Rights not confirmed: borrow, buy or get an alert";
  }
}

/** One book in the results. */
export function BookRow({ book }: { book: BookSummary }) {
  const href = `/book/${book.id}`;
  const isFree = book.availability === "free";
  return (
    <article className={styles.row}>
      <BookCover bookId={book.id} title={book.title} size="thumbnail" />
      <div className={styles.details}>
        <h2 className={styles.title}>
          <Link href={href}>{book.title}</Link>
        </h2>
        <p className={styles.byline}>
          {[authorAndYear(book), book.languages.map(languageName).join(", ")]
            .filter(Boolean)
            .join(". ")}
        </p>
        <p className={styles.note}>{note(book)}</p>
      </div>
      <Link
        href={href}
        aria-label={`${isFree ? "Download free" : "See options"}: ${book.title}`}
        className={`${isFree ? buttons.primary : buttons.secondary} ${styles.action}`}
      >
        {isFree ? "Download free" : "See options"}
      </Link>
    </article>
  );
}
