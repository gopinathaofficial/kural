export function formatCost(value: number | null | undefined): string {
  if (value == null || Number.isNaN(value)) return "—";
  return `$${value.toFixed(4)}`;
}

export function formatWhen(iso: string | null | undefined): string {
  if (!iso) return "—";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return date.toLocaleString();
}

export function formatStatus(status: string): string {
  return status.replaceAll("_", " ");
}

export function wordCount(text: string): number {
  const trimmed = text.trim();
  if (!trimmed) return 0;
  return trimmed.split(/\s+/).length;
}

export function statusTone(status: string): string {
  const value = status.toLowerCase();
  if (value === "done" || value === "published" || value === "dry_run" || value === "dry-run") {
    return "bg-emerald-950 text-emerald-300 border-emerald-800";
  }
  if (value === "failed" || value === "error") {
    return "bg-red-950 text-red-300 border-red-800";
  }
  if (value.includes("awaiting") || value === "queued") {
    return "bg-amber-950 text-amber-300 border-amber-800";
  }
  return "bg-sky-950 text-sky-300 border-sky-800";
}

export function supportTone(support: string): string {
  if (support === "supported") return "bg-emerald-950 text-emerald-300 border-emerald-800";
  if (support === "weak") return "bg-amber-950 text-amber-300 border-amber-800";
  if (support === "unsupported") return "bg-red-950 text-red-300 border-red-800";
  return "bg-zinc-800 text-zinc-300 border-zinc-700";
}
