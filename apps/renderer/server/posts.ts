import fs from "node:fs";
import path from "node:path";
import { renderStill, selectComposition } from "@remotion/renderer";
import { PDFDocument } from "pdf-lib";
import { ensureBundle } from "./pipeline";

type Logger = {
  info: (msg: string) => void;
  error: (err: unknown) => void;
};

export type StillItem = {
  props: Record<string, unknown>;
  out: string;
};

export async function renderStillBatch(
  root: string,
  compositionId: string,
  items: StillItem[],
  log: Logger,
): Promise<Array<{ path: string; url: string; width: number; height: number }>> {
  const serveUrl = await ensureBundle(root, log);
  const files: Array<{ path: string; url: string; width: number; height: number }> = [];
  for (const item of items) {
    const composition = await selectComposition({
      serveUrl,
      id: compositionId,
      inputProps: item.props,
    });
    fs.mkdirSync(path.dirname(item.out), { recursive: true });
    await renderStill({
      composition,
      serveUrl,
      output: item.out,
      inputProps: item.props,
      frame: 0,
    });
    files.push({
      path: item.out,
      url: item.out,
      width: composition.width,
      height: composition.height,
    });
  }
  return files;
}

export async function assemblePdf(pages: string[], out: string): Promise<{ path: string; pages: number }> {
  const pdf = await PDFDocument.create();
  for (const pagePath of pages) {
    const bytes = fs.readFileSync(pagePath);
    const png = await pdf.embedPng(bytes);
    const width = png.width * 0.75;
    const height = png.height * 0.75;
    const page = pdf.addPage([width, height]);
    page.drawImage(png, { x: 0, y: 0, width, height });
  }
  fs.mkdirSync(path.dirname(out), { recursive: true });
  fs.writeFileSync(out, await pdf.save());
  return { path: out, pages: pages.length };
}
