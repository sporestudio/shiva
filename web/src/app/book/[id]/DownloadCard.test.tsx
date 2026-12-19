import { fireEvent, render, screen } from "@testing-library/react";

import type { Reader } from "@/lib/api/library";
import { keepBook, removeBook } from "@/lib/shelves";
import { bookEdition } from "@/lib/testing";

import { DownloadCard } from "./DownloadCard";

vi.mock("@/lib/shelves", () => ({
  keepBook: vi.fn(),
  removeBook: vi.fn(),
  NOT_SAVED: "Not saved.",
}));

const { files } = bookEdition();

const reader: Reader = {
  account: {
    email: "ana@example.org",
    preferred_format: "azw3",
    book_language: "",
    email_alerts: true,
  },
  shelves: [],
};

describe("DownloadCard", () => {
  it("offers the first format and says where the file comes from", () => {
    render(<DownloadCard bookId={1} files={files} sourceName="Project Gutenberg" reader={null} />);

    expect(screen.getByRole("button", { name: /EPUB/ })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("link", { name: "Download EPUB free" })).toHaveAttribute(
      "href",
      "/api/files/100",
    );
    expect(screen.getByText("File from Project Gutenberg.")).toBeInTheDocument();
  });

  it("changes the download with the format, and tells a conversion apart", () => {
    render(<DownloadCard bookId={1} files={files} sourceName="Project Gutenberg" reader={null} />);

    fireEvent.click(screen.getByRole("button", { name: /AZW3/ }));

    expect(screen.getByRole("link", { name: "Download AZW3 free" })).toHaveAttribute(
      "href",
      "/api/files/101",
    );
    expect(screen.getByText("Converted from the Project Gutenberg EPUB.")).toBeInTheDocument();
  });

  it("confirms that the download has started", () => {
    render(<DownloadCard bookId={1} files={files} sourceName="Project Gutenberg" reader={null} />);
    expect(screen.queryByText(/Your download has started/)).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("link", { name: "Download EPUB free" }));

    expect(screen.getByText("Your download has started.")).toBeInTheDocument();
  });

  it("takes a visitor who wants to save the book to join", () => {
    render(<DownloadCard bookId={1} files={files} sourceName="X" reader={null} />);

    expect(screen.getByRole("link", { name: "Save for later" })).toHaveAttribute(
      "href",
      "/account",
    );
  });

  it("starts with the preferred format, and points to the library after a download", () => {
    render(<DownloadCard bookId={1} files={files} sourceName="X" reader={reader} />);

    fireEvent.click(screen.getByRole("link", { name: "Download AZW3 free" }));

    expect(screen.getByText(/the book is in your library/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "See my library" })).toHaveAttribute(
      "href",
      "/library",
    );
  });

  it("saves the book for later and takes it back", async () => {
    vi.mocked(keepBook).mockResolvedValue(true);
    vi.mocked(removeBook).mockResolvedValue(true);
    render(<DownloadCard bookId={1} files={files} sourceName="X" reader={reader} />);

    fireEvent.click(screen.getByRole("button", { name: "Save for later", pressed: false }));
    fireEvent.click(await screen.findByRole("button", { name: "Saved", pressed: true }));

    expect(await screen.findByRole("button", { name: "Save for later" })).toBeInTheDocument();
    expect(keepBook).toHaveBeenCalledWith(1, "to_read");
    expect(removeBook).toHaveBeenCalledWith(1, "to_read");
  });

  it("does not claim a book that was not saved", async () => {
    vi.mocked(keepBook).mockResolvedValue(false);
    render(<DownloadCard bookId={1} files={files} sourceName="X" reader={reader} />);

    fireEvent.click(screen.getByRole("button", { name: "Save for later" }));

    expect(await screen.findByText("Not saved.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Save for later" })).toBeInTheDocument();
  });
});
