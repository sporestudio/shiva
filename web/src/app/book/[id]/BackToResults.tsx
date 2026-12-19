"use client";

import Link from "next/link";
import { useSyncExternalStore } from "react";

import buttons from "@/components/buttons.module.css";
import { lastSearch } from "@/lib/lastSearch";

const subscribe = () => () => undefined;

/** Returns to the search the reader came from, with its filters. */
export function BackToResults() {
  const href = useSyncExternalStore(subscribe, lastSearch, () => "/search");
  return (
    <Link href={href} className={buttons.text}>
      Back to results
    </Link>
  );
}
