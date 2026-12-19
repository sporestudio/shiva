import Link from "next/link";

import buttons from "@/components/buttons.module.css";
import type { Book } from "@/lib/books";
import { bookshopLink, libraryLink } from "@/lib/providers";

import styles from "./WaysToGetIt.module.css";

/** Borrow, buy or wait: what to do when there is no download. */
export function WaysToGetIt({ book }: { book: Book }) {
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
      <section className={styles.way}>
        <div className={styles.text}>
          <h2 className={styles.title}>Wait for an alert</h2>
          <p>We email you if a free, legal edition appears.</p>
        </div>
        <Link href="/account" className={`${buttons.secondary} ${styles.action}`}>
          Alert me
        </Link>
      </section>
    </div>
  );
}
