import React from "react";
import { F } from "../fonts";
import { Icon } from "../icons";
import { accentOf, softOf } from "../patterns/helpers";
import { C, R } from "../theme";

const finite = (value: unknown): number | null => {
  const n = Number(value);
  return Number.isFinite(n) ? n : null;
};

const SVG_ROOT: React.CSSProperties = {
  position: "absolute",
  left: 0,
  top: 0,
  width: 1080,
  height: 1920,
  overflow: "visible",
  pointerEvents: "none",
};

type CircleProps = { id: string; x: unknown; y: unknown; r: unknown; accent?: string };
type SegmentProps = {
  id: string;
  x1: unknown;
  y1: unknown;
  x2: unknown;
  y2: unknown;
  accent?: string;
};
type RectProps = { id: string; x: unknown; y: unknown; w: unknown; h: unknown; accent?: string };

const circleBox = (x: number, y: number, r: number): React.CSSProperties => ({
  position: "absolute",
  left: x - r,
  top: y - r,
  width: r * 2,
  height: r * 2,
  borderRadius: "50%",
});

export const Ball: React.FC<CircleProps> = ({ id, x, y, r, accent }) => {
  const nx = finite(x);
  const ny = finite(y);
  const nr = finite(r);
  if (nx == null || ny == null || nr == null) return null;
  return <div data-el={id} style={{ ...circleBox(nx, ny, nr), background: accentOf(accent) }} />;
};

export const Dot: React.FC<CircleProps & { gridCell?: boolean }> = ({ id, x, y, r, accent, gridCell }) => {
  const nx = finite(x);
  const ny = finite(y);
  const nr = finite(r);
  if (nx == null || ny == null || nr == null) return null;
  return (
    <div
      data-el={id}
      {...(gridCell ? { "data-grid-cell": "" } : {})}
      style={{ ...circleBox(nx, ny, nr), background: accentOf(accent) }}
    />
  );
};

export const Ring: React.FC<CircleProps & { strokeWidth?: unknown }> = ({
  id,
  x,
  y,
  r,
  accent,
  strokeWidth,
}) => {
  const nx = finite(x);
  const ny = finite(y);
  const nr = finite(r);
  if (nx == null || ny == null || nr == null) return null;
  const sw = finite(strokeWidth) ?? 4;
  return (
    <div
      data-el={id}
      style={{
        ...circleBox(nx, ny, nr),
        boxSizing: "border-box",
        background: "transparent",
        border: `${sw}px solid ${accentOf(accent)}`,
      }}
    />
  );
};

export const Curve: React.FC<{
  id: string;
  d: unknown;
  stroke?: string;
  strokeWidth?: unknown;
  fill?: string;
}> = ({ id, d, stroke, strokeWidth, fill }) => {
  if (typeof d !== "string" || !d.trim()) return null;
  const sw = finite(strokeWidth) ?? 6;
  return (
    <svg data-el={id} style={SVG_ROOT} width={1080} height={1920}>
      <path d={d} fill={fill ?? "none"} stroke={accentOf(stroke)} strokeWidth={sw} />
    </svg>
  );
};

export const Line: React.FC<SegmentProps & { dash?: unknown }> = ({
  id,
  x1,
  y1,
  x2,
  y2,
  accent,
  dash,
}) => {
  const a = finite(x1);
  const b = finite(y1);
  const c = finite(x2);
  const d = finite(y2);
  if (a == null || b == null || c == null || d == null) return null;
  return (
    <svg data-el={id} style={SVG_ROOT} width={1080} height={1920}>
      <line
        x1={a}
        y1={b}
        x2={c}
        y2={d}
        stroke={accentOf(accent)}
        strokeWidth={4}
        strokeDasharray={dash ? "10 8" : undefined}
      />
    </svg>
  );
};

