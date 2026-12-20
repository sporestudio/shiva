import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  cacheComponents: true,
  partialPrefetching: true,
  // A folder with the server and only the packages it uses, for the container.
  output: "standalone",
};

export default nextConfig;
