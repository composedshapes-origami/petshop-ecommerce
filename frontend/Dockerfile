# Frontend: React Router SSR server on Node 24 LTS (D1, D2, D14).

FROM oven/bun:1.3 AS deps
WORKDIR /app
COPY package.json bun.lock ./
COPY vendor ./vendor
# Cap parallel downloads: Bun's default fan-out stalls through Docker's NAT on some networks.
RUN bun install --frozen-lockfile --network-concurrency=16

# Dev target: Vite dev server with HMR (code is bind-mounted by compose.yaml).
FROM node:24-slim AS dev
WORKDIR /app
COPY --from=deps /app/node_modules ./node_modules
COPY . .
EXPOSE 3000
CMD ["npx", "react-router", "dev", "--host", "0.0.0.0", "--port", "3000"]

FROM deps AS build
COPY . .
RUN bun run build

FROM node:24-slim AS prod
ENV NODE_ENV=production PORT=3000
WORKDIR /app
COPY package.json bun.lock ./
COPY vendor ./vendor
COPY --from=oven/bun:1.3 /usr/local/bin/bun /usr/local/bin/bun
RUN bun install --frozen-lockfile --production --network-concurrency=16 && rm /usr/local/bin/bun
COPY --from=build /app/build ./build
COPY server.js ./
COPY server ./server
USER node
EXPOSE 3000
# server.js: security headers, CSP nonce, http → https (D39).
CMD ["node", "server.js"]
