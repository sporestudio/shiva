import { render, screen, within } from "@testing-library/react";

import { RequestSlip } from "./RequestSlip";

describe("RequestSlip", () => {
  it("shows the slogan as the main heading", () => {
    render(<RequestSlip />);

    expect(screen.getByRole("heading", { level: 1, name: "Be free to read" })).toBeInTheDocument();
  });

  it("asks the results page for a title and a format", () => {
    render(<RequestSlip />);

    const form = screen.getByRole("search");
    expect(form).toHaveAttribute("action", "/search");
    expect(within(form).getByRole("searchbox", { name: "Title or author" })).toHaveAttribute(
      "name",
      "q",
    );
    const formats = within(form).getByRole("combobox", { name: "Format" });
    expect(
      within(formats)
        .getAllByRole("option")
        .map((option) => option.textContent),
    ).toEqual(["Any", "EPUB", "PDF", "MOBI", "AZW3"]);
    expect(within(form).getByRole("button", { name: "Find the book" })).toBeInTheDocument();
  });
});
