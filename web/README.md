# Web

Next.js 16 app (App Router, TypeScript, CSS Modules), managed with pnpm.

Run it from the repository root with `make web` (see [development](../docs/development.md)). Read
[`AGENTS.md`](AGENTS.md) before changing code: this Next.js version differs from older documentation. Conventions are
in [`.claude/rules/typescript.md`](../.claude/rules/typescript.md) and [`.claude/rules/css.md`](../.claude/rules/css.md).

API types in `src/lib/api/` are generated from the backend's OpenAPI schema with `make api-types`.
