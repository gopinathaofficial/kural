import React, { type CSSProperties } from "react";
import { siApple, siGooglechrome, siLinux, siSpotify } from "simple-icons";

type IconProps = {
  size?: number;
  color?: string;
  style?: CSSProperties;
  className?: string;
};

type SimpleIcon = { title: string; hex: string; path: string };

const BrandIcon: React.FC<IconProps & { icon: SimpleIcon }> = ({
  icon,
  size = 32,
  color,
  style,
  className,
}) => (
  <svg
    width={size}
    height={size}
    viewBox="0 0 24 24"
    fill={color ?? icon.hex}
    style={style}
    className={className}
    xmlns="http://www.w3.org/2000/svg"
    aria-label={icon.title}
  >
    <path d={icon.path} />
  </svg>
);

export const SpotifyIcon: React.FC<IconProps> = (p) => <BrandIcon icon={siSpotify} {...p} />;
export const ChromeIcon: React.FC<IconProps> = (p) => <BrandIcon icon={siGooglechrome} {...p} />;
export const AppleIcon: React.FC<IconProps> = (p) => <BrandIcon icon={siApple} {...p} />;
export const LinuxIcon: React.FC<IconProps> = (p) => <BrandIcon icon={siLinux} {...p} />;

/** VS Code ribbon (flat silhouette, devicon geometry) */
export const VSCodeIcon: React.FC<IconProps> = ({ size = 32, color = "#3aa0f5", style, className }) => (
  <svg width={size} height={size} viewBox="0 0 128 128" style={style} className={className} xmlns="http://www.w3.org/2000/svg" aria-label="VS Code">
    <path fill={color} fillRule="evenodd" clipRule="evenodd" d="M90.767 127.126a7.968 7.968 0 0 0 6.35-.244l26.353-12.681a8 8 0 0 0 4.53-7.209V21.009a8 8 0 0 0-4.53-7.21L97.117 1.12a7.97 7.97 0 0 0-9.093 1.548l-50.45 46.026L15.6 32.013a5.328 5.328 0 0 0-6.807.302l-7.048 6.411a5.335 5.335 0 0 0-.006 7.888L20.796 64 1.74 81.387a5.336 5.336 0 0 0 .006 7.887l7.048 6.411a5.327 5.327 0 0 0 6.807.303l21.974-16.68 50.45 46.025a7.96 7.96 0 0 0 2.743 1.793Zm5.252-92.183L57.74 64l38.28 29.058V34.943Z" />
  </svg>
);

/** Windows 4-pane mark */
export const WindowsIcon: React.FC<IconProps> = ({ size = 32, color = "#2E5BFF", style, className }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill={color} style={style} className={className} xmlns="http://www.w3.org/2000/svg" aria-label="Windows">
    <rect x="2" y="2.5" width="9" height="9" rx="1" />
    <rect x="13" y="2.5" width="9" height="9" rx="1" />
    <rect x="2" y="13.5" width="9" height="8" rx="1" />
    <rect x="13" y="13.5" width="9" height="8" rx="1" />
  </svg>
);

// ---------------------------------------------------------------------------
// Stroke icon set (generic, theme-coloured via `color`)
// ---------------------------------------------------------------------------
const Stroke: React.FC<IconProps & { children: React.ReactNode; viewBox?: string }> = ({
  size = 22,
  color = "currentColor",
  style,
  className,
  children,
  viewBox = "0 0 24 24",
}) => (
  <svg width={size} height={size} viewBox={viewBox} fill="none" stroke={color} strokeWidth={2} strokeLinecap="round" strokeLinejoin="round" style={style} className={className} xmlns="http://www.w3.org/2000/svg">
    {children}
  </svg>
);

