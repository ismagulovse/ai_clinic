FROM node:24-alpine AS dependencies
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci

FROM dependencies AS test
COPY . .
CMD ["npm", "test", "--", "--run"]

FROM dependencies AS build
COPY . .
ARG VITE_CLINIC_TIMEZONE=Europe/Moscow
ENV VITE_CLINIC_TIMEZONE=$VITE_CLINIC_TIMEZONE
RUN npm run build

FROM nginx:1.28-alpine AS runtime
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
