import { connection } from "next/server";
import { Suspense } from "react";

import { getAccount } from "@/lib/api/account";

import type { HeaderProps } from "./HeaderBar";
import { AccountLink, HeaderBar } from "./HeaderBar";

async function ReaderLink({ current }: { current: boolean }) {
  // Outside the catch: while prerendering, this is where Next.js stops.
  await connection();
  const account = await getAccount().catch((error: unknown) => {
    // The page is still useful when the account cannot be read.
    console.error("The account is not available.", error);
    return null;
  });
  return <AccountLink current={current} signedIn={account !== null} />;
}

/** The header of every page. The account streams in, so it never delays the page. */
export function SiteHeader({ current, searchField }: Omit<HeaderProps, "accountLink">) {
  const isCurrent = current === "account";
  return (
    <HeaderBar
      current={current}
      searchField={searchField}
      accountLink={
        <Suspense fallback={<AccountLink current={isCurrent} />}>
          <ReaderLink current={isCurrent} />
        </Suspense>
      }
    />
  );
}
