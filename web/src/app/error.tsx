"use client";

import { useEffect } from "react";

import buttons from "@/components/buttons.module.css";
import { EmptyState } from "@/components/EmptyState";
import page from "@/components/page.module.css";
import { HeaderBar } from "@/components/HeaderBar";

export default function ErrorPage({ error, retry }: { error: unknown; retry: () => void }) {
  useEffect(() => {
    console.error(error);
  }, [error]);

  return (
    <>
      <HeaderBar />
      <main className={page.main}>
        <EmptyState as="h1" title="Something went wrong">
          <p>We could not reach the library. Please try again in a moment.</p>
          <button type="button" className={buttons.primary} onClick={retry}>
            Try again
          </button>
        </EmptyState>
      </main>
    </>
  );
}
