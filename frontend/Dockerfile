# syntax=docker/dockerfile:1
FROM node:24-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
# The API is proxied by nginx under /api on the same origin (see nginx.conf.template).
ARG VITE_API_URL=/api
ENV VITE_API_URL=$VITE_API_URL
RUN npm run build

FROM nginx:1.29-alpine
# Where nginx forwards /api/* to. Override at runtime: -e BACKEND_URL=http://backend:8000
ENV BACKEND_URL=http://backend:8000
# Trusted proxy in front of nginx and the header carrying the visitor's IP.
ENV REAL_IP_FROM=127.0.0.1/32 REAL_IP_HEADER=X-Real-IP
COPY nginx.conf.template /etc/nginx/templates/default.conf.template
COPY security-headers.conf /etc/nginx/snippets/security-headers.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
