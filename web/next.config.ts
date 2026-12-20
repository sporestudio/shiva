import type { NextConfig } from "next";

const isDevelopment = process.env.NODE_ENV === "development";

/*
 * What a page may load: only what comes from the site. The scripts of Next.js
 * inside the page need 'unsafe-inline', because a page prepared when the app
 * is built cannot carry the random number that would tell them apart.
 */
const contentSecurityPolicy = [
  "default-src 'self'",
  `script-src 'self' 'unsafe-inline'${isDevelopment ? " 'unsafe-eval'" : ""}`,
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data:",
  "object-src 'none'",
  "base-uri 'self'",
  "form-action 'self'",
  "frame-ancestors 'none'",
].join("; ");

const securityHeaders = {
  "Content-Security-Policy": contentSecurityPolicy,
  "Cross-Origin-Opener-Policy": "same-origin",
  "Permissions-Policy": "camera=(), geolocation=(), microphone=(), payment=(), usb=()",
  // The bookshops and libraries that we link to do not learn which book was open.
  "Referrer-Policy": "same-origin",
  // Browsers only obey it over https, so it does nothing in development.
  "Strict-Transport-Security": "max-age=31536000",
  "X-Content-Type-Options": "nosniff",
};

const nextConfig: NextConfig = {
  cacheComponents: true,
  partialPrefetching: true,
  // A folder with the server and only the packages it uses, for the container.
  output: "standalone",
  poweredByHeader: false,
  headers: () => [
    {
      // Django sends its own with the answers of the API.
      source: "/((?!api/|_allauth/).*)",
      headers: Object.entries(securityHeaders).map(([key, value]) => ({ key, value })),
    },
  ],
};

export default nextConfig;
