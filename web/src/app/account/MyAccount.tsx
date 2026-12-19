"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useId, useState } from "react";

import buttons from "@/components/buttons.module.css";
import fields from "@/components/fields.module.css";
import type { Account, Preferences } from "@/lib/api/account";
import { api } from "@/lib/api/client";
import { signOut } from "@/lib/auth";
import { FORMATS, languageName } from "@/lib/books";

import styles from "./MyAccount.module.css";

const FAILED = "We could not reach the library. Please try again in a moment.";

interface Props {
  account: Account;
  /** The languages of the catalog. */
  languages: readonly string[];
}

/** The preferences of a signed-in reader. Every change is saved at once. */
export function MyAccount({ account, languages }: Props) {
  const router = useRouter();
  const id = useId();
  const [preferences, setPreferences] = useState<Preferences>({
    preferred_format: account.preferred_format,
    book_language: account.book_language,
    email_alerts: account.email_alerts,
  });
  const [message, setMessage] = useState("");
  const [confirming, setConfirming] = useState(false);

  async function change(changes: Partial<Preferences>) {
    const body = { ...preferences, ...changes };
    setPreferences(body);
    setMessage("");
    const saved = await api.PUT("/api/account/preferences", { body }).then(
      ({ response }) => response.ok,
      () => false,
    );
    if (!saved) {
      setPreferences(preferences);
    }
    setMessage(saved ? "Saved." : FAILED);
  }

  async function leave() {
    const { status } = await signOut();
    if (status === "signed-out") {
      router.refresh();
    } else {
      setMessage(FAILED);
    }
  }

  async function deleteAccount() {
    const deleted = await api.DELETE("/api/account").then(
      ({ response }) => response.ok,
      () => false,
    );
    if (deleted) {
      router.refresh();
    } else {
      setMessage(FAILED);
    }
  }

  const choices =
    preferences.book_language && !languages.includes(preferences.book_language)
      ? [...languages, preferences.book_language]
      : languages;

  return (
    <>
      <h1 className={styles.title}>My account</h1>
      <p className={styles.email}>{account.email}</p>
      <div className={styles.row}>
        <label htmlFor={`${id}-format`} className={styles.label}>
          Preferred format
        </label>
        <select
          id={`${id}-format`}
          value={preferences.preferred_format}
          className={`${fields.select} ${styles.select}`}
          onChange={(event) => {
            const format = FORMATS.find(({ value }) => value === event.target.value);
            if (format) {
              void change({ preferred_format: format.value });
            }
          }}
        >
          {FORMATS.map(({ value, label }) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
      </div>
      <div className={styles.row}>
        <label htmlFor={`${id}-language`} className={styles.label}>
          Book language
        </label>
        <select
          id={`${id}-language`}
          value={preferences.book_language}
          className={`${fields.select} ${styles.select}`}
          onChange={(event) => {
            void change({ book_language: event.target.value });
          }}
        >
          <option value="">All</option>
          {choices.map((code) => (
            <option key={code} value={code}>
              {languageName(code)}
            </option>
          ))}
        </select>
      </div>
      <label className={`${styles.row} ${styles.alerts}`}>
        <span>
          <span className={styles.label}>Email alerts</span>
          <span className={styles.help}>Only when a book you follow becomes free.</span>
        </span>
        <input
          type="checkbox"
          checked={preferences.email_alerts}
          onChange={(event) => {
            void change({ email_alerts: event.target.checked });
          }}
        />
      </label>
      <p aria-live="polite" className={styles.message}>
        {message}
      </p>
      <div className={styles.actions}>
        <Link href="/library" className={`${buttons.text} ${styles.library}`}>
          Go to my library
        </Link>
        <button
          type="button"
          className={buttons.text}
          onClick={() => {
            void leave();
          }}
        >
          Sign out
        </button>
        <button
          type="button"
          aria-expanded={confirming}
          className={buttons.text}
          onClick={() => {
            setConfirming(!confirming);
          }}
        >
          Delete account and data
        </button>
      </div>
      {confirming && (
        <div className={styles.confirm}>
          <p>This deletes your account, your library and your alerts. It cannot be undone.</p>
          <div className={styles.choices}>
            <button
              type="button"
              className={buttons.primary}
              onClick={() => {
                void deleteAccount();
              }}
            >
              Delete everything
            </button>
            <button
              type="button"
              className={buttons.secondary}
              onClick={() => {
                setConfirming(false);
              }}
            >
              Keep my account
            </button>
          </div>
        </div>
      )}
    </>
  );
}
