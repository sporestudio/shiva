import createClient from "openapi-fetch";

import type { paths } from "./schema";

/**
 * Typed client for the backend API.
 *
 * The types come from the OpenAPI schema that Django Ninja publishes; run
 * `make api-types` after changing an endpoint. Server components reach the
 * backend directly at API_ORIGIN; the browser goes through the same origin.
 */
export const api = createClient<paths>({
  baseUrl: process.env.API_ORIGIN ?? "http://localhost:8000",
});
