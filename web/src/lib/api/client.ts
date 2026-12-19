import createClient, { type Middleware } from "openapi-fetch";

import { csrfToken } from "../csrf";
import type { paths } from "./schema";

const SAFE_METHODS = new Set(["GET", "HEAD", "OPTIONS"]);

const sendCsrfToken: Middleware = {
  async onRequest({ request }) {
    if (!SAFE_METHODS.has(request.method)) {
      request.headers.set("X-CSRFToken", await csrfToken());
    }
    return request;
  },
};

/**
 * Typed client for the backend API, for the browser. Server components use
 * `serverApi` instead.
 *
 * The types come from the OpenAPI schema that Django Ninja publishes; run
 * `make api-types` after changing an endpoint. Requests go to the same
 * origin, and Next.js passes them on to the backend (next.config.ts).
 */
export const api = createClient<paths>({
  baseUrl: typeof window === "undefined" ? "" : window.location.origin,
});
api.use(sendCsrfToken);
