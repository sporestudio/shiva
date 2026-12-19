import Link from "next/link";
import type { ReactNode } from "react";

import { Logo } from "./Logo";
import styles from "./HeaderBar.module.css";

export type Section = "home" | "search" | "library" | "account";

export interface HeaderProps {
  /** The section the page belongs to, marked in the navigation. */
  current?: Section;
  /** Replaces the Search link, on the results page. */
  searchField?: ReactNode;
  /** Replaces the Join link, for a signed-in reader. */
  accountLink?: ReactNode;
}

/** The link to the account: "Join" for a visitor, "My account" for a reader. */
export function AccountLink({
  current,
  signedIn = false,
}: {
  current: boolean;
  signedIn?: boolean;
}) {
  return (
    <Link href="/account" className={styles.link} aria-current={current ? "page" : undefined}>
      {signedIn ? "My account" : "Join"}
    </Link>
  );
}

/**
 * The dark band at the top of every page, for anybody. Pages use
 * `SiteHeader`, which knows whether the reader is signed in.
 */
export function HeaderBar({ current, searchField, accountLink }: HeaderProps) {
  return (
    <header className={styles.header}>
      <div className={styles.inner}>
        <Link href="/" className={styles.brand}>
          <Logo tone="light" height={56} />
          <span>
            <span lang="es" className={styles.name}>
              La planta de Shiva
            </span>
            {/* On the home page the slogan is already the headline. */}
            {current !== "home" && <span className={styles.slogan}>Be free to read</span>}
          </span>
        </Link>
        {searchField}
        <nav aria-label="Main" className={styles.nav}>
          {!searchField && (
            <Link
              href="/search"
              className={styles.link}
              aria-current={current === "search" ? "page" : undefined}
            >
              Search
            </Link>
          )}
          <Link
            href="/library"
            className={styles.link}
            aria-current={current === "library" ? "page" : undefined}
          >
            My library
          </Link>
          {accountLink ?? <AccountLink current={current === "account"} />}
        </nav>
      </div>
    </header>
  );
}
