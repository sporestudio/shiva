import { render, screen } from "@testing-library/react";

import { bookSummary } from "@/lib/testing";

import { BookRow } from "./BookRow";

describe("BookRow", () => {
  it("offers a free book with its formats", () => {
    render(<BookRow book={bookSummary({ languages: ["en", "fr"] })} />);

    expect(screen.getByText("Jane Austen, 1813. English, French")).toBeInTheDocument();
    expect(screen.getByText("Public domain. EPUB, PDF")).toBeInTheDocument();
    expect(
      screen.getByRole("link", { name: "Download free: Pride and Prejudice" }),
    ).toHaveAttribute("href", "/book/1");
  });

  it("does not call a licensed book public domain", () => {
    render(<BookRow book={bookSummary({ licence: "CC BY", formats: ["pdf"] })} />);

    expect(screen.getByText("CC BY. PDF")).toBeInTheDocument();
  });

  it.each([
    ["copyrighted", "In copyright: borrow, buy or get an alert"],
    ["unknown", "Rights not confirmed: borrow, buy or get an alert"],
  ] as const)("never offers a download when the rights are %s", (availability, text) => {
    render(<BookRow book={bookSummary({ availability, formats: [] })} />);

    expect(screen.getByText(text)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /See options/ })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /Download/ })).not.toBeInTheDocument();
  });
});
