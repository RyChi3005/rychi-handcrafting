# RyChi public site (Next.js standalone output).
# Build context: the repo root, because client/ is an npm workspace:
#   docker build -f client/Dockerfile .      (docker compose does this for you)

FROM node:24-slim AS deps
WORKDIR /repo
COPY package.json package-lock.json ./
COPY client/package.json client/
COPY admin/package.json admin/
RUN npm ci --no-audit --no-fund

FROM deps AS build
ENV NEXT_TELEMETRY_DISABLED=1 \
    NEXT_OUTPUT_STANDALONE=1
COPY client client
# The backend isn't reachable during the build: library pages are prerendered as
# "Collection is updating" and refresh at runtime (the worker also asks for a refresh).
RUN npm run build --workspace client

FROM node:24-slim AS run
WORKDIR /app
ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    PORT=3000 \
    HOSTNAME=0.0.0.0
# Standalone output mirrors the workspace layout: server.js lives in client/.
COPY --from=build --chown=node:node /repo/client/.next/standalone ./
COPY --from=build --chown=node:node /repo/client/.next/static ./client/.next/static
COPY --from=build --chown=node:node /repo/client/public ./client/public
USER node
EXPOSE 3000
CMD ["node", "client/server.js"]
