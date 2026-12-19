FROM node:22-bookworm

# ffmpeg + Chromium runtime deps. Same set as scripts/apt-install.sh, using the
# bookworm package names (no t64 suffix).
RUN apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends \
      ffmpeg \
      libnss3 libnspr4 libatk1.0-0 libatk-bridge2.0-0 libcups2 \
      libdrm2 libxkbcommon0 libxcomposite1 libxdamage1 libxfixes3 libxrandr2 \
      libgbm1 libpango-1.0-0 libcairo2 libasound2 libgtk-3-0 \
      libxss1 libxtst6 libxshmfence1 libx11-xcb1 libdbus-1-3 libexpat1 \
      libfontconfig1 libglib2.0-0 fonts-liberation ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY package.json package-lock.json ./
COPY packages/templates/package.json packages/templates/package.json
COPY apps/renderer/package.json apps/renderer/package.json
COPY apps/web/package.json apps/web/package.json
RUN npm ci -w apps/renderer -w packages/templates --no-audit --no-fund

COPY packages/templates packages/templates
COPY apps/renderer apps/renderer
WORKDIR /app/apps/renderer
RUN npx remotion browser ensure

ENV NODE_ENV=production \
    RENDERER_PORT=3100 \
    RENDERER_ORIGIN=http://127.0.0.1:3100 \
    RENDER_CONCURRENCY=6 \
    DATA_DIR=/data \
    HF_HOME=/root/.cache/huggingface \
    RENDERER_ROOT=/app/apps/renderer

EXPOSE 3100
CMD ["npx", "tsx", "server/index.ts"]
