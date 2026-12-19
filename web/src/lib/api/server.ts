import { cookies, headers } from "next/headers";
import createClient from "openapi-fetch";

import type { paths } from "./schema";

const API_ORIGIN = process.env.API_ORIGIN ?? "http://localhost:8000";
export const SESSION_COOKIE = "sessionid";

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
  return createClient<paths>({ baseUrl: API_ORIGIN, headers: outgoing });
}
