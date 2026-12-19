import type { Metadata } from "next";
import { Suspense } from "react";

import page from "@/components/page.module.css";
import { getAccount } from "@/lib/api/account";
import { serverApi } from "@/lib/api/server";

import { LibraryCard } from "./LibraryCard";
import { MyAccount } from "./MyAccount";

export const metadata: Metadata = { title: "Your library card" };

interface Props {
  searchParams: Promise<{ mode?: string | string[] }>;
}

async function CurrentAccount({ searchParams }: Props) {
  const account = await getAccount();
  if (!account) {
    const { mode } = await searchParams;
    return <LibraryCard initialMode={mode === "sign-in" ? "sign-in" : "join"} />;
  }
  const api = await serverApi();
  const { data } = await api.GET("/api/books", { params: { query: {} } });
  return <MyAccount account={account} languages={data?.languages ?? []} />;
}

export default function AccountPage({ searchParams }: Props) {
  return (
    <Suspense fallback={<p className={page.loading}>Looking for your card…</p>}>
      <CurrentAccount searchParams={searchParams} />
    </Suspense>
  );
}
