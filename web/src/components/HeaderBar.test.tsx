import { render, screen } from "@testing-library/react";

import { SiteHeader } from "./SiteHeader";

describe("SiteHeader", () => {
  it("marks only the current page in the navigation", () => {
    render(<SiteHeader current="library" />);

    expect(screen.getByRole("link", { name: "My library" })).toHaveAttribute(
      "aria-current",
      "page",
    );
    expect(screen.getByRole("link", { name: "Search" })).not.toHaveAttribute("aria-current");
  });

  it("shows the slogan, except on the home page where it is the headline", () => {
    const { rerender } = render(<SiteHeader current="search" />);
    expect(screen.getByText("Be free to read")).toBeInTheDocument();

    rerender(<SiteHeader current="home" />);
    expect(screen.queryByText("Be free to read")).not.toBeInTheDocument();
  });

  it("replaces the Search link when the page has a search field", () => {
    render(<SiteHeader current="search" searchField={<input aria-label="Title or author" />} />);

    expect(screen.getByRole("textbox", { name: "Title or author" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Search" })).not.toBeInTheDocument();
  });
});
