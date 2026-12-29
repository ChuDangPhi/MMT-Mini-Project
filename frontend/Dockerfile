# === Giai đoạn 1: Build ứng dụng React tĩnh bằng Node ===
FROM node:22-alpine AS builder

WORKDIR /app

# Tận dụng layer cache: cài dependencies trước khi copy mã nguồn
COPY package.json package-lock.json ./
RUN npm ci

COPY . .

# Mặc định để rỗng ("") khi chạy sau Nginx Reverse Proxy (Tuần 2 - cùng 1 Origin)
ARG VITE_API_BASE_URL=""
ENV VITE_API_BASE_URL=${VITE_API_BASE_URL}

RUN npm run build

# === Giai đoạn 2: Phục vụ file tĩnh và Reverse Proxy bằng Nginx ===
FROM nginx:1.27-alpine

# Cài musl-utils (cung cấp `getent` cho Tuần 2 - Câu 2) và curl (dùng cho healthcheck / kiểm thử)
RUN apk add --no-cache musl-utils curl

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=builder /app/dist /usr/share/nginx/html

EXPOSE 80

HEALTHCHECK --interval=15s --timeout=5s --start-period=5s --retries=3 \
    CMD curl -fsS http://127.0.0.1/ >/dev/null || exit 1

CMD ["nginx", "-g", "daemon off;"]
