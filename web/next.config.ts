import type { NextConfig } from "next";

// Read when the app is built: set it in the build environment too.
const API_ORIGIN = process.env.API_ORIGIN ?? "http://localhost:8000";

const nextConfig: NextConfig = {
  cacheComponents: true,
  partialPrefetching: true,
  // The browser only talks to this origin, so the session cookie stays first-party.
  rewrites() {
    return Promise.resolve([
      { source: "/api/:path*", destination: `${API_ORIGIN}/api/:path*` },
      { source: "/_allauth/:path*", destination: `${API_ORIGIN}/_allauth/:path*` },
    ]);
  },
};

export default nextConfig;
