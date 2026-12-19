import { fireEvent, render, screen } from "@testing-library/react";

import type { Search } from "@/lib/search";

import { Filters } from "./Filters";

const push = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }) }));

const AUSTEN: Search = { q: "Austen", page: 3 };

function show(search: Search, languages = ["en", "fr"]) {
  render(<Filters search={search} languages={languages} />);
}

describe("Filters", () => {
  beforeEach(() => {
    push.mockClear();
  });

  it("keeps the query and goes back to the first page", () => {
    show(AUSTEN);

    fireEvent.click(screen.getByRole("button", { name: "Free only" }));

    expect(push).toHaveBeenCalledWith("/search?q=Austen&availability=free", { scroll: false });
  });

  it("marks the active filters, and a second click clears the format", () => {
    show({ ...AUSTEN, format: "pdf" });
    const pdf = screen.getByRole("button", { name: "PDF" });
    expect(pdf).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("button", { name: "EPUB" })).toHaveAttribute("aria-pressed", "false");

    fireEvent.click(pdf);

    expect(push).toHaveBeenCalledWith("/search?q=Austen", { scroll: false });
  });

  it("names the languages, and keeps the chosen one even without results", () => {
    show({ ...AUSTEN, language: "it" });

    const select = screen.getByRole("combobox", { name: "Language" });
    expect(select).toHaveDisplayValue("Italian");

    fireEvent.change(select, { target: { value: "fr" } });
    expect(push).toHaveBeenCalledWith("/search?q=Austen&language=fr", { scroll: false });
  });

  it("clears every filter at once", () => {
    show({ ...AUSTEN, availability: "free", format: "epub", language: "fr" });

    fireEvent.click(screen.getByRole("button", { name: "Clear filters" }));

    expect(push).toHaveBeenCalledWith("/search?q=Austen", { scroll: false });
  });
});
