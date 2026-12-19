import type { Metadata } from "next";
import { Suspense } from "react";

import page from "@/components/page.module.css";
import { SiteHeader } from "@/components/SiteHeader";
import { getBook } from "@/lib/api/books";
import { joinNames } from "@/lib/books";

import styles from "./page.module.css";
import { ReportForm } from "./ReportForm";

interface Props {
  params: Promise<{ id: string }>;
}

// One form per book would only repeat itself in a search engine.
export const metadata: Metadata = { title: "Report a problem", robots: { index: false } };

async function CurrentForm({ params }: Props) {
  const book = await getBook((await params).id);
  return (
    <>
      <p className={styles.book}>
        <cite>{book.title}</cite>
        {book.authors.length > 0 && `, by ${joinNames(book.authors)}`}
      </p>
      <ReportForm bookId={book.id} />
    </>
  );
}

export default function ReportPage({ params }: Props) {
  return (
    <>
      <SiteHeader />
      <main className={page.main}>
        <div className={styles.column}>
          <h1 className={page.title}>Report a problem</h1>
          <Suspense fallback={<p className={page.loading}>Fetching the book…</p>}>
            <CurrentForm params={params} />
          </Suspense>
        </div>
      </main>
    </>
  );
}
