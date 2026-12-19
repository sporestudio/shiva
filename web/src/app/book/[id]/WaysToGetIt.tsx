import buttons from "@/components/buttons.module.css";
import type { Reader } from "@/lib/api/library";
import type { Book } from "@/lib/books";
import { bookshopLink, libraryLink } from "@/lib/providers";

import { AlertRequest } from "./AlertRequest";
import styles from "./WaysToGetIt.module.css";

/** Borrow, buy or wait: what to do when there is no download. */
export function WaysToGetIt({ book, reader }: { book: Book; reader: Reader | null }) {
  return (
    <div className={styles.card}>
      <section className={styles.way}>
        <div className={styles.text}>
          <h2 className={styles.title}>Borrow it</h2>
          <p>Free with your public library card.</p>
        </div>
        <a
          href={libraryLink(book)}
          rel="noreferrer"
          className={`${buttons.primary} ${styles.action}`}
        >
          Find a library
        </a>
      </section>
      <section className={styles.way}>
        <div className={styles.text}>
          <h2 className={styles.title}>Buy it</h2>
          <p>In print or as an ebook.</p>
        </div>
        <a
          href={bookshopLink(book)}
          rel="noreferrer"
          className={`${buttons.secondary} ${styles.action}`}
        >
          Find a bookshop
        </a>
      </section>
      <AlertRequest bookId={book.id} following={reader?.shelves.includes("alert") ?? null} />
    </div>
  );
}
