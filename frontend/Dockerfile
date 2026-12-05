# SentinelOps frontend — Vite + React + TypeScript, served by nginx
# Build context: repo root. Multi-stage: build the SPA, then serve it statically.
FROM node:24-alpine AS build

WORKDIR /app
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM nginx:1.27-alpine
COPY frontend/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
# nginx runs as the default (non-root in the alpine image is not assumed;
# the container itself is unprivileged — see docker-compose.yml).
CMD ["nginx", "-g", "daemon off;"]
