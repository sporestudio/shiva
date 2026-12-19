import Form from "next/form";

import type { Search } from "@/lib/search";

import styles from "./SearchField.module.css";

/** The search of the results page, in the header. It keeps the filters. */
export function SearchField({ search }: { search: Search }) {
  return (
    // The key resets the field when the query changes from elsewhere.
    <Form key={search.q} action="/search" role="search" className={styles.form}>
      <label htmlFor="q" className="visually-hidden">
        Title or author
      </label>
      <input
        id="q"
        name="q"
        type="search"
        maxLength={200}
        defaultValue={search.q}
        className={styles.input}
      />
      {(["availability", "format", "language"] as const).map(
        (name) =>
          search[name] && <input key={name} type="hidden" name={name} value={search[name]} />,
      )}
      <button type="submit" className={styles.button}>
        Search
      </button>
    </Form>
  );
}
