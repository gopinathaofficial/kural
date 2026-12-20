import fs from "node:fs";
import path from "node:path";
import Ajv from "ajv";
import Ajv2020 from "ajv/dist/2020";

export type ReelDoc = {
  meta?: Record<string, unknown>;
  scenes: Array<{ id: string; type: string; narration?: string; [key: string]: unknown }>;
  [key: string]: unknown;
};

type Validator = {
  (data: unknown): boolean;
  errors?: Array<{ instancePath?: string; message?: string }> | null;
};

type SchemaDoc = {
  $schema?: string;
  $defs?: Record<string, object>;
  properties?: {
    scenes?: {
      items?: {
        discriminator?: { mapping?: Record<string, string> };
      };
    };
  };
};

let cached: {
  mtimeMs: number;
  validate: Validator;
  sceneValidators: Record<string, Validator>;
} | null = null;

function compile(schema: object): Validator {
  const draft = String((schema as { $schema?: string }).$schema ?? "");
  const ajv = draft.includes("2020-12")
    ? new Ajv2020({ allErrors: true, strict: false })
    : new Ajv({ allErrors: true, strict: false });
  return ajv.compile(schema) as Validator;
}

function sceneValidators(schema: SchemaDoc): Record<string, Validator> {
  const mapping = schema.properties?.scenes?.items?.discriminator?.mapping ?? {};
  const defs = schema.$defs ?? {};
  const validators: Record<string, Validator> = {};
  for (const [type, ref] of Object.entries(mapping)) {
    const name = ref.startsWith("#/$defs/") ? ref.slice("#/$defs/".length) : "";
    const def = name ? defs[name] : undefined;
    if (!def) continue;
    validators[type] = compile({ $schema: schema.$schema, $defs: defs, ...def });
  }
  return validators;
}

function typedSceneErrors(doc: ReelDoc, validators: Record<string, Validator>): string[] {
  const errors: string[] = [];
  for (const [i, scene] of doc.scenes.entries()) {
    const type = typeof scene?.type === "string" ? scene.type : "";
    const validate = type ? validators[type] : undefined;
    if (!validate) {
      errors.push(`Scene ${i + 1} (${scene?.id || "unknown"}) has unknown type ${JSON.stringify(scene?.type)}`);
      continue;
    }
    if (validate(scene)) continue;
    for (const err of validate.errors ?? []) {
      const field = (err.instancePath || "").replace(/^\//, "").replaceAll("/", ".");
      const detail = field ? `${field} ${err.message ?? "invalid"}` : (err.message ?? "invalid");
      errors.push(`Scene ${i + 1} (${scene.id}, ${type}) ${detail}`);
    }
  }
  return errors;
}

/** Validate `doc` against apps/renderer/schema/reel.schema.json when that file exists. */
export function validateReelDoc(root: string, doc: unknown, log: { info: (msg: string) => void }): string[] {
  const structural = structuralErrors(doc);
  if (structural.length) return structural;

  const schemaPath = path.join(root, "schema", "reel.schema.json");
  if (!fs.existsSync(schemaPath)) {
    log.info("reel.schema.json not found; skipping schema validation");
    return [];
  }

  const stat = fs.statSync(schemaPath);
  if (!cached || cached.mtimeMs !== stat.mtimeMs) {
    const schema = JSON.parse(fs.readFileSync(schemaPath, "utf8")) as SchemaDoc;
    cached = {
      mtimeMs: stat.mtimeMs,
      validate: compile(schema as object),
      sceneValidators: sceneValidators(schema),
    };
  }

  const ok = cached.validate(doc);
  if (ok) return [];
  const typed = typedSceneErrors(doc as ReelDoc, cached.sceneValidators);
  if (typed.length) return typed;
  return (cached.validate.errors ?? [])
    .filter((e) => e.message !== "must match exactly one schema in oneOf")
    .map((e) => `${e.instancePath || "/"} ${e.message ?? "invalid"}`);
}

function structuralErrors(doc: unknown): string[] {
  if (!doc || typeof doc !== "object") return ["doc must be an object"];
  const d = doc as ReelDoc;
  if (!Array.isArray(d.scenes) || d.scenes.length === 0) return ["doc.scenes must be a non-empty array"];
  const errors: string[] = [];
  const ids = new Set<string>();
  for (const [i, scene] of d.scenes.entries()) {
    if (!scene || typeof scene !== "object") {
      errors.push(`scenes[${i}] must be an object`);
      continue;
    }
    if (!scene.id || typeof scene.id !== "string") errors.push(`scenes[${i}].id is required`);
    if (!scene.type || typeof scene.type !== "string") errors.push(`scenes[${i}].type is required`);
    if (scene.id) {
      if (ids.has(scene.id)) errors.push(`duplicate scene id: ${scene.id}`);
      ids.add(scene.id);
    }
  }
  return errors;
}
