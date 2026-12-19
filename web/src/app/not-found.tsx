import type { Metadata } from "next";
import Link from "next/link";

import buttons from "@/components/buttons.module.css";
import { EmptyState } from "@/components/EmptyState";
import page from "@/components/page.module.css";
import { SiteHeader } from "@/components/SiteHeader";

export const metadata: Metadata = { title: "Page not found" };

export default function NotFound() {
  return (
    <>
      <SiteHeader />
      <main className={page.main}>
        <EmptyState as="h1" title="This page is not on our shelves">
          <p>The link may be old, or the book may no longer be available.</p>
          <Link href="/search" className={buttons.primary}>
            Find books
          </Link>
        </EmptyState>
      </main>
    </>
  );
}
