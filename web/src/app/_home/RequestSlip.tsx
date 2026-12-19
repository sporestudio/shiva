import Form from "next/form";

import buttons from "@/components/buttons.module.css";
import { BallotCard } from "@/components/BallotCard";
import { FORMATS } from "@/lib/books";

import styles from "./RequestSlip.module.css";

/** The search of the home page, as a slip to ask for a book at the desk. */
export function RequestSlip() {
  return (
    <BallotCard sealed>
      <div className={styles.slip}>
        <p className={styles.kicker}>Request slip</p>
        <h1 className={styles.title}>Be free to read</h1>
        <p className={styles.lead}>
          Take a seat and ask for a book. We search the legal libraries for you, and every free book
          is yours to keep.
        </p>
        <Form action="/search" role="search" className={styles.form}>
          <div className={styles.row}>
            <label htmlFor="q" className={styles.label}>
              Title or author
            </label>
            <input id="q" name="q" type="search" maxLength={200} className={styles.query} />
          </div>
          <div className={styles.row}>
            <label htmlFor="format" className={styles.label}>
              Format
            </label>
            <select id="format" name="format" className={styles.format}>
              <option value="">Any</option>
              {FORMATS.map(({ value, label }) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
            <button type="submit" className={`${buttons.primary} ${styles.submit}`}>
              Find the book
            </button>
          </div>
        </Form>
      </div>
    </BallotCard>
  );
}
