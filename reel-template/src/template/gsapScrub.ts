import { useLayoutEffect, useRef, type RefObject } from "react";
import { useCurrentFrame, useVideoConfig } from "remotion";
import { gsap } from "gsap";

export type Q = (selector: string) => HTMLElement[];

/**
 * Builds a paused GSAP timeline once per scene and scrubs it to the current Remotion frame.
 * `build(tl, q, durationSeconds)` is called once on mount; `q` scopes selectors to `scope`.
 */
export function useSceneTimeline(
  scope: RefObject<HTMLDivElement | null>,
  duration: number,
  build: (tl: gsap.core.Timeline, q: Q, duration: number) => void,
) {
  const tlRef = useRef<gsap.core.Timeline | null>(null);
  const buildRef = useRef(build);
  buildRef.current = build;

  useLayoutEffect(() => {
    const root = scope.current;
    if (!root) return;
    const tl = gsap.timeline({ paused: true });
    const q: Q = (sel) => Array.from(root.querySelectorAll<HTMLElement>(sel));
    buildRef.current(tl, q, duration);
    tl.time(0, false);
    tlRef.current = tl;
    return () => {
      tl.kill();
      tlRef.current = null;
    };
  }, [scope, duration]);

  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  useLayoutEffect(() => {
    const tl = tlRef.current;
    if (!tl) return;
    const t = Math.max(0, frame / fps);
    const max = Math.max(duration, tl.duration());
    tl.time(Math.min(t, max), false);
  });

  return tlRef;
}
