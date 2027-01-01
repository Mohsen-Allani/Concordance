# React interface of Concordance.
#
# Step 1: build the application (npm run build -> dist/).
# Step 2: nginx serves dist/ and passes /api on to the backend (service "app").

FROM node:20-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM nginx:1.27-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 5173
