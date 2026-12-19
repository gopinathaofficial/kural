// Kept so `REEL=multithreading` still works. The contract file is JSON.
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const doc = JSON.parse(
  readFileSync(join(dirname(fileURLToPath(import.meta.url)), "../fixtures/multithreading.reel.json"), "utf8"),
);

export default doc;
