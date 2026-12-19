import { notFound } from "next/navigation";
import { cache } from "react";

import type { Book } from "../books";
import { serverApi } from "./server";

/**
 * One book, as the visitor sees it from their country. Shows the "not found"
 * page when it does not exist. Asked once per request, however many
 * components need it.
 */
export const getBook = cache(async (id: string): Promise<Book> => {
  if (!/^\d{1,18}$/.test(id)) {
    notFound();
  }
  const api = await serverApi();
  const { data, response } = await api.GET("/api/books/{book_id}", {
    params: { path: { book_id: Number(id) } },
  });
  if (response.status === 404) {
    notFound();
  }
  if (!data) {
    throw new Error(`The API answered ${response.status} for the book ${id}.`);
  }
  return data;
});
