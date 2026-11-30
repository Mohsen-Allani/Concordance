# Interface React de Concordance.
#
# Étape 1 : construction de l'application (npm run build -> dist/).
# Étape 2 : nginx sert dist/ et relaie /api vers le backend (service « app »).
# Le navigateur ne voit qu'une seule origine : aucun CORS à configurer.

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
