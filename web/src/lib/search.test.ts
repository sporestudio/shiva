import { hasFilters, parseSearch, searchHref } from "./search";

describe("parseSearch", () => {
  it("reads every filter", () => {
    expect(
      parseSearch({
        q: " Austen ",
        availability: "free",
        format: "pdf",
        language: "fr",
        page: "2",
      }),
    ).toEqual({ q: "Austen", availability: "free", format: "pdf", language: "fr", page: 2 });
  });

  it.each([
    [{}],
    [{ availability: "unknown", format: "exe", language: "English", page: "0" }],
    [{ format: "", page: "1.5" }],
    [{ page: "99999999" }],
  ])("leaves out what is not valid: %o", (raw) => {
    expect(parseSearch(raw)).toEqual({ q: "", page: 1 });
  });

  it("takes the first value of a repeated parameter", () => {
    expect(parseSearch({ q: ["Emma", "Persuasion"] }).q).toBe("Emma");
  });
});

describe("searchHref", () => {
  it("is the inverse of parseSearch, without defaults", () => {
    expect(searchHref({ q: "jane eyre", format: "epub", page: 3 })).toBe(
      "/search?q=jane+eyre&format=epub&page=3",
    );
    expect(searchHref({ q: "", page: 1 })).toBe("/search");
  });
});

describe("hasFilters", () => {
  it("does not count the query or the page", () => {
    expect(hasFilters({ q: "Emma", page: 2 })).toBe(false);
    expect(hasFilters({ q: "", language: "fr", page: 1 })).toBe(true);
  });
});
