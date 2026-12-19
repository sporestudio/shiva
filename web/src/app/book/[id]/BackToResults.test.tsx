import { render, screen } from "@testing-library/react";

import { rememberSearch } from "@/lib/lastSearch";

import { BackToResults } from "./BackToResults";

describe("BackToResults", () => {
  beforeEach(() => {
    sessionStorage.clear();
  });

  it("returns to the last search, with its filters", () => {
    rememberSearch("/search?q=austen&format=pdf");
    render(<BackToResults />);

    expect(screen.getByRole("link", { name: "Back to results" })).toHaveAttribute(
      "href",
      "/search?q=austen&format=pdf",
    );
  });

  it("opens the catalog for a reader who did not come from a search", () => {
    render(<BackToResults />);

    expect(screen.getByRole("link")).toHaveAttribute("href", "/search");
  });
});
