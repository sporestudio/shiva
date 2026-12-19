import { api } from "./api/client";
import type { Shelf } from "./api/library";

/** Keep a book for later or ask for an alert. Says whether it worked. */
export async function keepBook(bookId: number, shelf: "to_read" | "alert"): Promise<boolean> {
  try {
    const { response } = await api.PUT("/api/library/books/{book_id}/{shelf}", {
      params: { path: { book_id: bookId, shelf } },
    });
    return response.ok;
  } catch {
    return false;
  }
}

/** Remove a book from a shelf. Says whether it worked. */
export async function removeBook(bookId: number, shelf: Shelf): Promise<boolean> {
  try {
    const { response } = await api.DELETE("/api/library/books/{book_id}/{shelf}", {
      params: { path: { book_id: bookId, shelf } },
    });
    return response.ok;
  } catch {
    return false;
  }
}

/** The text for a change that could not be saved. */
export const NOT_SAVED = "We could not save that. Please try again in a moment.";
