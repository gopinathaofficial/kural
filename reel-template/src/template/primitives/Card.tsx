import React, { type CSSProperties, type ReactNode } from "react";
import { F } from "../fonts";
import { C, R } from "../theme";

type BoxProps = {
  children: ReactNode;
  style?: CSSProperties;
  border?: string;
  accent?: string;
  radius?: number;
  pad?: number;
  flex?: boolean;
  shadow?: boolean;
};

/** The base surface: white card, 1px border, optional soft shadow. */
export const Box: React.FC<BoxProps> = ({
  children,
  style,
  border = C.border,
  accent,
  radius = R.lg,
  pad = 28,
  flex = false,
  shadow = true,
}) => (
  <div
    style={{
      background: C.card,
      border: `1.5px solid ${border}`,
      borderRadius: radius,
      boxShadow: shadow ? C.shadow : undefined,
      padding: pad,
      boxSizing: "border-box",
      ...(accent ? { borderColor: accent } : {}),
      ...(flex ? { display: "flex" } : {}),
      ...style,
    }}
  >
    {children}
  </div>
);

/** Small mono uppercase label with a leading dot — used as a section eyebrow. */
export const Eyebrow: React.FC<{
  children: ReactNode;
  accent?: string;
  style?: CSSProperties;
  dot?: boolean;
}> = ({ children, accent = C.primary, style, dot = true }) => (
  <div
    style={{
      display: "inline-flex",
      alignItems: "center",
      gap: 10,
      border: `1.5px solid ${accent}`,
      background: accent === C.primary ? C.primarySoft : "transparent",
      borderRadius: R.pill,
      padding: "10px 22px",
      fontFamily: F.mono,
      fontWeight: 500,
      fontSize: 22,
      letterSpacing: 1.8,
      color: accent === C.primary ? C.primary : accent,
      ...style,
    }}
  >
    {dot && <span style={{ width: 9, height: 9, borderRadius: "50%", background: accent, flexShrink: 0 }} />}
    {children}
  </div>
);

/** Compact pill tag (accent tints). */
export const Tag: React.FC<{
  children: ReactNode;
  accent?: string;
  fill?: boolean;
  style?: CSSProperties;
}> = ({ children, accent = C.primary, fill = false, style }) => (
  <span
    style={{
      display: "inline-flex",
      alignItems: "center",
      gap: 7,
      borderRadius: R.pill,
      padding: "7px 15px",
      fontFamily: F.sans,
      fontWeight: 700,
      fontSize: 21,
      lineHeight: 1,
      background: fill ? accent : accent + "22",
      color: fill ? C.onAccent : accent,
      border: `1.5px solid ${accent}`,
      ...style,
    }}
  >
    {children}
  </span>
);

/** Rounded square holding an icon — the standard node marker. */
export const NodeIcon: React.FC<{
  icon: ReactNode;
  size?: number;
  radius?: number;
  accent?: string;
  style?: CSSProperties;
}> = ({ icon, size = 84, radius = 24, accent, style }) => (
  <div
    style={{
      width: size,
      height: size,
      borderRadius: radius,
      background: accent ? accent + "1a" : C.chip,
      display: "flex",
      alignItems: "center",
      justifyContent: "center",
      flexShrink: 0,
      ...style,
    }}
  >
    {icon}
  </div>
);
