import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";

import buttons from "@/components/buttons.module.css";
import { EmptyState } from "@/components/EmptyState";
import page from "@/components/page.module.css";
import { SiteHeader } from "@/components/SiteHeader";
import { serverApi } from "@/lib/api/server";
import type { RawSearchParams } from "@/lib/search";
import { hasFilters, parseSearch, searchHref } from "@/lib/search";

import { BookRow } from "./BookRow";
import { Filters } from "./Filters";
import { Pagination } from "./Pagination";
import styles from "./page.module.css";
import { SearchField } from "./SearchField";

interface Props {
  searchParams: Promise<RawSearchParams>;
}

export async function generateMetadata({ searchParams }: Props): Promise<Metadata> {
  const { q } = parseSearch(await searchParams);
  return { title: q ? `Results for “${q}”` : "All books" };
}

async function CurrentSearch({ searchParams }: Props) {
  return <SearchField search={parseSearch(await searchParams)} />;
}

function summary(total: number, free: number): string {
  if (total === 0) {
    return "No results";
  }
  return `${total} ${total === 1 ? "book" : "books"}, ${free} free to download`;
}

async function Results({ searchParams }: Props) {
  const search = parseSearch(await searchParams);
  const api = await serverApi();
  const { data } = await api.GET("/api/books", { params: { query: search } });
  if (!data) {
    throw new Error("The search failed.");
  }
  return (
    <div className={styles.layout}>
      <Filters search={search} languages={data.languages} />
      <section aria-labelledby="results" className={styles.results}>
        <h1 id="results" className={styles.title}>
          {search.q ? `Results for “${search.q}”` : "All books"}
        </h1>
        <p aria-live="polite" className={styles.summary}>
          {summary(data.total, data.free_total)}
        </p>
        {data.items.map((book) => (
          <BookRow key={book.id} book={book} />
        ))}
        {data.total === 0 && (
          <EmptyState title="We could not find that book">
            <p>
              Check the title, try the author alone or clear a filter. Your public library may also
              have it.
            </p>
            {hasFilters(search) && (
              <Link href={searchHref({ q: search.q, page: 1 })} className={buttons.primary}>
                Clear filters
              </Link>
            )}
          </EmptyState>
        )}
        <Pagination search={search} pages={data.pages} />
      </section>
    </div>
  );
}

export default function SearchPage({ searchParams }: Props) {
  return (
    <>
      <SiteHeader
        current="search"
        searchField={
          <Suspense fallback={<SearchField search={{ q: "", page: 1 }} />}>
            <CurrentSearch searchParams={searchParams} />
          </Suspense>
        }
      />
      <main className={page.main}>
        <Suspense fallback={<p className={page.loading}>Looking through the shelves…</p>}>
          <Results searchParams={searchParams} />
        </Suspense>
      </main>
    </>
  );
}
