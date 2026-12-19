import { render, screen } from "@testing-library/react";

import { bookSummary } from "@/lib/testing";

import { FeaturedBooks } from "./FeaturedBooks";

describe("FeaturedBooks", () => {
  it("links every book to its page, with the title in the name of the link", () => {
    render(<FeaturedBooks books={[bookSummary({ id: 7, title: "Dracula" })]} />);

    expect(screen.getByRole("link", { name: "Download free: Dracula" })).toHaveAttribute(
      "href",
      "/book/7",
    );
  });

  it("leaves no empty section where nothing is free", () => {
    const { container } = render(<FeaturedBooks books={[]} />);

    expect(container).toBeEmptyDOMElement();
  });
});
