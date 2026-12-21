import React from "react";
import { interpolate, spring, useVideoConfig } from "remotion";
import { F } from "../fonts";

export const W = 840;
export const H = 500;
const INK = "#e8eeff";
const GOLD = "#ffd166";
const CYAN = "#4cc9f0";
const PINK = "#ff5c8a";
const clamp = (v: number, a = 0, b = 1) => Math.min(b, Math.max(a, v));
const ease = (p: number) => 1 - Math.pow(1 - clamp(p), 3);

type G = { t: number; value?: string; label?: string };

const Label: React.FC<{ x: number; y: number; children: React.ReactNode; anchor?: "start" | "middle" | "end"; size?: number; fill?: string; weight?: number }> = ({
  x, y, children, anchor = "start", size = 30, fill = INK, weight = 700,
}) => (
  <text x={x} y={y} textAnchor={anchor} fontFamily={F.display} fontSize={size} fontWeight={weight} fill={fill}>
    {children}
  </text>
);

/** Real gradient descent on f(x) = x^2. Large learning rates visibly overshoot and blow up. */
export const CurveGraphic: React.FC<G> = ({ t, value, label }) => {
  const { fps } = useVideoConfig();
  const lr = Math.max(0.02, Math.min(1.6, Number(value) || 0.3));
  const dom = 2.2;
  const px = (x: number) => 70 + ((x + dom) / (2 * dom)) * 700;
  const py = (y: number) => 430 - Math.min(y, 6.2) / (dom * dom) * 340;
  const pts = Array.from({ length: 121 }, (_, i) => {
    const x = -dom + (i / 120) * 2 * dom;
    return `${i === 0 ? "M" : "L"}${px(x).toFixed(1)},${py(x * x).toFixed(1)}`;
  }).join(" ");
  const draw = ease(t / 0.7);
  // step positions
  const xs: number[] = [-1.9];
  for (let k = 0; k < 9; k++) xs.push(xs[k] * (1 - 2 * lr));
  const stepEvery = lr < 0.15 ? 0.32 : 0.5;
  const s0 = 0.8;
  const kf = Math.max(0, (t - s0) / stepEvery);
  const k = Math.min(xs.length - 2, Math.floor(kf));
  const frac = spring({ frame: Math.round((kf - k) * 0.5 * fps), fps, config: { damping: 14, stiffness: 120, mass: 0.7 } });
  const a = xs[k];
  const b = xs[k + 1];
  const x = t < s0 ? xs[0] : a + (b - a) * Math.min(1, frac);
  const out = Math.abs(x) > dom;
  const bx = px(Math.max(-dom - 0.35, Math.min(dom + 0.35, x)));
  const by = out ? 70 : py(x * x);
  const color = out ? PINK : GOLD;
  const trail = xs.slice(0, k + 1).filter((v) => Math.abs(v) <= dom);
  return (
    <svg viewBox={`0 0 ${W} ${H}`} width={W} height={H}>
      <Label x={50} y={52} fill="rgba(232,238,255,0.8)" size={30}>loss</Label>
      <Label x={W - 50} y={H - 18} anchor="end" fill="rgba(232,238,255,0.8)" size={28}>weights</Label>
      <line x1={70} y1={432} x2={770} y2={432} stroke="rgba(255,255,255,0.18)" strokeWidth={2} />
      <path d={pts} pathLength={1} fill="none" stroke={CYAN} strokeWidth={8} strokeLinecap="round" strokeDasharray={1} strokeDashoffset={1 - draw} />
      {trail.map((v, i) => (
        <circle key={i} cx={px(v)} cy={py(v * v)} r={9} fill={GOLD} opacity={0.35 + 0.1 * i} />
      ))}
      <circle cx={bx} cy={by} r={34} fill={color} opacity={0.18} />
      <circle cx={bx} cy={by} r={20} fill={color} />
      <Label x={W - 50} y={52} anchor="end" fill={color} size={32}>
        {label ?? `lr = ${lr}`}
      </Label>
      {out ? (
        <Label x={W / 2} y={H / 2 + 20} anchor="middle" fill={PINK} size={64} weight={800}>
          overshoots!
        </Label>
      ) : null}
    </svg>
  );
};

