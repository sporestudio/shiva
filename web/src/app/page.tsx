import { unstable_rethrow } from "next/navigation";
import { Suspense } from "react";

import { SiteHeader } from "@/components/SiteHeader";
import { serverApi } from "@/lib/api/server";

import { FeaturedBooks } from "./_home/FeaturedBooks";
import { RequestSlip } from "./_home/RequestSlip";
import { ThreeWays } from "./_home/ThreeWays";
import styles from "./page.module.css";

/** The list depends on the country of the visitor, so it streams in on its own. */
async function Featured() {
  const api = await serverApi();
  const { data } = await api.GET("/api/books/featured").catch((error: unknown) => {
    // Next.js stops a prerender with an error of its own, which is not for us.
    unstable_rethrow(error);
    // The rest of the page is useful without the list.
    console.error("Featured books are not available.", error);
    return { data: undefined };
  });
  return <FeaturedBooks books={data ?? []} />;
}

export default function Home() {
  return (
    <>
      <SiteHeader current="home" />
      <main>
        <div className={styles.shelves}>
          <div className={styles.slip}>
            <RequestSlip />
          </div>
        </div>
        <Suspense fallback={null}>
          <Featured />
        </Suspense>
        <ThreeWays />
      </main>
    </>
  );
}
