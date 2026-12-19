---
paths:
  - "web/**/*.ts"
  - "web/**/*.tsx"
  - "web/**/*.mts"
  - "web/**/*.mjs"
  - "web/package.json"
  - "web/pnpm-lock.yaml"
  - "web/tsconfig.json"
---

# TypeScript and Next.js rules

The web app is Next.js 16 (App Router) with React 19 and TypeScript, managed with pnpm. **Read
[`web/AGENTS.md`](../../web/AGENTS.md) first:** this Next.js version differs from older training data, and its guides
are in `web/node_modules/next/dist/docs/`. Check them before using an API you are not sure about. Styling rules are in
[`css.md`](css.md).

## Tooling

- pnpm only (`pnpm -C web ...` from the root, or `make`). Never npm, npx or yarn; the Bash guard denies them.
- Node 26 (`web/.nvmrc`). `@types/node` follows the same major version.
- Commit `package.json` and `pnpm-lock.yaml` together; never edit the lock file by hand.
- Prettier formats (100-character lines). ESLint runs Next's core-web-vitals rules plus typescript-eslint
  `strictTypeChecked` and `stylisticTypeChecked`, with `--max-warnings=0`. Don't disable a rule inline without a
  reason in the same comment.

## Types

- `strict` plus `noUncheckedIndexedAccess`, `noImplicitOverride` and `noImplicitReturns` (`web/tsconfig.json`).
- No `any`. Use `unknown` and narrow it. No non-null assertions (`!`) to silence the compiler.
- API data is typed from the backend's OpenAPI schema: use the client in `src/lib/api/client.ts` and the types in
  `src/lib/api/schema.d.ts`. Never redeclare an API type by hand. Both generated files are refreshed with
  `make api-types`, never edited.

## Components and routing

- Server Components by default. Add `"use client"` only for interactivity (toggles, forms with live state), as low in
  the tree as possible.
- Fetch data in Server Components. Pages for books (`/book/[id]`) must render on the server, so search engines can
  index them.
- Availability depends on the visitor's country: never cache a page that shows download buttons without varying by
  country.
- One component per file, named in PascalCase, with its CSS Module next to it (`BookCard.tsx` +
  `BookCard.module.css`).
- User-facing text is in English and follows the copy in the brief (section 7). Don't invent new copy for existing
  screens; ask.

## Accessibility

Part of the definition of done, not an extra:

- Touch targets of at least 44 px. Every input has a `<label>`. Toggle buttons use `aria-pressed`; the current page in
  the navigation uses `aria-current="page"`.
- Counts and confirmations ("7 books, 6 free to download", "Alert saved in your library.") are announced with
  `aria-live="polite"`.
- Semantic HTML first (`<button>`, `<nav>`, `<main>`, headings in order); ARIA only when HTML has no element for it.

## Tests

- Vitest with Testing Library (`*.test.tsx` next to the component). Query by role and accessible name, as a user
  would; don't test implementation details or CSS class names.
- Every component with logic or interaction gets a test.
