"use client";

import { useState } from "react";

import buttons from "@/components/buttons.module.css";
import type { Edition } from "@/lib/books";
import { FORMATS, formatLabel } from "@/lib/books";

import styles from "./DownloadCard.module.css";

interface Props {
  files: Edition["files"];
  sourceName: string;
}

/** "Choose a format": the files of a free edition and their download. */
export function DownloadCard({ files, sourceName }: Props) {
  const [fileId, setFileId] = useState(files[0]?.id);
  const [started, setStarted] = useState(false);
  const file = files.find(({ id }) => id === fileId);
  if (!file) {
    return null;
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
          }}
        >
          Download {formatLabel(file.format)} free
        </a>
      </div>
      <p className={styles.origin}>
        {file.converted_from
          ? `Converted from the ${sourceName} ${formatLabel(file.converted_from)}.`
          : `File from ${sourceName}.`}
      </p>
      <div aria-live="polite">
        {started && <p className={styles.notice}>Your download has started.</p>}
      </div>
    </section>
  );
}
