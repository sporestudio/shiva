import Link from "next/link";
import type { ReactNode } from "react";

import { Logo } from "./Logo";
import styles from "./SiteHeader.module.css";

type Section = "home" | "search" | "library" | "account";

interface Props {
  /** The section the page belongs to, marked in the navigation. */
  current?: Section;
  /** Replaces the Search link, on the results page. */
  searchField?: ReactNode;
}

/** The dark band at the top of every page. */
export function SiteHeader({ current, searchField }: Props) {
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
          <Link
            href="/account"
            className={styles.link}
            aria-current={current === "account" ? "page" : undefined}
          >
            Join
          </Link>
        </nav>
      </div>
    </header>
  );
}
