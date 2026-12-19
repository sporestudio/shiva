import Link from "next/link";

import type { Search } from "@/lib/search";
import { searchHref } from "@/lib/search";

import styles from "./Pagination.module.css";

/** Links to the pages around the current one. Nothing for a single page. */
export function Pagination({ search, pages }: { search: Search; pages: number }) {
  if (pages <= 1) {
    return null;
  }
  return (
    <nav aria-label="Pages of results" className={styles.nav}>
      {search.page > 1 && (
        <Link href={searchHref({ ...search, page: search.page - 1 })} className={styles.link}>
          Previous
        </Link>
      )}
      <span className={styles.position}>
        Page {search.page} of {pages}
      </span>
      {search.page < pages && (
        <Link href={searchHref({ ...search, page: search.page + 1 })} className={styles.link}>
          Next
        </Link>
      )}
    </nav>
  );
}
