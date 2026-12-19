import Link from "next/link";

import { BookCover } from "@/components/BookCover";
import buttons from "@/components/buttons.module.css";
import page from "@/components/page.module.css";
import type { Reader } from "@/lib/api/library";
import type { Book, Edition } from "@/lib/books";
import { editionByline, joinNames, languageName } from "@/lib/books";

import styles from "./BookDetails.module.css";
import { DownloadCard } from "./DownloadCard";
import { RelatedBooks } from "./RelatedBooks";
import { WaysToGetIt } from "./WaysToGetIt";

/** Why there is no download. Only a confirmed copyright is called one. */
const NO_DOWNLOAD: Record<Edition["rights"], string> = {
  copyrighted: "This book is still in copyright, so we cannot offer a download.",
  unknown:
    "We have not confirmed that this book is free in your country, so we cannot offer a download.",
  free: "We do not have a file of this book to offer.",
};

function ReportLink({ bookId }: { bookId: number }) {
  return (
    <Link href={`/book/${bookId}/report`} className={buttons.text}>
      Report a problem
    </Link>
  );
}

interface Props {
  book: Book;
  /** The edition on show. A work with every edition hidden has none. */
  edition: Edition | undefined;
  /** Null for a visitor without an account. */
  reader: Reader | null;
}

/** The page of a book: a download when it is free here, and how to get it when it is not. */
export function BookDetails({ book, edition, reader }: Props) {
  const isFree = edition !== undefined && edition.files.length > 0;
  return (
    <article className={styles.layout}>
      <div className={styles.cover}>
        <BookCover
          bookId={book.id}
          title={book.title}
          author={joinNames(book.authors)}
          size="large"
        />
      </div>
      <div className={styles.details}>
        <h1 className={page.title}>{book.title}</h1>
        {edition && <p className={styles.byline}>{editionByline(book, edition)}</p>}
        {book.synopsis && <p className={styles.synopsis}>{book.synopsis}</p>}
        {book.editions.length > 1 && (
          <nav aria-label="Editions" className={styles.editions}>
            {book.editions.map((other) => (
              <Link
                key={other.id}
                href={`/book/${book.id}?edition=${other.id}`}
                scroll={false}
                aria-current={other.id === edition?.id ? "true" : undefined}
                className={buttons.toggle}
              >
                {[languageName(other.language), other.year].filter(Boolean).join(", ")}
              </Link>
            ))}
          </nav>
        )}
        {isFree ? (
          <>
            <DownloadCard
              key={edition.id}
              bookId={book.id}
              files={edition.files}
              sourceName={edition.source.name}
              reader={reader}
            />
            {edition.source.notice && (
              <p className={styles.notice}>
                {edition.source.notice}{" "}
                <a href={edition.source.terms_url}>Read the terms of {edition.source.name}</a>.
              </p>
            )}
            <div className={styles.notes}>
              <section>
                <h2 className={styles.noteTitle}>Why it is free</h2>
                <p>{edition.reason}</p>
              </section>
              <section>
                <h2 className={styles.noteTitle}>Where it comes from</h2>
                <p>
                  <a href={edition.source.url}>{edition.source.name}</a>.{" "}
                  {edition.licence && (
                    <>
                      Licence:{" "}
                      {edition.licence_url ? (
                        <a href={edition.licence_url} rel="license">
                          {edition.licence}
                        </a>
                      ) : (
                        edition.licence
                      )}
                      .
                    </>
                  )}
                </p>
                <ReportLink bookId={book.id} />
              </section>
            </div>
          </>
        ) : (
          <>
            <p className={styles.synopsis}>
              {NO_DOWNLOAD[edition?.rights ?? "unknown"]} Here is how you can get it.
            </p>
            <WaysToGetIt book={book} reader={reader} />
            <RelatedBooks book={book} />
            <p className={styles.report}>
              <ReportLink bookId={book.id} />
            </p>
          </>
        )}
      </div>
    </article>
  );
}