export const NoteIcon: React.FC<IconProps> = (p) => (
  <Stroke {...p}><path d="M9 18V5l11-2.2V15" /><circle cx="6" cy="18" r="3" /><circle cx="17" cy="15" r="3" /></Stroke>
);
export const DownloadIcon: React.FC<IconProps> = (p) => (
  <Stroke {...p}><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" /><polyline points="7 10 12 15 17 10" /><line x1="12" y1="15" x2="12" y2="3" /></Stroke>
);
export const ScrollIcon: React.FC<IconProps> = (p) => (
  <Stroke {...p}><rect x="7" y="3" width="10" height="18" rx="5" /><line x1="12" y1="7" x2="12" y2="10.5" /></Stroke>
);
export const CpuIcon: React.FC<IconProps> = (p) => (
  <Stroke {...p}><rect x="6" y="6" width="12" height="12" rx="2.2" /><rect x="9.6" y="9.6" width="4.8" height="4.8" rx="0.8" /><path d="M9 2.5v3.5M15 2.5v3.5M9 18v3.5M15 18v3.5M2.5 9H6M2.5 15H6M18 9h3.5M18 15h3.5" /></Stroke>
);
export const BugIcon: React.FC<IconProps> = ({ size = 96, color = "#EF4444", style, className }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke={color} strokeWidth={1.9} strokeLinecap="round" strokeLinejoin="round" style={style} className={className} xmlns="http://www.w3.org/2000/svg">
    <path d="m8 2 1.88 1.88" /><path d="M14.12 3.88 16 2" /><path d="M9 7.13v-1a3.003 3.003 0 1 1 6 0v1" /><path d="M12 20c-3.3 0-6-2.7-6-6v-3a4 4 0 0 1 4-4h4a4 4 0 0 1 4 4v3c0 3.3-2.7 6-6 6" /><path d="M12 20v-9" /><path d="M6.53 9C4.6 8.8 3 7.1 3 5" /><path d="M6 13H2" /><path d="M3 21c0-2.1 1.7-3.9 3.8-4" /><path d="M20.97 5c0 2.1-1.6 3.8-3.5 4" /><path d="M22 13h-4" /><path d="M17.2 17c2.1.1 3.8 1.9 3.8 4" />
  </svg>
);
export const BoltIcon: React.FC<IconProps> = ({ size = 20, color = "#111827", style, className }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill={color} style={style} className={className} xmlns="http://www.w3.org/2000/svg">
    <path d="M13 2 3 14h7l-1 8 11-13h-7.5L13 2Z" />
  </svg>
);
export const XIcon: React.FC<IconProps> = (p) => (
  <Stroke {...p}><line x1="6" y1="6" x2="18" y2="18" /><line x1="18" y1="6" x2="6" y2="18" /></Stroke>
);
export const CheckIcon: React.FC<IconProps> = (p) => (
  <Stroke {...p}><polyline points="4 12.5 9.5 18 20 6.5" /></Stroke>
);
export const ShieldIcon: React.FC<IconProps> = (p) => (
  <Stroke {...p}><path d="M12 2.5 4.5 5.5v6c0 4.8 3.2 8.3 7.5 10 4.3-1.7 7.5-5.2 7.5-10v-6L12 2.5Z" /><polyline points="8.6 12.2 11.2 14.8 15.6 10" /></Stroke>
);
export const CodeIcon: React.FC<IconProps> = (p) => (
  <Stroke {...p}><polyline points="16 18 22 12 16 6" /><polyline points="8 6 2 12 8 18" /></Stroke>
);
export const TerminalIcon: React.FC<IconProps> = (p) => (
  <Stroke {...p}><polyline points="4 17 10 11 4 5" /><line x1="12" y1="19" x2="20" y2="19" /></Stroke>
);
export const DatabaseIcon: React.FC<IconProps> = (p) => (
  <Stroke {...p}><ellipse cx="12" cy="5" rx="9" ry="3" /><path d="M21 12c0 1.66-4 3-9 3s-9-1.34-9-3" /><path d="M3 5v14c0 1.66 4 3 9 3s9-1.34 9-3V5" /></Stroke>
);
export const ServerIcon: React.FC<IconProps> = (p) => (
  <Stroke {...p}><rect x="2" y="2" width="20" height="8" rx="2" /><rect x="2" y="14" width="20" height="8" rx="2" /><line x1="6" y1="6" x2="6.01" y2="6" /><line x1="6" y1="18" x2="6.01" y2="18" /></Stroke>
);
export const LockIcon: React.FC<IconProps> = (p) => (
  <Stroke {...p}><rect x="3" y="11" width="18" height="11" rx="2" /><path d="M7 11V7a5 5 0 0 1 10 0v4" /></Stroke>
);
export const GlobeIcon: React.FC<IconProps> = (p) => (
  <Stroke {...p}><circle cx="12" cy="12" r="10" /><path d="M2 12h20" /><path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10Z" /></Stroke>
);
export const LayersIcon: React.FC<IconProps> = (p) => (
  <Stroke {...p}><polygon points="12 2 2 7 12 12 22 7 12 2" /><polyline points="2 17 12 22 22 17" /><polyline points="2 12 12 17 22 12" /></Stroke>
);
export const CloudIcon: React.FC<IconProps> = (p) => (
  <Stroke {...p}><path d="M17.5 19H9a7 7 0 1 1 6.71-9h1.79a4.5 4.5 0 1 1 0 9Z" /></Stroke>
);
export const BoxIcon: React.FC<IconProps> = (p) => (
  <Stroke {...p}><path d="M21 8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16V8Z" /><polyline points="3.29 7 12 12 20.71 7" /><line x1="12" y1="22" x2="12" y2="12" /></Stroke>
);
export const AlertIcon: React.FC<IconProps> = (p) => (
  <Stroke {...p}><path d="M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0Z" /><line x1="12" y1="9" x2="12" y2="13" /><line x1="12" y1="17" x2="12.01" y2="17" /></Stroke>
);
export const ArrowRightIcon: React.FC<IconProps> = (p) => (
  <Stroke {...p}><line x1="5" y1="12" x2="19" y2="12" /><polyline points="12 5 19 12 12 19" /></Stroke>
);
export const PlusIcon: React.FC<IconProps> = (p) => (
  <Stroke {...p}><line x1="12" y1="5" x2="12" y2="19" /><line x1="5" y1="12" x2="19" y2="12" /></Stroke>
);

