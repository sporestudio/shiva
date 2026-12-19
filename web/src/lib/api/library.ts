import { redirect } from "next/navigation";

import type { Account } from "./account";
import { getAccount } from "./account";
import type { components } from "./schema";
import { serverApi } from "./server";

export type LibraryEntry = components["schemas"]["EntryOut"];
export type Shelf = components["schemas"]["Shelf"];

/** The signed-in reader in front of a book. */
export interface Reader {
  account: Account;
  /** Where they already have this book. */
  shelves: readonly Shelf[];
}

/** Every book of the reader. A visitor is sent to the account page. */
export async function getLibrary(): Promise<LibraryEntry[]> {
  if (!(await getAccount())) {
    redirect("/account");
  }
  const api = await serverApi();
  const { data } = await api.GET("/api/library");
  if (!data) {
    throw new Error("The library is not available.");
  }
  return data;
}

/** The reader in front of a book, or null for a visitor. */
export async function getReader(bookId: number): Promise<Reader | null> {
  const account = await getAccount();
  if (!account) {
    return null;
  }
  const api = await serverApi();
  const { data } = await api.GET("/api/library/books/{book_id}", {
    params: { path: { book_id: bookId } },
  });
  return { account, shelves: data?.shelves ?? [] };
}
