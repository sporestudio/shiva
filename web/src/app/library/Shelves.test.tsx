import { fireEvent, render, screen } from "@testing-library/react";

import type { LibraryEntry } from "@/lib/api/library";
import { removeBook } from "@/lib/shelves";
import { bookSummary } from "@/lib/testing";

import { Shelves } from "./Shelves";

vi.mock("@/lib/shelves", () => ({ removeBook: vi.fn(), NOT_SAVED: "Not saved." }));

const changed_at = "2026-12-17T23:30:00Z";
const entries: LibraryEntry[] = [
  { shelf: "downloaded", format: "epub", changed_at, book: bookSummary({ id: 1 }) },
  {
    shelf: "downloaded",
    format: "pdf",
    changed_at,
    book: bookSummary({ id: 2, title: "Jane Eyre", authors: ["Charlotte Brontë"] }),
  },
  {
    shelf: "to_read",
    format: null,
    changed_at,
    book: bookSummary({ id: 3, title: "Emma", formats: ["epub", "pdf"] }),
  },
  {
    shelf: "alert",
    format: null,
    changed_at,
    book: bookSummary({ id: 4, title: "A Life", availability: "copyrighted", formats: [] }),
  },
];

const titles = () => screen.queryAllByRole("heading", { level: 2 }).map((h) => h.textContent);

describe("Shelves", () => {
  it("opens the downloads, with their format and date", () => {
    render(<Shelves entries={entries} />);

    expect(titles()).toEqual(["Pride and Prejudice", "Jane Eyre"]);
    expect(screen.getByText("EPUB, 17 December")).toBeInTheDocument();
    expect(
      screen.getByRole("link", { name: "Download again: Pride and Prejudice" }),
    ).toHaveAttribute("href", "/book/1");
  });

  it("changes the shelf, and says what is free today", () => {
    render(<Shelves entries={entries} />);

    fireEvent.click(screen.getByRole("button", { name: "To read (1)" }));
    expect(titles()).toEqual(["Emma"]);
    expect(screen.getByText("Free in EPUB and PDF")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Alerts (1)" }));
    expect(screen.getByText("In copyright")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "See options: A Life" })).toBeInTheDocument();
  });

  it("searches the shelf by author, without accents", () => {
    render(<Shelves entries={entries} />);
    const search = screen.getByRole("searchbox", { name: "Search my library" });

    fireEvent.change(search, { target: { value: "bronte" } });
    expect(titles()).toEqual(["Jane Eyre"]);

    fireEvent.change(search, { target: { value: "cervantes" } });
    expect(titles()).toEqual(["We could not find that book"]);
  });

  it("removes a book and updates the count", async () => {
    vi.mocked(removeBook).mockResolvedValue(true);
    render(<Shelves entries={entries} />);

    fireEvent.click(screen.getByRole("button", { name: "To read (1)" }));
    fireEvent.click(screen.getByRole("button", { name: "Remove Emma" }));

    expect(await screen.findByRole("button", { name: "To read (0)" })).toBeInTheDocument();
    expect(titles()).toEqual(["This shelf is empty"]);
    expect(removeBook).toHaveBeenCalledWith(3, "to_read");
  });

  it("puts a book back when it could not be removed", async () => {
    vi.mocked(removeBook).mockResolvedValue(false);
    render(<Shelves entries={entries} />);

    fireEvent.click(screen.getByRole("button", { name: "Remove Jane Eyre" }));

    expect(await screen.findByText("Not saved.")).toBeInTheDocument();
    expect(titles()).toContain("Jane Eyre");
  });
});