// ---------------------------------------------------------------------------
// Name -> component registry, so content can reference icons as plain strings
// ---------------------------------------------------------------------------
type IconEntry = { C: React.FC<IconProps>; color?: string };

export const ICONS: Record<string, IconEntry> = {
  spotify: { C: SpotifyIcon, color: "#1ED760" },
  vscode: { C: VSCodeIcon, color: "#3AA0F5" },
  chrome: { C: ChromeIcon, color: "#F59E0B" },
  apple: { C: AppleIcon, color: "#111827" },
  linux: { C: LinuxIcon, color: "#111827" },
  windows: { C: WindowsIcon, color: "#2E5BFF" },
  note: { C: NoteIcon },
  download: { C: DownloadIcon },
  scroll: { C: ScrollIcon },
  cpu: { C: CpuIcon },
  bug: { C: BugIcon, color: "#EF4444" },
  bolt: { C: BoltIcon },
  check: { C: CheckIcon, color: "#10B981" },
  x: { C: XIcon, color: "#EF4444" },
  shield: { C: ShieldIcon },
  code: { C: CodeIcon },
  terminal: { C: TerminalIcon },
  database: { C: DatabaseIcon },
  server: { C: ServerIcon },
  lock: { C: LockIcon },
  globe: { C: GlobeIcon },
  layers: { C: LayersIcon },
  cloud: { C: CloudIcon },
  box: { C: BoxIcon },
  alert: { C: AlertIcon, color: "#EF4444" },
  arrow: { C: ArrowRightIcon },
  plus: { C: PlusIcon },
};

export const Icon: React.FC<{ name: string } & IconProps> = ({ name, size, color, style, className }) => {
  const entry = ICONS[name];
  if (!entry) return null;
  const { C: Comp, color: def } = entry;
  return <Comp size={size} color={color ?? def} style={style} className={className} />;
};
