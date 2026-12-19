#!/usr/bin/env node
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { PDFDocument } from "pdf-lib";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const outDir = fs.mkdtempSync(path.join(os.tmpdir(), "kural-posts-"));

const slides = [
  { kind: "cover", title: "Hash maps hide collisions", body: "Two keys, one bucket.", alt: "cover" },
  { kind: "concept", title: "A collision is a clash", body: "Two keys share a slot.", alt: "concept" },
  {
    kind: "code",
    title: "Resize when load grows",
    code: { lang: "python", lines: ["if load > 0.75:", "    grow_and_rehash()", "    log('resized')"], highlight: [1] },
    alt: "code",
  },
  {
    kind: "diagram",
    title: "Buckets hold entries",
    diagram: { nodes: [{ id: "k", label: "Key" }, { id: "b", label: "Bucket" }], edges: [{ from: "k", to: "b" }] },
    alt: "diagram",
  },
  { kind: "list", title: "Keep lookups cheap", bullets: ["Spread keys", "Watch load", "Resize early"], alt: "list" },
  {
    kind: "compare",
    title: "Chaining vs probing",
    compare: { left: { title: "Chaining", items: ["list"] }, right: { title: "Probing", items: ["scan"] } },
    alt: "compare",
  },
  { kind: "recap", title: "Collisions are normal", bullets: ["Spread keys", "Resize"], alt: "recap" },
  { kind: "cta", title: "Use this tomorrow", body: "Follow @gopinath for daily tech you can actually use.", alt: "cta" },
];

function remotionBin() {
  const local = path.join(root, "node_modules", ".bin", "remotion");
  if (fs.existsSync(local)) return local;
  return "remotion";
}

function still(composition, props, outfile) {
  const propsPath = path.join(outDir, `${path.basename(outfile)}.json`);
  fs.writeFileSync(propsPath, JSON.stringify(props));
  execFileSync(
    remotionBin(),
    ["still", "src/index.ts", composition, outfile, `--props=${propsPath}`],
    { cwd: root, stdio: "inherit" },
  );
}

function pngSize(file) {
  const buf = fs.readFileSync(file);
  if (buf[0] !== 0x89) throw new Error(`${file} is not a PNG`);
  return { width: buf.readUInt32BE(16), height: buf.readUInt32BE(20) };
}

function hueClusters(file) {
  // Decode PNG via a tiny uncompressed scan: use Python if available, else sample IHDR only.
  try {
    const py = `
import struct, zlib, sys
from pathlib import Path
data = Path(sys.argv[1]).read_bytes()
assert data[:8] == b"\\x89PNG\\r\\n\\x1a\\n"
# walk chunks
i = 8
w=h=None
idat=b""
while i < len(data):
    n = struct.unpack(">I", data[i:i+4])[0]
    tag = data[i+4:i+8]
    chunk = data[i+8:i+8+n]
    if tag == b"IHDR":
        w,h,bit,color = struct.unpack(">IIBB", chunk[:10])
    elif tag == b"IDAT":
        idat += chunk
    elif tag == b"IEND":
        break
    i += 12+n
raw = zlib.decompress(idat)
# assume 8-bit RGB or RGBA
bpp = 4 if color == 6 else 3
stride = 1 + w*bpp
hues=set()
for y in range(0, h, 8):
    row = raw[y*stride+1:(y+1)*stride]
    for x in range(0, w, 8):
        r,g,b = row[x*bpp:x*bpp+3]
        mx, mn = max(r,g,b), min(r,g,b)
        if mx < 30 or mx-mn < 18:
            continue
        hues.add(((r//32), (g//32), (b//32)))
print(len(hues))
`;
    const out = execFileSync("python3", ["-c", py, file], { encoding: "utf8" });
    return Number(out.trim());
  } catch {
    return 0;
  }
}

const pngs = [];
for (const [index, slide] of slides.entries()) {
  const outfile = path.join(outDir, `slide-${String(index + 1).padStart(2, "0")}.png`);
  still("Slide", { slide, index, total: slides.length }, outfile);
  const size = pngSize(outfile);
  if (size.width !== 1080 || size.height !== 1350) {
    throw new Error(`slide ${index + 1} is ${size.width}x${size.height}`);
  }
  pngs.push(outfile);
}

const pdfPath = path.join(outDir, "deck.pdf");
const pdf = await PDFDocument.create();
for (const pngPath of pngs) {
  const img = await pdf.embedPng(fs.readFileSync(pngPath));
  const page = pdf.addPage([img.width * 0.75, img.height * 0.75]);
  page.drawImage(img, { x: 0, y: 0, width: img.width * 0.75, height: img.height * 0.75 });
}
fs.writeFileSync(pdfPath, await pdf.save());
const loaded = await PDFDocument.load(fs.readFileSync(pdfPath));
if (loaded.getPageCount() !== 8) throw new Error(`pdf pages ${loaded.getPageCount()}`);

const clusters = hueClusters(pngs[2]);
if (clusters < 4) throw new Error(`code slide hue clusters ${clusters} < 4`);

const thumbs = [
  { hook_text: "Keys collide", layout: "big_text" },
  { hook_text: "Fix the bucket", layout: "split" },
  { hook_text: "Resize early", layout: "face_left" },
];
for (const [index, variant] of thumbs.entries()) {
  const yt = path.join(outDir, `thumb-yt-${index}.png`);
  still("Thumbnail", { variant, format: "youtube" }, yt);
  const size = pngSize(yt);
  if (size.width !== 1280 || size.height !== 720) throw new Error(`yt thumb ${size.width}x${size.height}`);
}

console.log(JSON.stringify({ ok: true, outDir, slides: pngs.length, pdfPages: 8, clusters }, null, 2));
