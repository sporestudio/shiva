"use client";

import Link from "next/link";
import { useId, useState } from "react";

import buttons from "@/components/buttons.module.css";
import { EmptyState } from "@/components/EmptyState";
import fields from "@/components/fields.module.css";
import type { LibraryEntry, Shelf } from "@/lib/api/library";
import { NOT_SAVED, removeBook } from "@/lib/shelves";

import { ShelfBook } from "./ShelfBook";
import styles from "./Shelves.module.css";

const TABS: readonly { shelf: Shelf; label: string }[] = [
  { shelf: "downloaded", label: "Downloaded" },
  { shelf: "to_read", label: "To read" },
  { shelf: "alert", label: "Alerts" },
];

/** Without accents or capitals, so "bronte" finds Brontë. */
function plain(text: string): string {
  return text
    .normalize("NFD")
    .replace(/\p{Diacritic}/gu, "")
    .toLowerCase();
}

/** The books of a reader, one shelf at a time, with a search on the shelf. */
export function Shelves({ entries }: { entries: readonly LibraryEntry[] }) {
  const searchId = useId();
  const [shelf, setShelf] = useState<Shelf>("downloaded");
  const [query, setQuery] = useState("");
  const [removed, setRemoved] = useState<readonly LibraryEntry[]>([]);
  const [error, setError] = useState("");

  const kept = entries.filter((entry) => !removed.includes(entry));
  const onShelf = kept.filter((entry) => entry.shelf === shelf);
  const wanted = plain(query.trim());
  const shown = onShelf.filter(({ book }) =>
    plain([book.title, ...book.authors].join(" ")).includes(wanted),
  );

  async function remove(entry: LibraryEntry) {
    setError("");
    setRemoved((before) => [...before, entry]);
    if (!(await removeBook(entry.book.id, entry.shelf))) {
      setRemoved((before) => before.filter((other) => other !== entry));
      setError(NOT_SAVED);
    }
  }

  return (
    <>
      <div className={styles.tools}>
        <div role="group" aria-label="Shelf" className={styles.tabs}>
          {TABS.map((tab) => (
            <button
              key={tab.shelf}
              type="button"
              aria-pressed={tab.shelf === shelf}
              className={buttons.toggle}
              onClick={() => {
                setShelf(tab.shelf);
              }}
            >
              {tab.label} ({kept.filter((entry) => entry.shelf === tab.shelf).length})
            </button>
          ))}
        </div>
        <div className={styles.search}>
          <label htmlFor={searchId} className="visually-hidden">
            Search my library
          </label>
          <input
            id={searchId}
            type="search"
            placeholder="Search my library"
            value={query}
            className={fields.input}
            onChange={(event) => {
              setQuery(event.target.value);
            }}
          />
        </div>
      </div>
      <p aria-live="polite" className="visually-hidden">
        {shown.length} {shown.length === 1 ? "book" : "books"}
      </p>
      <div aria-live="polite">{error && <p className={fields.error}>{error}</p>}</div>
      <div className={styles.shelf}>
        {shown.map((entry) => (
          <ShelfBook
            key={`${entry.shelf}-${entry.book.id}`}
            entry={entry}
            onRemove={() => {
              void remove(entry);
            }}
          />
        ))}
      </div>
      {onShelf.length === 0 && (
        <EmptyState title="This shelf is empty">
          <p>Find a title to download, or save it for later.</p>
          <Link href="/search" className={buttons.primary}>
            Find books
          </Link>
        </EmptyState>
      )}
      {onShelf.length > 0 && shown.length === 0 && (
        <EmptyState title="We could not find that book">
          <p>Check the title or try the author alone.</p>
        </EmptyState>
      )}
    </>
  );
}
