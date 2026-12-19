import { api } from "./api/client";
import type { components } from "./api/schema";

export type Report = components["schemas"]["ReportIn"];
export type ReportReason = Report["reason"];

/** What a report can be about, in the order of the form. */
export const REPORT_REASONS: readonly { value: ReportReason; label: string }[] = [
  { value: "copyright", label: "It should not be free" },
  { value: "wrong-details", label: "The details are wrong" },
  { value: "broken-file", label: "The file does not work" },
  { value: "other", label: "Something else" },
];

/** Why a report was not sent: the form has a mistake, there were too many, or anything else. */
export type ReportResult = "sent" | "invalid" | "too-many" | "failed";

/** Report a problem with a book. It needs no account. */
export async function sendReport(bookId: number, report: Report): Promise<ReportResult> {
  try {
    const { response } = await api.POST("/api/books/{book_id}/reports", {
      params: { path: { book_id: bookId } },
      body: report,
    });
    if (response.ok) {
      return "sent";
    }
    return response.status === 422 ? "invalid" : response.status === 429 ? "too-many" : "failed";
  } catch {
    return "failed";
  }
}
