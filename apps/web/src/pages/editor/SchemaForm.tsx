type Schema = {
  type?: string;
  enum?: unknown[];
  properties?: Record<string, Schema>;
  items?: Schema;
  $ref?: string;
};

type Props = {
  schema: Schema | null;
  value: Record<string, unknown>;
  onChange: (next: Record<string, unknown>) => void;
};

const ICONS = [
  "spotify", "vscode", "chrome", "apple", "linux", "windows", "note", "download", "scroll",
  "cpu", "bug", "bolt", "check", "x", "shield", "code", "terminal", "database", "server",
  "lock", "globe", "layers", "cloud", "box", "alert", "arrow", "plus",
];

function Field({
  name,
  schema,
  value,
  onChange,
}: {
  name: string;
  schema: Schema;
  value: unknown;
  onChange: (next: unknown) => void;
}) {
  if (schema.enum) {
    return (
      <label className="block space-y-1 text-xs text-zinc-400">
        {name}
        <select
          className="w-full rounded border border-zinc-700 bg-zinc-900 px-2 py-1 text-sm text-zinc-100"
          value={String(value ?? "")}
          onChange={(event) => onChange(event.target.value)}
        >
          {schema.enum.map((item) => (
            <option key={String(item)} value={String(item)}>
              {String(item)}
            </option>
          ))}
        </select>
      </label>
    );
  }
  if (schema.type === "boolean") {
    return (
      <label className="flex items-center gap-2 text-sm text-zinc-200">
        <input type="checkbox" checked={Boolean(value)} onChange={(event) => onChange(event.target.checked)} />
        {name}
      </label>
    );
  }
  if (schema.type === "number" || schema.type === "integer") {
    return (
      <label className="block space-y-1 text-xs text-zinc-400">
        {name}
        <input
          type="number"
          className="w-full rounded border border-zinc-700 bg-zinc-900 px-2 py-1 text-sm text-zinc-100"
          value={typeof value === "number" ? value : 0}
          onChange={(event) => onChange(Number(event.target.value))}
        />
      </label>
    );
  }
  if (schema.type === "string" && name.toLowerCase().includes("icon")) {
    return (
      <label className="block space-y-1 text-xs text-zinc-400">
        {name}
        <select
          className="w-full rounded border border-zinc-700 bg-zinc-900 px-2 py-1 text-sm text-zinc-100"
          value={String(value ?? "box")}
          onChange={(event) => onChange(event.target.value)}
        >
          {ICONS.map((icon) => (
            <option key={icon} value={icon}>
              {icon}
            </option>
          ))}
        </select>
      </label>
    );
  }
  if (schema.type === "string") {
    return (
      <label className="block space-y-1 text-xs text-zinc-400">
        {name}
        <input
          className="w-full rounded border border-zinc-700 bg-zinc-900 px-2 py-1 text-sm text-zinc-100"
          value={String(value ?? "")}
          onChange={(event) => onChange(event.target.value)}
        />
      </label>
    );
  }
  if (schema.type === "array" && schema.items?.type === "object") {
    const rows = Array.isArray(value) ? (value as Record<string, unknown>[]) : [];
    return (
      <div className="space-y-2">
        <p className="text-xs text-zinc-400">{name}</p>
        {rows.map((row, index) => (
          <div key={index} className="rounded border border-zinc-800 p-2">
            {Object.entries(schema.items?.properties ?? {}).map(([key, child]) => (
              <Field
                key={key}
                name={key}
                schema={child}
                value={row[key]}
                onChange={(next) => {
                  const copy = rows.map((item, i) => (i === index ? { ...item, [key]: next } : item));
                  onChange(copy);
                }}
              />
            ))}
          </div>
        ))}
      </div>
    );
  }
  return (
    <label className="block space-y-1 text-xs text-zinc-400">
      {name} (JSON)
      <textarea
        className="min-h-20 w-full rounded border border-zinc-700 bg-zinc-900 px-2 py-1 font-mono text-xs text-zinc-100"
        value={JSON.stringify(value ?? null, null, 2)}
        onChange={(event) => {
          try {
            onChange(JSON.parse(event.target.value) as unknown);
          } catch {
            /* keep typing */
          }
        }}
      />
    </label>
  );
}

export function SchemaForm({ schema, value, onChange }: Props) {
  if (!schema?.properties) {
    return (
      <textarea
        className="min-h-40 w-full rounded border border-zinc-700 bg-zinc-900 p-2 font-mono text-xs"
        value={JSON.stringify(value, null, 2)}
        onChange={(event) => {
          try {
            onChange(JSON.parse(event.target.value) as Record<string, unknown>);
          } catch {
            /* keep typing */
          }
        }}
      />
    );
  }
  const skip = new Set(["id", "type", "narration", "caption", "tail_s", "duration", "emotion"]);
  return (
    <div className="space-y-2">
      {Object.entries(schema.properties)
        .filter(([key]) => !skip.has(key))
        .map(([key, child]) => (
          <Field
            key={key}
            name={key}
            schema={child}
            value={value[key]}
            onChange={(next) => onChange({ ...value, [key]: next })}
          />
        ))}
    </div>
  );
}