export const Arrow: React.FC<SegmentProps> = ({ id, x1, y1, x2, y2, accent }) => {
  const a = finite(x1);
  const b = finite(y1);
  const c = finite(x2);
  const d = finite(y2);
  if (a == null || b == null || c == null || d == null) return null;
  const color = accentOf(accent);
  const markerId = `metaphor-arrow-${id}`;
  return (
    <svg data-el={id} style={SVG_ROOT} width={1080} height={1920}>
      <defs>
        <marker id={markerId} markerWidth="12" markerHeight="12" refX="10" refY="6" orient="auto">
          <path d="M 0 0 L 12 6 L 0 12 z" fill={color} />
        </marker>
      </defs>
      <line x1={a} y1={b} x2={c} y2={d} stroke={color} strokeWidth={4} markerEnd={`url(#${markerId})`} />
    </svg>
  );
};

export const Axis: React.FC<SegmentProps & { label?: unknown }> = ({
  id,
  x1,
  y1,
  x2,
  y2,
  label,
  accent,
}) => {
  const a = finite(x1);
  const b = finite(y1);
  const c = finite(x2);
  const d = finite(y2);
  if (a == null || b == null || c == null || d == null) return null;
  const color = accentOf(accent);
  const text = typeof label === "string" ? label : "";
  return (
    <div data-el={id} style={{ position: "absolute", inset: 0, pointerEvents: "none" }}>
      <svg style={SVG_ROOT} width={1080} height={1920}>
        <line x1={a} y1={b} x2={c} y2={d} stroke={color} strokeWidth={4} />
      </svg>
      {text ? (
        <div
          style={{
            position: "absolute",
            left: a + 12,
            top: b - 32,
            fontFamily: F.sans,
            fontWeight: 700,
            fontSize: 22,
            color,
          }}
        >
          {text}
        </div>
      ) : null}
    </div>
  );
};

export const Box: React.FC<RectProps & { label?: unknown }> = ({ id, x, y, w, h, accent, label }) => {
  const nx = finite(x);
  const ny = finite(y);
  const nw = finite(w);
  const nh = finite(h);
  if (nx == null || ny == null || nw == null || nh == null) return null;
  const text = typeof label === "string" ? label : "";
  return (
    <div
      data-el={id}
      style={{
        position: "absolute",
        left: nx,
        top: ny,
        width: nw,
        height: nh,
        background: C.card,
        border: `1.5px solid ${accentOf(accent)}`,
        borderRadius: R.lg,
        boxSizing: "border-box",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        fontFamily: F.sans,
        fontWeight: 700,
        fontSize: 28,
        color: C.ink,
      }}
    >
      {text}
    </div>
  );
};

export const Bar: React.FC<RectProps & { label?: unknown }> = ({ id, x, y, w, h, accent, label }) => {
  const nx = finite(x);
  const ny = finite(y);
  const nw = finite(w);
  const nh = finite(h);
  if (nx == null || ny == null || nw == null || nh == null) return null;
  const text = typeof label === "string" ? label : "";
  return (
    <div data-el={id} style={{ position: "absolute", left: nx, top: ny, width: nw }}>
      <div
        style={{
          width: nw,
          height: nh,
          background: accentOf(accent),
          borderRadius: R.sm,
        }}
      />
      {text ? (
        <div
          style={{
            marginTop: 8,
            fontFamily: F.sans,
            fontWeight: 700,
            fontSize: 22,
            color: C.ink,
            textAlign: "center",
          }}
        >
          {text}
        </div>
      ) : null}
    </div>
  );
};

export const Track: React.FC<RectProps> = ({ id, x, y, w, h, accent }) => {
  const nx = finite(x);
  const ny = finite(y);
  const nw = finite(w);
  const nh = finite(h);
  if (nx == null || ny == null || nw == null || nh == null) return null;
  return (
    <div
      data-el={id}
      style={{
        position: "absolute",
        left: nx,
        top: ny,
        width: nw,
        height: nh,
        background: softOf(accent),
        border: `1.5px solid ${accentOf(accent)}`,
        borderRadius: R.pill,
        boxSizing: "border-box",
      }}
    />
  );
};

