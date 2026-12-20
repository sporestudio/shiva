import type { NextRequest } from "next/server";
import { NextResponse } from "next/server";

import { API_ORIGIN } from "@/lib/api/origin";

/**
 * Sends the calls of the browser to the API. The browser only talks to this
 * origin, so the session cookie stays first-party. The rewrites of
 * next.config.ts would fix the address of the API when the app is built.
 */
export function proxy({ nextUrl }: NextRequest) {
  return NextResponse.rewrite(new URL(`${nextUrl.pathname}${nextUrl.search}`, API_ORIGIN));
}

export const config = { matcher: ["/api/:path*", "/_allauth/:path*"] };
