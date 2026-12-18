#!/usr/bin/env bash
set -e
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq \
  nodejs npm ffmpeg \
  libnss3 libnspr4 libatk1.0-0t64 libatk-bridge2.0-0t64 libcups2t64 \
  libdrm2 libxkbcommon0 libxcomposite1 libxdamage1 libxfixes3 libxrandr2 \
  libgbm1 libpango-1.0-0 libcairo2 libasound2t64 libgtk-3-0t64 \
  libxss1 libxtst6 libxshmfence1 libx11-xcb1 libdbus-1-3 libexpat1 \
  libfontconfig1 libglib2.0-0 fonts-liberation
echo "INSTALL_OK"
node -v
npm -v
ffmpeg -version | head -1
