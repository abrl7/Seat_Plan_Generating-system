# Step 1: build the website. Node and its packages are needed only here.
FROM node:24-alpine AS build
WORKDIR /srv
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

# Step 2: the image that runs. It gets only the finished files.
FROM caddy:2-alpine
COPY Caddyfile /etc/caddy/Caddyfile
COPY --from=build /srv/dist /srv
