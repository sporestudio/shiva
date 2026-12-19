"use client";

import Link from "next/link";
import { useState } from "react";

import buttons from "@/components/buttons.module.css";
import fields from "@/components/fields.module.css";
import type { Reader } from "@/lib/api/library";
import type { Edition } from "@/lib/books";
import { FORMATS, formatLabel } from "@/lib/books";
import { keepBook, NOT_SAVED, removeBook } from "@/lib/shelves";

import styles from "./DownloadCard.module.css";

interface Props {
  bookId: number;
  files: Edition["files"];
  sourceName: string;
  /** Null for a visitor without an account. */
  reader: Reader | null;
}

/**
 * "Choose a format": the files of a free edition and their download. The
 * server keeps the download of a signed-in reader in their library.
 */
export function DownloadCard({ bookId, files, sourceName, reader }: Props) {
  const preferred = files.find(({ format }) => format === reader?.account.preferred_format);
  const [fileId, setFileId] = useState((preferred ?? files[0])?.id);
  const [started, setStarted] = useState(false);
  const [saved, setSaved] = useState(reader?.shelves.includes("to_read") ?? false);
  const [failed, setFailed] = useState(false);
  const file = files.find(({ id }) => id === fileId);
  if (!file) {
    return null;
  }

  async function toggleSaved() {
    const next = !saved;
    setSaved(next);
    const done = await (next ? keepBook(bookId, "to_read") : removeBook(bookId, "to_read"));
    setFailed(!done);
    if (!done) {
      setSaved(saved);
    }
  }

  return (
    <section aria-labelledby="formats" className={styles.card}>
      <h2 id="formats" className={styles.title}>
        Choose a format
      </h2>
      <div role="group" aria-labelledby="formats" className={styles.formats}>
        {files.map(({ id, format }) => (
          <button
            key={id}
            type="button"
            aria-pressed={id === file.id}
            className={styles.format}
            onClick={() => {
              setFileId(id);
              setStarted(false);
            }}
          >
            <span className={styles.name}>{formatLabel(format)}</span>
            <span className={styles.use}>{FORMATS.find(({ value }) => value === format)?.use}</span>
          </button>
        ))}
      </div>
      <div className={styles.actions}>
        <a
          href={file.download_url}
          download
          className={`${buttons.primary} ${styles.download}`}
          onClick={() => {
            setStarted(true);
            // The book leaves "To read": it is now among the downloads.
            setSaved(false);
          }}
        >
          Download {formatLabel(file.format)} free
        </a>
        {reader ? (
          <button
            type="button"
            aria-pressed={saved}
            className={`${buttons.secondary} ${styles.save}`}
            onClick={() => {
              void toggleSaved();
            }}
          >
            {saved ? "Saved" : "Save for later"}
          </button>
        ) : (
          <Link href="/account" className={`${buttons.secondary} ${styles.save}`}>
            Save for later
          </Link>
        )}
      </div>
      <p className={styles.origin}>
        {file.converted_from
          ? `Converted from the ${sourceName} ${formatLabel(file.converted_from)}.`
          : `File from ${sourceName}.`}
      </p>
      <div aria-live="polite">
        {failed && <p className={fields.error}>{NOT_SAVED}</p>}
        {started && (
          <p className={styles.notice}>
            {reader ? (
              <>
                Your download has started and the book is in your library.{" "}
                <Link href="/library">See my library</Link>
              </>
            ) : (
              "Your download has started."
            )}
          </p>
        )}
      </div>
    </section>
  );
}
