import type { FileFormat } from "./books";
import { FORMATS } from "./books";

export type Availability = "free" | "copyrighted";

/** A search with its filters. Missing means any. */
export interface Search {
  q: string;
  availability?: Availability;
  format?: FileFormat;
  language?: string;
  page: number;
}

export type RawSearchParams = Record<string, string | string[] | undefined>;

const MAX_QUERY = 200;
const MAX_PAGE = 10_000;

/** Read a search from the address. Anything that is not valid is left out. */
export function parseSearch(raw: RawSearchParams): Search {
  const first = (name: string) => [raw[name]].flat()[0] ?? "";
  const availability = first("availability");
  const language = first("language");
  const page = Number(first("page"));
  return {
    q: first("q").trim().slice(0, MAX_QUERY),
    availability:
      availability === "free" || availability === "copyrighted" ? availability : undefined,
    format: FORMATS.find(({ value }) => value === first("format"))?.value,
    language: /^[a-z]{2,3}$/.test(language) ? language : undefined,
    page: Number.isInteger(page) && page >= 1 && page <= MAX_PAGE ? page : 1,
  };
}

/** The address of a search, without the parts that have their default value. */
export function searchHref({ q, availability, format, language, page }: Search): string {
  const params = new URLSearchParams();
  if (q) params.set("q", q);
  if (availability) params.set("availability", availability);
  if (format) params.set("format", format);
  if (language) params.set("language", language);
  if (page > 1) params.set("page", page.toString());
  const query = params.toString();
  return query ? `/search?${query}` : "/search";
}

export function hasFilters({ availability, format, language }: Search): boolean {
  return Boolean(availability ?? format ?? language);
}
