# syntax=docker/dockerfile:1.7
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
ARG VITE_API_URL=http://localhost:8000/api/v1
ARG VITE_CURRENCY=BRL
ARG VITE_LOCALE=en-US
ENV VITE_API_URL=$VITE_API_URL VITE_CURRENCY=$VITE_CURRENCY VITE_LOCALE=$VITE_LOCALE
RUN npm run build

FROM nginxinc/nginx-unprivileged:1.27-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 8080
