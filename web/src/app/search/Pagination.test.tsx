import { render, screen } from "@testing-library/react";

import { Pagination } from "./Pagination";

describe("Pagination", () => {
  it("links to both sides and keeps the search", () => {
    render(<Pagination search={{ q: "Austen", format: "epub", page: 2 }} pages={3} />);

    expect(screen.getByRole("link", { name: "Previous" })).toHaveAttribute(
      "href",
      "/search?q=Austen&format=epub",
    );
    expect(screen.getByRole("link", { name: "Next" })).toHaveAttribute(
      "href",
      "/search?q=Austen&format=epub&page=3",
    );
  });

  it("is not there for a single page", () => {
    const { container } = render(<Pagination search={{ q: "", page: 1 }} pages={1} />);

    expect(container).toBeEmptyDOMElement();
  });
});
