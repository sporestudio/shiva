"use client";

import Link from "next/link";
import { useState } from "react";

import buttons from "@/components/buttons.module.css";
import { keepBook, NOT_SAVED, removeBook } from "@/lib/shelves";

import styles from "./WaysToGetIt.module.css";

interface Props {
  bookId: number;
  /** Whether the reader already follows the book; null for a visitor without an account. */
  following: boolean | null;
}

/** "Wait for an alert". It needs an account, so a visitor is taken to join. */
export function AlertRequest({ bookId, following: initial }: Props) {
  const [following, setFollowing] = useState(initial === true);
  const [failed, setFailed] = useState(false);

  async function toggle() {
    const next = !following;
    setFollowing(next);
    const saved = await (next ? keepBook(bookId, "alert") : removeBook(bookId, "alert"));
    setFailed(!saved);
    if (!saved) {
      setFollowing(following);
    }
  }

  const note = following
    ? "Alert saved in your library."
    : "We email you if a free, legal edition appears.";
  return (
    <section className={styles.way}>
      <div className={styles.text}>
        <h2 className={styles.title}>Wait for an alert</h2>
        <p aria-live="polite">{failed ? NOT_SAVED : note}</p>
      </div>
      {initial === null ? (
        <Link href="/account" className={`${buttons.secondary} ${styles.action}`}>
          Alert me
        </Link>
      ) : (
        <button
          type="button"
          aria-pressed={following}
          className={`${buttons.secondary} ${styles.action}`}
          onClick={() => {
            void toggle();
          }}
        >
          {following ? "Remove alert" : "Alert me"}
        </button>
      )}
    </section>
  );
}
