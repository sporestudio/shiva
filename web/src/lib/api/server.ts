import { cookies, headers } from "next/headers";
import { unstable_rethrow } from "next/navigation";
import createClient from "openapi-fetch";

import type { paths } from "./schema";

const API_ORIGIN = process.env.API_ORIGIN ?? "http://localhost:8000";
export const SESSION_COOKIE = "sessionid";

/** Says what is missing when nobody answers: "fetch failed" alone does not. */
async function reachApi(request: Request): Promise<Response> {
  try {
    return await fetch(request);
  } catch (error) {
    unstable_rethrow(error); // Next.js stops a prerender this way.
    throw new Error(
      `The API does not answer at ${API_ORIGIN}. In development, start it with "make dev".`,
      {
        cause: error,
      },
    );
  }
}

/**
 * Typed client for the backend API, for server components.
 *
 * It calls the backend directly, on behalf of the visitor: it passes on the
 * session, and the country that decides what is free. Reading both makes the
 * component dynamic, so wrap it in Suspense; its result is never cached for
 * another visitor.
 */
export async function serverApi() {
  const [jar, incoming] = await Promise.all([cookies(), headers()]);
  const outgoing: Record<string, string> = {};

  const session = jar.get(SESSION_COOKIE);
  if (session) {
    outgoing.Cookie = `${SESSION_COOKIE}=${session.value}`;
  }
  const countryHeader = process.env.COUNTRY_HEADER;
  const country = countryHeader ? incoming.get(countryHeader) : null;
  if (countryHeader && country) {
    outgoing[countryHeader] = country;
  }
  return createClient<paths>({ baseUrl: API_ORIGIN, headers: outgoing, fetch: reachApi });
}
