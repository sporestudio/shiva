"use client";

import Link from "next/link";
import type { SyntheticEvent } from "react";
import { useId, useState } from "react";

import buttons from "@/components/buttons.module.css";
import fields from "@/components/fields.module.css";
import { TextField } from "@/components/TextField";
import { fieldText } from "@/lib/forms";
import type { ReportResult } from "@/lib/reports";
import { REPORT_REASONS, sendReport } from "@/lib/reports";

import styles from "./ReportForm.module.css";

const NOT_SENT: Record<Exclude<ReportResult, "sent">, string> = {
  invalid: "Please check the explanation and the email address.",
  "too-many": "Too many reports from here. Please wait an hour and try again.",
  failed: "We could not send the report. Please try again in a moment.",
};

/** The form to report a problem with a book, without an account. */
export function ReportForm({ bookId }: { bookId: number }) {
  const id = useId();
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<ReportResult | null>(null);

  async function submit(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const reason = REPORT_REASONS.find(({ value }) => value === data.get("reason"));
    if (!reason) {
      return; // The browser asks for it: the options are required.
    }
    setResult(null);
    setBusy(true);
    setResult(
      await sendReport(bookId, {
        reason: reason.value,
        message: fieldText(data, "message"),
        contact_email: fieldText(data, "email"),
      }),
    );
    setBusy(false);
  }

  const sent = result === "sent";
  return (
    <>
      {/* Always in the page, so that screen readers announce what appears in it. */}
      <div aria-live="polite">
        {sent && (
          <p className={styles.notice}>Thank you. We have your report and will review it.</p>
        )}
      </div>
      {sent ? (
        <Link href={`/book/${bookId}`} className={buttons.secondary}>
          Back to the book
        </Link>
      ) : (
        <form
          aria-label="Report a problem"
          className={styles.form}
          onSubmit={(event) => {
            void submit(event);
          }}
        >
          <fieldset className={styles.reasons}>
            <legend className={fields.label}>What is wrong?</legend>
            {REPORT_REASONS.map(({ value, label }) => (
              <label key={value} className={styles.reason}>
                <input type="radio" name="reason" value={value} required />
                <span>{label}</span>
              </label>
            ))}
          </fieldset>
          <div>
            <label htmlFor={`${id}-message`} className={fields.label}>
              Tell us more
            </label>
            <textarea
              id={`${id}-message`}
              name="message"
              required
              maxLength={4000}
              className={fields.textarea}
              aria-describedby={`${id}-hint`}
            />
            <p id={`${id}-hint`} className={fields.hint}>
              If it is about your rights, say which work is yours and which edition uses it.
            </p>
          </div>
          <TextField
            label="Email (optional)"
            name="email"
            type="email"
            autoComplete="email"
            maxLength={254}
            hint="Only to answer this report."
          />
          <div aria-live="polite">
            {result && <p className={fields.error}>{NOT_SENT[result]}</p>}
          </div>
          <button type="submit" disabled={busy} className={`${buttons.primary} ${styles.submit}`}>
            Send report
          </button>
        </form>
      )}
    </>
  );
}
