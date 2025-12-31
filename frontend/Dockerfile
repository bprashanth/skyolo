# build
FROM node:20-alpine AS build
WORKDIR /app
COPY package.json ./
RUN npm install
COPY . .
RUN npm run build

# serve
FROM caddy:2-alpine
COPY --from=build /app/dist /usr/share/caddy
EXPOSE 80

