import type { Metadata } from "next";
import { Suspense } from "react";

import page from "@/components/page.module.css";
import { SiteHeader } from "@/components/SiteHeader";
import { getLibrary } from "@/lib/api/library";

import styles from "./page.module.css";
import { Shelves } from "./Shelves";

export const metadata: Metadata = { title: "My library" };

async function MyShelves() {
  return <Shelves entries={await getLibrary()} />;
}

export default function LibraryPage() {
  return (
    <>
      <SiteHeader current="library" />
      <main className={page.main}>
        <h1 className={page.title}>My library</h1>
        <p className={styles.lead}>
          Your files are on your device. We keep the list here so you can download them again at any
          time.
        </p>
        <Suspense fallback={<p className={page.loading}>Fetching your books…</p>}>
          <MyShelves />
        </Suspense>
      </main>
    </>
  );
}
