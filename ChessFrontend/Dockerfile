# Stage 1: Build TypeScript + Vite SPA bundle
FROM node:22-alpine AS builder

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY . .
RUN npm run build

# Stage 2: Minimal static exporter that populates the shared Nginx volume
FROM alpine:3.21 AS exporter

COPY --from=builder /app/dist /dist

CMD ["sh", "-c", "find /out -mindepth 1 -delete && cp -r /dist/. /out/"]