/** A bank of knobs that wiggle while a loss meter jumps around: "millions of knobs". */
export const SlidersGraphic: React.FC<G> = ({ t, label }) => {
  const rows = 5;
  const knob = (i: number) => 0.5 + 0.4 * Math.sin(t * (0.9 + i * 0.37) + i * 2.1);
  const dev = Array.from({ length: rows }, (_, i) => Math.abs(knob(i) - 0.5)).reduce((a, b) => a + b, 0) / rows;
  const colors = [CYAN, GOLD, PINK, "#9b7bff", "#6ee7b7"];
  const appear = (i: number) => ease((t - i * 0.1) / 0.4);
  return (
    <svg viewBox={`0 0 ${W} ${H}`} width={W} height={H}>
      {Array.from({ length: rows }, (_, i) => {
        const y = 60 + i * 66;
        const kx = 90 + knob(i) * 660;
        return (
          <g key={i} opacity={appear(i)}>
            <rect x={90} y={y - 6} width={660} height={12} rx={6} fill="rgba(255,255,255,0.14)" />
            <rect x={90} y={y - 6} width={kx - 90} height={12} rx={6} fill={colors[i]} opacity={0.85} />
            <circle cx={kx} cy={y} r={26} fill="#fff" />
            <circle cx={kx} cy={y} r={12} fill={colors[i]} />
          </g>
        );
      })}
      <Label x={90} y={H - 20} fill="rgba(232,238,255,0.85)" size={30}>{label ?? "loss"}</Label>
      <rect x={220} y={H - 46} width={530} height={20} rx={10} fill="rgba(255,255,255,0.12)" />
      <rect x={220} y={H - 46} width={Math.max(30, 530 * Math.min(1, dev * 2.6))} height={20} rx={10} fill={dev > 0.26 ? PINK : "#6ee7b7"} />
    </svg>
  );
};

/** Bars that grow to a final value, the last one highlighted and labelled. */
export const BarsGraphic: React.FC<G> = ({ t, value, label }) => {
  const heights = [0.06, 0.12, 0.24, 0.46, 1];
  return (
    <svg viewBox={`0 0 ${W} ${H}`} width={W} height={H}>
      <line x1={50} y1={430} x2={W - 50} y2={430} stroke="rgba(255,255,255,0.2)" strokeWidth={3} />
      {heights.map((h, i) => {
        const g = ease((t - i * 0.18) / 0.7);
        const bh = 340 * h * g;
        const last = i === heights.length - 1;
        return (
          <rect key={i} x={80 + i * 140} y={430 - bh} width={108} height={bh} rx={14} fill={last ? GOLD : CYAN} opacity={last ? 1 : 0.55 + 0.08 * i} />
        );
      })}
      {value ? (
        <Label x={80 + 4 * 140 + 54} y={430 - 340 * ease((t - 0.72) / 0.7) - 22} anchor="middle" fill={GOLD} size={52} weight={800}>
          {value}
        </Label>
      ) : null}
      {label ? <Label x={50} y={50} fill="rgba(232,238,255,0.85)" size={30}>{label}</Label> : null}
    </svg>
  );
};

const parseValue = (v: string | undefined) => {
  const m = /^([^\d-]*)(-?[\d,]*\.?\d+)(.*)$/.exec((v ?? "0").trim());
  if (!m) return { pre: "", num: 0, suf: v ?? "", dec: 0 };
  const raw = m[2].replace(/,/g, "");
  return { pre: m[1], num: Number(raw), suf: m[3], dec: (raw.split(".")[1] ?? "").length };
};

/** A big number that counts up with a pulse ring. */
export const CounterGraphic: React.FC<G> = ({ t, value, label }) => {
  const { pre, num, suf, dec } = parseValue(value);
  const p = ease(t / 1.4);
  const shown = (num * p).toFixed(dec);
  const pulse = clamp(1 - Math.abs(t - 1.4) * 1.6);
  const size = (pre + shown + suf).length > 7 ? 150 : 200;
  return (
    <svg viewBox={`0 0 ${W} ${H}`} width={W} height={H}>
      <circle cx={W / 2} cy={230} r={190 + pulse * 40} fill="none" stroke={GOLD} strokeWidth={4} opacity={0.25 + pulse * 0.4} />
      <circle cx={W / 2} cy={230} r={150} fill="rgba(255,209,102,0.06)" />
      <Label x={W / 2} y={230 + size * 0.34} anchor="middle" size={size} weight={800} fill="#fff">
        {pre}
        {shown}
        {suf}
      </Label>
      {label ? (
        <Label x={W / 2} y={470} anchor="middle" size={40} fill={GOLD}>
          {label}
        </Label>
      ) : null}
    </svg>
  );
};
