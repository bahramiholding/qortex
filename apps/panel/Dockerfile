
# v8.3.9 (ممیزی QX-INFO-01): مرحلهٔ «deps» که هیچ مرحله‌ای از آن کپی نمی‌کرد برداشته شد (با سازندهٔ قدیمی Docker
# بی‌دلیل یک بار دیگر همهٔ بسته‌ها را دانلود می‌کرد). خروجی ساخت عوض نمی‌شود.
# Restructure phase 5: built from the repo root (docker build -f apps/panel/Dockerfile .) so shared code in packages/
# can be part of the build; apps/panel/Dockerfile.dockerignore keeps the context to apps/panel and packages/.
FROM node:22-alpine AS builder
WORKDIR /repo/apps/panel
ARG NPM_REGISTRY=
RUN if [ -n "$NPM_REGISTRY" ]; then npm config set registry "$NPM_REGISTRY"; fi
COPY apps/panel/package.json apps/panel/package-lock.json* ./
# v8.3.8 (ممیزی QX-SC-02): npm ci نسخه‌های قفل‌شده را نصب می‌کند. اگر نشد (آینهٔ داخلی ناقص)، پیش‌تر
# بی‌صدا npm install اجرا می‌شد و نسخه‌های قفل‌نشده نصب می‌شد؛ حالا دست‌کم با هشدارِ آشکار در خروجی ساخت.
RUN npm ci || { echo "⚠ npm ci ناموفق — npm install (نسخه‌ها از package-lock.json قفل نیستند)" >&2; npm install; }
COPY apps/panel/ ./
# Restructure phase 5: shared frontend packages (same relative path as in the repo: /repo/packages)
COPY packages/ /repo/packages/

ARG NEXT_PUBLIC_API_BASE=/api/v1
ARG NEXT_PUBLIC_DATA_MODE=api
ENV NEXT_PUBLIC_API_BASE=$NEXT_PUBLIC_API_BASE \
    NEXT_PUBLIC_DATA_MODE=$NEXT_PUBLIC_DATA_MODE \
    NEXT_OUTPUT=standalone \
    NEXT_TELEMETRY_DISABLED=1

# v8.3: تصویر وب فقط به سرور واقعی وصل می‌شود. حالت نمایشی (mock) حساب را فقط در مرورگر می‌سازد و
# «ورود با پیامک» نمایشی کد را روی صفحه نشان می‌دهد — روی سامانهٔ واقعی ممنوع است و ساخت متوقف می‌شود.
RUN [ "$NEXT_PUBLIC_DATA_MODE" = "api" ] || { echo "NEXT_PUBLIC_DATA_MODE=$NEXT_PUBLIC_DATA_MODE — تصویر تولید فقط با api ساخته می‌شود" >&2; exit 1; }

RUN npm run build

FROM node:22-alpine AS runner
WORKDIR /app
# HOSTNAME=0.0.0.0 (v8.2): Docker متغیر HOSTNAME را خودکار برابر شناسهٔ کانتینر می‌گذارد و server.jsِ
# Next.js (standalone) روی همان نشانی گوش می‌داد (مثلاً 172.18.0.5) — نه روی 127.0.0.1 — پس healthcheck
# با ECONNREFUSED می‌افتاد و کانتینر unhealthy می‌ماند. با این مقدار روی همهٔ رابط‌ها گوش می‌دهد.
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 PORT=3000 HOSTNAME=0.0.0.0

RUN addgroup -g 1001 -S nodejs && adduser -S nextjs -u 1001

COPY --from=builder /repo/apps/panel/public ./public
COPY --from=builder --chown=nextjs:nodejs /repo/apps/panel/.next/standalone ./
COPY --from=builder --chown=nextjs:nodejs /repo/apps/panel/.next/static ./.next/static

USER nextjs
EXPOSE 3000
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s \
  CMD node -e "require('http').get('http://127.0.0.1:3000',r=>process.exit(r.statusCode<500?0:1)).on('error',()=>process.exit(1))"

CMD ["node", "server.js"]
