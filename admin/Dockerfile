# RyChi admin (Next.js standalone output). Private: publish on 127.0.0.1 only and reach it
# through `tailscale serve` (see README).
# Build context: the repo root, because admin/ imports the client workspace:
#   docker build -f admin/Dockerfile .      (docker compose does this for you)

FROM node:24-slim AS deps
WORKDIR /repo
COPY package.json package-lock.json ./
COPY client/package.json client/
COPY admin/package.json admin/
RUN npm ci --no-audit --no-fund

FROM deps AS build
# Extra hosts allowed to call Server Actions, frozen into the build (see admin/next.config.ts).
ARG ADMIN_ALLOWED_ORIGINS=""
ENV NEXT_TELEMETRY_DISABLED=1 \
    NEXT_OUTPUT_STANDALONE=1 \
    ADMIN_ALLOWED_ORIGINS=${ADMIN_ALLOWED_ORIGINS}
COPY client client
COPY admin admin
RUN npm run build --workspace admin

FROM node:24-slim AS run
WORKDIR /app
ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    PORT=3001 \
    HOSTNAME=0.0.0.0
# Standalone output mirrors the workspace layout: server.js lives in admin/.
COPY --from=build --chown=node:node /repo/admin/.next/standalone ./
COPY --from=build --chown=node:node /repo/admin/.next/static ./admin/.next/static
USER node
EXPOSE 3001
CMD ["node", "admin/server.js"]
