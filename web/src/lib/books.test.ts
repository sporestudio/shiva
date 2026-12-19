import { authorAndYear, joinNames, languageName } from "./books";

describe("authorAndYear", () => {
  it.each([
    [{ authors: ["Jane Austen"], first_published: 1813 }, "Jane Austen, 1813"],
    [{ authors: ["Jane Austen"], first_published: null }, "Jane Austen"],
    [{ authors: [], first_published: 1813 }, "1813"],
    [{ authors: [], first_published: null }, ""],
  ])("joins only the parts that are known", (book, expected) => {
    expect(authorAndYear(book)).toBe(expected);
  });
});

describe("joinNames", () => {
  it("reads as a sentence", () => {
    expect(joinNames(["Ana", "Luis"])).toBe("Ana and Luis");
  });
});

describe("languageName", () => {
  it("names a language, and keeps a code that has no name", () => {
    expect(languageName("fr")).toBe("French");
    expect(languageName("qaa")).toBe("qaa");
  });
});
