import { render, screen } from "@testing-library/react";

import { bookDetails, bookEdition, bookSummary } from "@/lib/testing";

import { BookDetails } from "./BookDetails";

describe("BookDetails", () => {
  it("explains why a free book is free, and where it comes from", () => {
    const edition = bookEdition({
      licence: "CC BY 4.0",
      licence_url: "https://creativecommons.org/licenses/by/4.0/",
    });
    render(
      <BookDetails book={bookDetails({ editions: [edition] })} edition={edition} reader={null} />,
    );

    expect(
      screen.getByRole("heading", { level: 1, name: "Pride and Prejudice" }),
    ).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Download EPUB free" })).toBeInTheDocument();
    expect(screen.getByText("Jane Austen died in 1817.")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Project Gutenberg" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Report a problem" })).toHaveAttribute(
      "href",
      "/book/1/report",
    );
    expect(screen.getByRole("link", { name: "CC BY 4.0" })).toHaveAttribute(
      "href",
      "https://creativecommons.org/licenses/by/4.0/",
    );
  });

  it("shows the notice that the licence of the source asks for", () => {
    const { source } = bookEdition();
    const edition = bookEdition({ source: { ...source, notice: "For the use of anyone." } });
    render(
      <BookDetails book={bookDetails({ editions: [edition] })} edition={edition} reader={null} />,
    );

    expect(screen.getByText(/For the use of anyone\./)).toBeInTheDocument();
    expect(
      screen.getByRole("link", { name: "Read the terms of Project Gutenberg" }),
    ).toHaveAttribute("href", source.terms_url);
  });

  it.each([
    ["copyrighted", /This book is still in copyright/],
    ["unknown", /We have not confirmed that this book is free/],
    ["free", /We do not have a file of this book/],
  ] as const)("offers no download when the rights are %s and there is no file", (rights, text) => {
    const edition = bookEdition({ rights, files: [] });
    render(
      <BookDetails book={bookDetails({ editions: [edition] })} edition={edition} reader={null} />,
    );

    expect(screen.getByText(text)).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /Download/ })).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Find a library" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Find a bookshop" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Report a problem" })).toBeInTheDocument();
    expect(screen.queryByText(/Meanwhile/)).not.toBeInTheDocument();
  });

  it("suggests free books by the same author when there is no download", () => {
    const edition = bookEdition({ rights: "copyrighted", files: [] });
    const related = [bookSummary({ id: 2, title: "Emma" })];
    render(
      <BookDetails
        book={bookDetails({ editions: [edition], related })}
        edition={edition}
        reader={null}
      />,
    );

    expect(
      screen.getByRole("heading", { name: "Meanwhile, free books by Jane Austen" }),
    ).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Emma" })).toHaveAttribute("href", "/book/2");
  });

  it("lets the reader switch between editions, and marks the one on show", () => {
    const english = bookEdition();
    const french = bookEdition({ id: 11, language: "fr", year: 1822 });
    render(
      <BookDetails
        book={bookDetails({ editions: [english, french] })}
        edition={french}
        reader={null}
      />,
    );

    expect(screen.getByRole("link", { name: "French, 1822" })).toHaveAttribute(
      "aria-current",
      "true",
    );
    expect(screen.getByRole("link", { name: "English, 1813" })).toHaveAttribute(
      "href",
      "/book/1?edition=10",
    );
  });
});
