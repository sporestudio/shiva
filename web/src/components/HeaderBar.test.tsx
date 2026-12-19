import { render, screen } from "@testing-library/react";

import { AccountLink, HeaderBar } from "./HeaderBar";

describe("HeaderBar", () => {
  it("marks only the current page in the navigation", () => {
    render(<HeaderBar current="library" />);

    expect(screen.getByRole("link", { name: "My library" })).toHaveAttribute(
      "aria-current",
      "page",
    );
    expect(screen.getByRole("link", { name: "Search" })).not.toHaveAttribute("aria-current");
  });

  it("shows the slogan, except on the home page where it is the headline", () => {
    const { rerender } = render(<HeaderBar current="search" />);
    expect(screen.getByText("Be free to read")).toBeInTheDocument();

    rerender(<HeaderBar current="home" />);
    expect(screen.queryByText("Be free to read")).not.toBeInTheDocument();
  });

  it("replaces the Search link when the page has a search field", () => {
    render(<HeaderBar current="search" searchField={<input aria-label="Title or author" />} />);

    expect(screen.getByRole("textbox", { name: "Title or author" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Search" })).not.toBeInTheDocument();
  });

  it("offers to join, or the account to a signed-in reader", () => {
    const { rerender } = render(<HeaderBar />);
    expect(screen.getByRole("link", { name: "Join" })).toHaveAttribute("href", "/account");

    rerender(<HeaderBar accountLink={<AccountLink current signedIn />} />);
    expect(screen.getByRole("link", { name: "My account" })).toHaveAttribute(
      "aria-current",
      "page",
    );
    expect(screen.queryByRole("link", { name: "Join" })).not.toBeInTheDocument();
  });
});
