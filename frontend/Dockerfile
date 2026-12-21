FROM node@sha256:57701ab7c5e907b8a28c043c4ae5dad66156fc2016bc05602f07d688cf2c0202 AS build
WORKDIR /web
COPY package*.json ./
RUN npm ci --no-audit --no-fund
COPY . .
ARG VITE_API_BASE_URL
ARG VITE_SUPABASE_URL
ARG VITE_SUPABASE_PUBLISHABLE_KEY
RUN test -n "$VITE_API_BASE_URL" && test -n "$VITE_SUPABASE_URL" && case "$VITE_SUPABASE_PUBLISHABLE_KEY" in sb_publishable_*) npm run build ;; *) exit 1 ;; esac
FROM alpine@sha256:469c9ea410b9215eaee7976ba6c0639039b444be8e5d638f7abbada189971eb2
RUN apk upgrade --no-cache && apk add --no-cache nginx
COPY runtime.conf /etc/nginx/nginx.conf
CMD ["nginx","-g","daemon off;"]
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /web/dist /usr/share/nginx/html
USER 101
HEALTHCHECK --interval=15s --timeout=5s CMD wget -q -O /dev/null http://127.0.0.1:8080/
