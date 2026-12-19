import type { Metadata } from "next";
import { Suspense } from "react";

import page from "@/components/page.module.css";
import { SiteHeader } from "@/components/SiteHeader";
import { getBook } from "@/lib/api/books";
import { getReader } from "@/lib/api/library";
import { chooseEdition, joinNames } from "@/lib/books";

import { BackToResults } from "./BackToResults";
import { BookDetails } from "./BookDetails";
import styles from "./page.module.css";

interface Props {
  params: Promise<{ id: string }>;
  searchParams: Promise<{ edition?: string | string[] }>;
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const book = await getBook((await params).id);
  const title = [book.title, joinNames(book.authors)].filter(Boolean).join(", by ");
  return { title, description: book.synopsis || `${title}.` };
}

async function CurrentBook({ params, searchParams }: Props) {
  const [{ id }, { edition }] = await Promise.all([params, searchParams]);
  const book = await getBook(id);
  const reader = await getReader(book.id);
  const language = reader?.account.book_language;
  return (
    <BookDetails
      book={book}
      edition={chooseEdition(book, { id: edition?.toString(), language })}
      reader={reader}
    />
  );
}

export default function BookPage({ params, searchParams }: Props) {
  return (
    <>
      <SiteHeader />
      <main className={`${page.main} ${styles.main}`}>
        <BackToResults />
        <Suspense fallback={<p className={page.loading}>Fetching the book…</p>}>
          <CurrentBook params={params} searchParams={searchParams} />
        </Suspense>
      </main>
    </>
  );
}
