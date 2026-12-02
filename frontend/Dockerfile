FROM redis:7-alpine AS builder

WORKDIR /app
RUN apk add --no-cache nodejs npm

COPY package.json /app/package.json
RUN npm install --legacy-peer-deps --no-audit --no-fund

COPY . /app
RUN npm run build

FROM redis:7-alpine
RUN apk add --no-cache nginx && mkdir -p /run/nginx /usr/share/nginx/html

COPY --from=builder /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/http.d/default.conf

EXPOSE 80
ENTRYPOINT []
CMD ["nginx", "-g", "daemon off;"]
