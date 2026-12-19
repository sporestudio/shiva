import styles from "./page.module.css";

export default function Home() {
  return (
    <main className={styles.main}>
      <h1 className={styles.title}>Be free to read</h1>
      <p className={styles.lead}>
        Take a seat and ask for a book. We search the legal libraries for you, and every free book
        is yours to keep.
      </p>
    </main>
  );
}
