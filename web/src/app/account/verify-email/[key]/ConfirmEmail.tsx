"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import buttons from "@/components/buttons.module.css";
import fields from "@/components/fields.module.css";
import page from "@/components/page.module.css";
import { confirmEmail } from "@/lib/auth";

/**
 * Confirms the address when the reader presses the button, and not when the
 * page opens: some mail programs open every link to check it.
 */
export function ConfirmEmail({ confirmationKey }: { confirmationKey: string }) {
  const router = useRouter();
  const [error, setError] = useState("");

  async function confirm() {
    const result = await confirmEmail(confirmationKey);
    if (result.status === "failed") {
      setError(result.errors[0]?.message ?? "");
    } else {
      router.push("/account?mode=sign-in");
      router.refresh();
    }
  }

  return (
    <>
      <h1 className={page.title}>Your library card is ready</h1>
      <p>Confirm that this email address is yours, and sign in.</p>
      <button
        type="button"
        className={buttons.primary}
        onClick={() => {
          void confirm();
        }}
      >
        Confirm my email
      </button>
      <div aria-live="polite">{error && <p className={fields.error}>{error}</p>}</div>
    </>
  );
}
