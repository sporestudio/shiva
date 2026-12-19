"use client";

import { useRouter } from "next/navigation";
import { useEffect, useId } from "react";

import buttons from "@/components/buttons.module.css";
import fields from "@/components/fields.module.css";
import { FORMATS, languageName } from "@/lib/books";
import { rememberSearch } from "@/lib/lastSearch";
import type { Availability, Search } from "@/lib/search";
import { hasFilters, searchHref } from "@/lib/search";

import styles from "./Filters.module.css";

const AVAILABILITY: readonly { value: Availability | undefined; label: string }[] = [
  { value: undefined, label: "All" },
  { value: "free", label: "Free only" },
  { value: "copyrighted", label: "In copyright" },
];

interface Props {
  search: Search;
  /** The languages of the books that match the query. */
  languages: readonly string[];
}

/** Narrows the results. Every choice goes to the address, so it can be shared. */
export function Filters({ search, languages }: Props) {
  const router = useRouter();
  const id = useId();
  const href = searchHref(search);

  useEffect(() => {
    rememberSearch(href);
  }, [href]);

  function apply(changes: Partial<Search>) {
    router.push(searchHref({ ...search, ...changes, page: 1 }), { scroll: false });
  }

  const choices =
    search.language && !languages.includes(search.language)
      ? [...languages, search.language]
      : languages;

  return (
    <aside aria-label="Filters" className={styles.filters}>
      <div role="group" aria-labelledby={`${id}-availability`}>
        <h2 id={`${id}-availability`} className={styles.heading}>
          Availability
        </h2>
        <div className={styles.options}>
          {AVAILABILITY.map(({ value, label }) => (
            <button
              key={label}
              type="button"
              aria-pressed={search.availability === value}
              className={buttons.toggle}
              onClick={() => {
                apply({ availability: value });
              }}
            >
              {label}
            </button>
          ))}
        </div>
      </div>
      <div role="group" aria-labelledby={`${id}-format`}>
        <h2 id={`${id}-format`} className={styles.heading}>
          Format
        </h2>
        <div className={styles.options}>
          {FORMATS.map(({ value, label }) => (
            <button
              key={value}
              type="button"
              aria-pressed={search.format === value}
              className={buttons.toggle}
              onClick={() => {
                apply({ format: search.format === value ? undefined : value });
              }}
            >
              {label}
            </button>
          ))}
        </div>
      </div>
      <div>
        <label htmlFor={`${id}-language`} className={styles.heading}>
          Language
        </label>
        <select
          id={`${id}-language`}
          value={search.language ?? ""}
          className={fields.select}
          onChange={(event) => {
            apply({ language: event.target.value || undefined });
          }}
        >
          <option value="">All</option>
          {choices.map((code) => (
            <option key={code} value={code}>
              {languageName(code)}
            </option>
          ))}
        </select>
      </div>
      <button
        type="button"
        className={`${buttons.text} ${styles.clear}`}
        disabled={!hasFilters(search)}
        onClick={() => {
          apply({ availability: undefined, format: undefined, language: undefined });
        }}
      >
        Clear filters
      </button>
    </aside>
  );
}
