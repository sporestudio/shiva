import type { ComponentProps, ReactNode } from "react";
import { useId } from "react";

import fields from "./fields.module.css";

interface Props extends Omit<ComponentProps<"input">, "id" | "className"> {
  label: string;
  hint?: ReactNode;
  error?: string;
}

/** A labelled field, with its help and its error tied to it for screen readers. */
export function TextField({ label, hint, error, ...input }: Props) {
  const id = useId();
  return (
    <div>
      <label htmlFor={id} className={fields.label}>
        {label}
      </label>
      <input
        {...input}
        id={id}
        className={fields.input}
        aria-invalid={error ? true : undefined}
        aria-describedby={`${id}-error ${id}-hint`}
      />
      <div id={`${id}-error`} aria-live="polite">
        {error && <p className={fields.error}>{error}</p>}
      </div>
      <div id={`${id}-hint`}>{hint && <div className={fields.hint}>{hint}</div>}</div>
    </div>
  );
}
