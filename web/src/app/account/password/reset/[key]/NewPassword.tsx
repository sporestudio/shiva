"use client";

import Link from "next/link";
import type { SyntheticEvent } from "react";
import { useState } from "react";

import buttons from "@/components/buttons.module.css";
import fields from "@/components/fields.module.css";
import page from "@/components/page.module.css";
import { TextField } from "@/components/TextField";
import type { FieldError } from "@/lib/auth";
import { changePassword } from "@/lib/auth";
import { fieldText } from "@/lib/forms";

import styles from "./NewPassword.module.css";

/** Picks a new password, with the key of the link in the email. */
export function NewPassword({ resetKey }: { resetKey: string }) {
  const [done, setDone] = useState(false);
  const [errors, setErrors] = useState<FieldError[]>([]);

  async function submit(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault();
    const password = fieldText(new FormData(event.currentTarget), "password");
    const result = await changePassword(resetKey, password);
    if (result.status === "failed") {
      setErrors(result.errors);
    } else {
      setDone(true);
    }
  }

  if (done) {
    return (
      <div role="status">
        <h1 className={page.title}>Your password has changed</h1>
        <p>You can sign in with the new one.</p>
        <Link href="/account?mode=sign-in" className={buttons.primary}>
          Sign in
        </Link>
      </div>
    );
  }
  const badLink = errors.some(({ param }) => param === "key");
  const otherError = errors.find(({ param }) => param !== "password")?.message;
  return (
    <>
      <h1 className={page.title}>Change your password</h1>
      <form
        className={styles.form}
        onSubmit={(event) => {
          void submit(event);
        }}
      >
        <TextField
          label="New password"
          name="password"
          type="password"
          autoComplete="new-password"
          minLength={10}
          required
          hint="At least 10 characters."
          error={errors.find(({ param }) => param === "password")?.message}
        />
        <div aria-live="polite">
          {badLink ? (
            <p className={fields.error}>
              This link is not complete, or it no longer works.{" "}
              <Link href="/account?mode=sign-in">Ask for another one</Link>.
            </p>
          ) : (
            otherError && <p className={fields.error}>{otherError}</p>
          )}
        </div>
        <button type="submit" className={buttons.primary}>
          Change password
        </button>
      </form>
    </>
  );
}
