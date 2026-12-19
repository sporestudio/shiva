import {
  authorAndYear,
  chooseEdition,
  editionByline,
  editionLabel,
  joinNames,
  languageName,
} from "./books";
import { bookDetails, bookEdition } from "./testing";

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

describe("editionByline", () => {
  it("names the language of the edition", () => {
    expect(editionByline(bookDetails(), bookEdition())).toBe("Jane Austen, 1813. In English");
  });

  it("credits a translation, with the title it has there", () => {
    const edition = bookEdition({
      language: "fr",
      title: "Orgueil et Préjugés",
      contributors: [{ name: "Valentine Leconte", role: "translator" }],
    });

    expect(editionByline(bookDetails(), edition)).toBe(
      "Jane Austen, 1813. In French, as “Orgueil et Préjugés”. Translated by Valentine Leconte",
    );
  });
});

describe("editionLabel", () => {
  it("numbers only the editions that would read the same", () => {
    const editions = [
      bookEdition({ id: 1, year: null }),
      bookEdition({ id: 2, year: 1822 }),
      bookEdition({ id: 3, year: null }),
    ];

    expect(editions.map((edition) => editionLabel(edition, editions))).toEqual([
      "English, edition 1",
      "English, 1822",
      "English, edition 2",
    ]);
  });
});

describe("chooseEdition", () => {
  const locked = bookEdition({ id: 10, files: [] });
  const free = bookEdition({ id: 11 });
  const book = bookDetails({ editions: [locked, free] });

  it("follows the choice of the reader", () => {
    expect(chooseEdition(book, { id: "10", language: "fr" })).toBe(locked);
  });

  it("prefers an edition that can be downloaded", () => {
    expect(chooseEdition(book)).toBe(free);
    expect(chooseEdition(book, { id: "999" })).toBe(free);
  });

  it("prefers the language of the reader among the free ones", () => {
    const french = bookEdition({ id: 12, language: "fr" });
    const lockedSpanish = bookEdition({ id: 13, language: "es", files: [] });
    const editions = [free, french, lockedSpanish];

    expect(chooseEdition(bookDetails({ editions }), { language: "fr" })).toBe(french);
    expect(chooseEdition(bookDetails({ editions }), { language: "es" })).toBe(free);
  });

  it("shows an edition without files when there is nothing else", () => {
    expect(chooseEdition(bookDetails({ editions: [locked] }))).toBe(locked);
    expect(chooseEdition(bookDetails({ editions: [] }))).toBeUndefined();
  });
});
