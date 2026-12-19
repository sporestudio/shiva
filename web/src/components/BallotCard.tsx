import type { ReactNode } from "react";

import styles from "./BallotCard.module.css";
import { Logo } from "./Logo";

const CORNER = "M4 56V18C4 10 10 4 18 4h38M12 56V30c0-10 8-18 18-18h26";
const CORNERS = ["topLeft", "topRight", "bottomLeft", "bottomRight"] as const;

interface Props {
  children: ReactNode;
  /** With a seal over the bottom right corner, on the home page. */
  sealed?: boolean;
}

/** A paper card with an inner frame and ornaments, in front of the bookshelf. */
export function BallotCard({ children, sealed = false }: Props) {
  return (
    <div className={styles.card}>
      <div aria-hidden="true" className={styles.frame} />
      {CORNERS.filter((corner) => !sealed || corner !== "bottomRight").map((corner) => (
        <svg
          key={corner}
          aria-hidden="true"
          viewBox="0 0 60 60"
          className={`${styles.corner} ${styles[corner]}`}
        >
          <path d={CORNER} />
        </svg>
      ))}
      <div className={styles.content}>{children}</div>
      {sealed && (
        <div className={styles.seal}>
          <Logo tone="light" height={84} />
        </div>
      )}
    </div>
  );
}
