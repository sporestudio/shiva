import styles from "./BookCover.module.css";

const TONES = 7;

interface Props {
  /** Decides the grey, so a book keeps its cover on every page. */
  bookId: number;
  title: string;
  author?: string;
  size: "large" | "shelf" | "thumbnail" | "tiny";
}

/** A generated cover. Decorative: the title is always written next to it. */
export function BookCover({ bookId, title, author, size }: Props) {
  return (
    <span
      aria-hidden="true"
      className={`${styles.cover} ${styles[size]}`}
      style={{ backgroundColor: `var(--cover-${(bookId % TONES) + 1})` }}
    >
      <span className={styles.frame}>
        {size !== "tiny" && <span className={styles.title}>{title}</span>}
        {(size === "large" || size === "shelf") && <span className={styles.author}>{author}</span>}
      </span>
    </span>
  );
}
