import type { ReactNode } from "react";

import { BallotCard } from "@/components/BallotCard";
import { SiteHeader } from "@/components/SiteHeader";

import styles from "./layout.module.css";

/** Every account page is a card in front of the bookshelf. */
export default function AccountLayout({ children }: Readonly<{ children: ReactNode }>) {
  return (
    <>
      <SiteHeader current="account" />
      <main className={styles.shelves}>
        <div className={styles.card}>
          <BallotCard>
            <div className={styles.content}>{children}</div>
          </BallotCard>
        </div>
      </main>
    </>
  );
}
