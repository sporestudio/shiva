# The web app, with only the files that the server needs. Nothing about the
# environment is fixed here: the server reads API_ORIGIN and COUNTRY_HEADER
# when it starts. Only .next/cache needs to be writable.
FROM node:26.15.1-trixie-slim AS build
ENV NEXT_TELEMETRY_DISABLED=1
WORKDIR /app
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
RUN npm install --global "$(node --print 'require("./package.json").packageManager')" \
  && pnpm install --frozen-lockfile
COPY . .
RUN pnpm build

FROM node:26.15.1-trixie-slim
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 HOSTNAME=0.0.0.0 PORT=3000
WORKDIR /app
COPY --from=build /app/.next/standalone ./
COPY --from=build /app/.next/static .next/static
COPY --from=build /app/public public
RUN install --directory --owner=node --group=node .next/cache
USER node
EXPOSE 3000
CMD ["node", "server.js"]
