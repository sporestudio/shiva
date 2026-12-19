const KEY = "last-search";

/** Keeps the address of the last search in this tab, for "Back to results". */
export function rememberSearch(href: string): void {
  try {
    sessionStorage.setItem(KEY, href);
  } catch {
    // Storage can be blocked: "Back to results" then opens the whole catalog.
  }
}

export function lastSearch(): string {
  try {
    return sessionStorage.getItem(KEY) ?? "/search";
  } catch {
    return "/search";
  }
}
