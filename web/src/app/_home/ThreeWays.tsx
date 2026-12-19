import styles from "./ThreeWays.module.css";

const WAYS = [
  {
    title: "Free books are yours",
    text: "Download public domain and openly licensed works in the format you like. No account needed.",
  },
  {
    title: "Newer books are lent",
    text: "If a book is still in copyright, we show you how to borrow it from your public library.",
  },
  {
    title: "The rest can be bought",
    text: "We point you to bookshops, or let you know when the book becomes free.",
  },
];

/** The dark band that explains what happens with each kind of book. */
export function ThreeWays() {
  return (
    <section aria-labelledby="ways" className={styles.band}>
      <div className={styles.inner}>
        <h2 id="ways" className={styles.title}>
          Three ways to read
        </h2>
        <div className={styles.columns}>
          {WAYS.map(({ title, text }) => (
            <div key={title} className={styles.column}>
              <h3 className={styles.heading}>{title}</h3>
              <p className={styles.text}>{text}</p>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
