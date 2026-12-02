FROM node:22-alpine AS builder
ARG NEXT_PUBLIC_GRAPHQL_ENDPOINT
ENV NEXT_PUBLIC_GRAPHQL_ENDPOINT=${NEXT_PUBLIC_GRAPHQL_ENDPOINT}
RUN corepack enable
WORKDIR /build
COPY . .
RUN pnpm install --filter frontend... && pnpm --filter frontend generate && pnpm --filter frontend build

FROM node:22-alpine
WORKDIR /app
ENV NODE_ENV=production
COPY --from=builder /build/apps/frontend/.next/standalone ./
COPY --from=builder /build/apps/frontend/.next/static ./apps/frontend/.next/static
COPY --from=builder /build/apps/frontend/public ./apps/frontend/public
EXPOSE 3000
CMD ["node", "apps/frontend/server.js"]
