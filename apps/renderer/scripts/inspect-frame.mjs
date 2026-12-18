// Pixel-level QA: reads a raw RGB24 dump (1080x1920) of a rendered frame and reports where
// non-background content lives, so layout assumptions can be verified without looking at the image.
// Usage: ffmpeg -y -i frame.png -f rawvideo -pix_fmt rgb24 frame.raw && node scripts/inspect-frame.mjs frame.raw
import fs from "node:fs";

const file = process.argv[2];
if (!file) {
  console.error("usage: node scripts/inspect-frame.mjs <raw rgb24 file>");
  process.exit(1);
}
const W = 1080;
const H = 1920;
const buf = fs.readFileSync(file);
if (buf.length !== W * H * 3) {
  console.error(`unexpected raw size ${buf.length} (expected ${W * H * 3})`);
  process.exit(1);
}
const px = (x, y) => {
  const i = (y * W + x) * 3;
  return [buf[i], buf[i + 1], buf[i + 2]];
};

// Light theme: background is near-white (#F6F7F9) with a faint grid. "Content" = anything
// noticeably darker (ink text, cards, borders, coloured icons all fall below this threshold).
const lum = (r, g, b) => 0.2126 * r + 0.7152 * g + 0.0722 * b;
const isContent = (r, g, b) => lum(r, g, b) < 200;

function bandReport(name, y0, y1) {
  let minX = W, maxX = -1, minY = H, maxY = -1, count = 0;
  for (let y = y0; y < y1; y++) {
    let rmin = W, rmax = -1;
    for (let x = 0; x < W; x++) {
      const [r, g, b] = px(x, y);
      if (isContent(r, g, b)) {
        if (x < rmin) rmin = x;
        if (x > rmax) rmax = x;
        count++;
      }
    }
    if (rmax >= 0) {
      if (rmin < minX) minX = rmin;
      if (rmax > maxX) maxX = rmax;
      if (y < minY) minY = y;
      if (y > maxY) maxY = y;
    }
  }
  console.log(`${name.padEnd(14)} y=${y0}..${y1}: content bbox x=${maxX < 0 ? "-" : minX + ".." + maxX} y=${maxY < 0 ? "-" : minY + ".." + maxY} (${count} px)`);
}

bandReport("header", 60, 200);
bandReport("title-area", 220, 440);
bandReport("stage", 440, 1100);
bandReport("caption", 1160, 1600);
bandReport("bottom-safe", 1600, 1920);

function colorReport(name, test, region = [0, 0, W, H]) {
  const [x0, y0, x1, y1] = region;
  let minX = W, maxX = -1, minY = H, maxY = -1, count = 0;
  for (let y = y0; y < y1; y += 2) {
    for (let x = x0; x < x1; x += 2) {
      const [r, g, b] = px(x, y);
      if (test(r, g, b)) {
        count++;
        if (x < minX) minX = x;
        if (x > maxX) maxX = x;
        if (y < minY) minY = y;
        if (y > maxY) maxY = y;
      }
    }
  }
  console.log(`${name.padEnd(14)} ${count ? `bbox x=${minX}..${maxX} y=${minY}..${maxY} (${count * 4}px)` : "none"}`);
}
colorReport("blue", (r, g, b) => b > 180 && r < 120 && g > 60 && g < 170);
colorReport("amber", (r, g, b) => r > 200 && g > 120 && g < 200 && b < 90);
colorReport("green", (r, g, b) => g > 140 && r < 100 && b > 80 && b < 200);
colorReport("red", (r, g, b) => r > 200 && g < 120 && b < 130);
colorReport("ink/dark", (r, g, b) => r < 70 && g < 70 && b < 90);
