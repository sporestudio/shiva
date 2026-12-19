import type { ReactNode } from "react";

import styles from "./EmptyState.module.css";
import { Logo } from "./Logo";

interface Props {
  title: string;
  children: ReactNode;
  /** Set it when the message is the whole page. */
  as?: "h1" | "h2";
}

/** A card that explains why there is nothing to show, and what to do next. */
export function EmptyState({ title, children, as: Heading = "h2" }: Props) {
  return (
    <div className={styles.card}>
      <Logo tone="dark" height={64} />
      <Heading className={styles.title}>{title}</Heading>
      {children}
    </div>
  );
}
