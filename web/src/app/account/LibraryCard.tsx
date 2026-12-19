"use client";

import { useRouter } from "next/navigation";
import type { SyntheticEvent } from "react";
import { useRef, useState } from "react";

import buttons from "@/components/buttons.module.css";
import fields from "@/components/fields.module.css";
import { Logo } from "@/components/Logo";
import { TextField } from "@/components/TextField";
import type { FieldError } from "@/lib/auth";
import { join, requestPasswordLink, signIn } from "@/lib/auth";
import { fieldText } from "@/lib/forms";

import styles from "./LibraryCard.module.css";

type Mode = "join" | "sign-in";

const MODES: readonly { value: Mode; label: string }[] = [
  { value: "join", label: "Join" },
  { value: "sign-in", label: "Sign in" },
];

/** "Your library card": join or sign in. */
export function LibraryCard({ initialMode }: { initialMode: Mode }) {
  const router = useRouter();
  const form = useRef<HTMLFormElement>(null);
  const [mode, setMode] = useState(initialMode);
  const [busy, setBusy] = useState(false);
  const [errors, setErrors] = useState<FieldError[]>([]);
  const [notice, setNotice] = useState("");
  const isJoin = mode === "join";

  const errorOf = (param: string) => errors.find((error) => error.param === param)?.message;
  const formError = errors.find(
    ({ param }) => !param || !["email", "password", "terms"].includes(param),
  )?.message;

  function reset() {
    setErrors([]);
    setNotice("");
  }

  async function submit(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const email = fieldText(data, "email");
    const password = fieldText(data, "password");
    reset();
    setBusy(true);
    const result = await (isJoin
      ? join(email, password, data.has("terms"))
      : signIn(email, password));
    setBusy(false);
    if (result.status === "failed") {
      setErrors(result.errors);
    } else if (result.status === "confirm-email") {
      setNotice("Check your email: we have sent you a link to confirm your address.");
    } else {
      router.refresh();
    }
  }

  async function sendLink() {
    const email = form.current?.elements.namedItem("email");
    if (!(email instanceof HTMLInputElement) || !email.reportValidity()) {
      return;
    }
    reset();
    const result = await requestPasswordLink(email.value);
    if (result.status === "failed") {
      setErrors(result.errors);
    } else {
      setNotice(
        "If there is a card for that address, a link to change the password is on its way.",
      );
    }
  }

  return (
    <div className={styles.layout}>
      <div className={styles.benefits}>
        <Logo tone="dark" height={92} />
        <h1 className={styles.title}>Your library card</h1>
        <p>You can download without an account. With one, you can also:</p>
        <ul className={styles.list}>
          <li>Download your books again on any device</li>
          <li>Save titles for later</li>
          <li>Get an alert when a book becomes free</li>
        </ul>
      </div>
      <div className={styles.forms}>
        <div role="group" aria-label="Join or sign in" className={styles.modes}>
          {MODES.map(({ value, label }) => (
            <button
              key={value}
              type="button"
              aria-pressed={mode === value}
              className={styles.mode}
              onClick={() => {
                setMode(value);
                reset();
              }}
            >
              {label}
            </button>
          ))}
        </div>
        <form
          ref={form}
          aria-label={isJoin ? "Join" : "Sign in"}
          className={styles.form}
          onSubmit={(event) => {
            void submit(event);
          }}
        >
          <TextField
            label="Email"
            name="email"
            type="email"
            autoComplete="email"
            required
            error={errorOf("email")}
          />
          <TextField
            key={mode}
            label="Password"
            name="password"
            type="password"
            autoComplete={isJoin ? "new-password" : "current-password"}
            minLength={isJoin ? 10 : undefined}
            required
            error={errorOf("password")}
            hint={
              isJoin ? (
                "At least 10 characters."
              ) : (
                <>
                  Forgotten it?{" "}
                  <button
                    type="button"
                    className={styles.inlineButton}
                    onClick={() => {
                      void sendLink();
                    }}
                  >
                    We can email you a link to change it.
                  </button>
                </>
              )
            }
          />
          {isJoin && (
            <div>
              <label className={styles.terms}>
                <input type="checkbox" name="terms" required />
                <span>I accept the terms and the privacy policy</span>
              </label>
              {errorOf("terms") && <p className={fields.error}>{errorOf("terms")}</p>}
            </div>
          )}
          <div aria-live="polite">
            {formError && <p className={fields.error}>{formError}</p>}
            {notice && <p className={styles.notice}>{notice}</p>}
          </div>
          <button type="submit" disabled={busy} className={`${buttons.primary} ${styles.submit}`}>
            {isJoin ? "Join" : "Sign in"}
          </button>
        </form>
      </div>
    </div>
  );
}
