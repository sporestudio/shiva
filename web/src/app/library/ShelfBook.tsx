import Link from "next/link";

import { BookCover } from "@/components/BookCover";
import buttons from "@/components/buttons.module.css";
import type { LibraryEntry } from "@/lib/api/library";
import { formatLabel, joinNames } from "@/lib/books";

import styles from "./ShelfBook.module.css";

// In UTC, so the server and the browser write the same day.
const day = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "long", timeZone: "UTC" });

/** "EPUB, 17 December" for a download; for the rest, whether it is free here today. */
function note({ shelf, format, changed_at, book }: LibraryEntry): string {
  if (shelf === "downloaded" && format) {
    return `${formatLabel(format)}, ${day.format(new Date(changed_at))}`;
  }
  switch (book.availability) {
    case "free":
      return `Free in ${joinNames(book.formats.map(formatLabel))}`;
    case "copyrighted":
      return "In copyright";
    case "unknown":
      return "Rights not confirmed";
  }
}

function action({ shelf, book }: LibraryEntry): string {
  if (book.availability !== "free") {
    return "See options";
  }
  return shelf === "downloaded" ? "Download again" : "Download free";
}

interface Props {
  entry: LibraryEntry;
  onRemove: () => void;
}

/** A book standing on the shelf, with what can be done with it. */
export function ShelfBook({ entry, onRemove }: Props) {
  const { book } = entry;
  const href = `/book/${book.id}`;
  return (
    <article>
      <div className={styles.board}>
        <Link href={href} aria-label={book.title} className={styles.cover}>
          <BookCover
            bookId={book.id}
            title={book.title}
            author={joinNames(book.authors)}
            size="shelf"
          />
        </Link>
      </div>
      <div className={styles.details}>
        <h2 className={styles.title}>{book.title}</h2>
        <p className={styles.note}>{note(entry)}</p>
        <div className={styles.actions}>
          <Link
            href={href}
            aria-label={`${action(entry)}: ${book.title}`}
            className={`${buttons.text} ${styles.action}`}
          >
            {action(entry)}
          </Link>
          <button
            type="button"
            aria-label={`Remove ${book.title}`}
            className={buttons.text}
            onClick={onRemove}
          >
            Remove
          </button>
        </div>
      </div>
    </article>
  );
}