export const Item: React.FC<RectProps & { label?: unknown; icon?: unknown }> = ({
  id,
  x,
  y,
  w,
  h,
  label,
  icon,
  accent,
}) => {
  const nx = finite(x);
  const ny = finite(y);
  const nw = finite(w);
  const nh = finite(h);
  if (nx == null || ny == null || nw == null || nh == null) return null;
  const text = typeof label === "string" ? label : "";
  const iconName = typeof icon === "string" ? icon : "";
  const color = accentOf(accent);
  return (
    <div
      data-el={id}
      style={{
        position: "absolute",
        left: nx,
        top: ny,
        width: nw,
        height: nh,
        background: C.card,
        border: `1.5px solid ${color}`,
        borderRadius: R.md,
        boxSizing: "border-box",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        gap: 8,
        fontFamily: F.sans,
        fontWeight: 700,
        fontSize: 22,
        color: C.ink,
      }}
    >
      {iconName ? <Icon name={iconName} size={22} color={color} /> : null}
      {text}
    </div>
  );
};

export const Label: React.FC<{
  id: string;
  x: unknown;
  y: unknown;
  text: unknown;
  accent?: string;
  size?: unknown;
  weight?: unknown;
  mono?: unknown;
}> = ({ id, x, y, text, accent, size, weight, mono }) => {
  const nx = finite(x);
  const ny = finite(y);
  if (nx == null || ny == null) return null;
  const copy = typeof text === "string" ? text : text == null ? "" : String(text);
  return (
    <div
      data-el={id}
      style={{
        position: "absolute",
        left: nx,
        top: ny,
        fontFamily: mono ? F.mono : F.sans,
        fontWeight: finite(weight) ?? 700,
        fontSize: finite(size) ?? 28,
        color: accent ? accentOf(accent) : C.ink,
      }}
    >
      {copy}
    </div>
  );
};

export const Counter: React.FC<{
  id: string;
  x: unknown;
  y: unknown;
  value: unknown;
  label?: unknown;
  accent?: string;
  size?: unknown;
}> = ({ id, x, y, value, label, accent, size }) => {
  const nx = finite(x);
  const ny = finite(y);
  if (nx == null || ny == null) return null;
  const shown = value == null ? "" : String(value);
  const caption = typeof label === "string" ? label : "";
  const color = accentOf(accent);
  return (
    <div data-el={id} style={{ position: "absolute", left: nx, top: ny }}>
      <div
        style={{
          fontFamily: F.display,
          fontWeight: 700,
          fontSize: finite(size) ?? 88,
          color,
          lineHeight: 1,
        }}
      >
        <span data-counter-value>{shown}</span>
      </div>
      {caption ? (
        <div style={{ marginTop: 8, fontFamily: F.sans, fontWeight: 700, fontSize: 24, color: C.muted }}>
          {caption}
        </div>
      ) : null}
    </div>
  );
};

export const Grid: React.FC<{
  id: string;
  x: unknown;
  y: unknown;
  cols: unknown;
  rows: unknown;
  size: unknown;
  gap: unknown;
  accent?: string;
}> = ({ id, x, y, cols, rows, size, gap, accent }) => {
  const nx = finite(x);
  const ny = finite(y);
  const nc = finite(cols);
  const nr = finite(rows);
  const ns = finite(size);
  const ng = finite(gap);
  if (nx == null || ny == null || nc == null || nr == null || ns == null || ng == null) return null;
  const colCount = Math.max(0, Math.floor(nc));
  const rowCount = Math.max(0, Math.floor(nr));
  const cells: React.ReactNode[] = [];
  for (let r = 0; r < rowCount; r++) {
    for (let c = 0; c < colCount; c++) {
      const cx = nx + c * (ns + ng) + ns / 2;
      const cy = ny + r * (ns + ng) + ns / 2;
      cells.push(
        <Dot
          key={`${c}-${r}`}
          id={`${id}-${c}-${r}`}
          x={cx}
          y={cy}
          r={ns / 2}
          accent={accent}
          gridCell
        />,
      );
    }
  }
  return (
    <div data-el={id} style={{ position: "absolute", inset: 0 }}>
      {cells}
    </div>
  );
};
