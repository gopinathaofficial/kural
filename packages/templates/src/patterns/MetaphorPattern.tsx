import gsap from "gsap";
import React, { useRef } from "react";
import { F } from "../fonts";
import { useSceneTimeline } from "../gsapScrub";
import * as M from "../primitives/metaphor";
import { C, E } from "../theme";
import { wordLocal, type SceneT } from "../timeline";

type Element = {
  id: string;
  kind:
    | "ball"
    | "dot"
    | "ring"
    | "curve"
    | "line"
    | "arrow"
    | "axis"
    | "box"
    | "bar"
    | "track"
    | "item"
    | "label"
    | "counter"
    | "grid";
  [key: string]: unknown;
};
type Move = {
  target: string;
  from?: Record<string, unknown>;
  to?: Record<string, unknown>;
  dur?: number;
  ease?: keyof typeof E;
  at?: number | string;
  stagger?: number;
  run?: "count";
  countFrom?: number;
  countTo?: number;
};
type Props = { title?: string; elements?: Element[]; moves?: Move[] };

const KIND: Record<Element["kind"], React.FC<Record<string, unknown> & { id: string }>> = {
  ball: M.Ball as React.FC<Record<string, unknown> & { id: string }>,
  dot: M.Dot as React.FC<Record<string, unknown> & { id: string }>,
  ring: M.Ring as React.FC<Record<string, unknown> & { id: string }>,
  curve: M.Curve as React.FC<Record<string, unknown> & { id: string }>,
  line: M.Line as React.FC<Record<string, unknown> & { id: string }>,
  arrow: M.Arrow as React.FC<Record<string, unknown> & { id: string }>,
  axis: M.Axis as React.FC<Record<string, unknown> & { id: string }>,
  box: M.Box as React.FC<Record<string, unknown> & { id: string }>,
  bar: M.Bar as React.FC<Record<string, unknown> & { id: string }>,
  track: M.Track as React.FC<Record<string, unknown> & { id: string }>,
  item: M.Item as React.FC<Record<string, unknown> & { id: string }>,
  label: M.Label as React.FC<Record<string, unknown> & { id: string }>,
  counter: M.Counter as React.FC<Record<string, unknown> & { id: string }>,
  grid: M.Grid as React.FC<Record<string, unknown> & { id: string }>,
};

function resolveAt(at: number | string | undefined, scene: SceneT): number {
  if (typeof at === "string" && at.startsWith("word:")) {
    return wordLocal(scene, at.slice(5)).start;
  }
  const n = Number(at ?? 0.1);
  return Number.isFinite(n) ? n : 0.1;
}

function easeOf(name: unknown): string {
  if (typeof name === "string" && name in E) return E[name as keyof typeof E];
  return E.out;
}

function tweenCounter(
  tl: gsap.core.Timeline,
  el: HTMLElement,
  from: number,
  to: number,
  at: number,
  dur: number,
  ease: string,
  decimals = 2,
) {
  const num = el.querySelector<HTMLElement>("[data-counter-value]");
  if (!num) return;
  const proxy = { v: from };
  tl.to(
    proxy,
    {
      v: to,
      duration: dur,
      ease,
      onUpdate: () => {
        num.textContent = proxy.v.toFixed(decimals);
      },
    },
    at,
  );
}

function wrapperHosts(nodes: HTMLElement[]): HTMLElement[] {
  return nodes.filter((el) => !el.parentElement?.closest("[data-el]"));
}

export const MetaphorPattern: React.FC<{ scene: SceneT }> = ({ scene }) => {
  const p = scene as unknown as Props;
  const scope = useRef<HTMLDivElement>(null);
  const elements = Array.isArray(p.elements) ? p.elements : [];
  const moves = Array.isArray(p.moves) ? p.moves : [];
  const title = typeof p.title === "string" ? p.title : "";

  useSceneTimeline(scope, scene.duration, (tl, q) => {
    if (title) {
      tl.fromTo(
        q('[data-anim="title"]'),
        { opacity: 0, y: 20 },
        { opacity: 1, y: 0, duration: 0.4, ease: E.out },
        0.1,
      );
    }
    for (const move of moves) {
      if (!move?.target) continue;
      const hosts = wrapperHosts(q('[data-el="' + move.target + '"]'));
      if (!hosts.length) continue;
      const cells = hosts.flatMap((host) => Array.from(host.querySelectorAll<HTMLElement>("[data-grid-cell]")));
      const targets = cells.length ? cells : hosts;
      const durN = Number(move.dur ?? 0.5);
      const dur = Number.isFinite(durN) ? durN : 0.5;
      const ease = easeOf(move.ease);
      const at = resolveAt(move.at, scene);
      const stagger = move.stagger;
      if (move.run === "count") {
        const from = Number(move.countFrom ?? 0);
        const to = Number(move.countTo ?? 0);
        tweenCounter(
          tl,
          hosts[0],
          Number.isFinite(from) ? from : 0,
          Number.isFinite(to) ? to : 0,
          at,
          dur,
          ease,
        );
        continue;
      }
      const vars: gsap.TweenVars = { ...(move.to ?? {}), duration: dur, ease };
      if (stagger != null) vars.stagger = stagger;
      if (move.from) {
        tl.fromTo(targets, move.from as gsap.TweenVars, vars, at);
      } else {
        tl.to(targets, vars, at);
      }
    }
  });

  return (
    <div ref={scope} style={{ position: "absolute", inset: 0 }}>
      {title ? (
        <div
          data-anim="title"
          style={{
            position: "absolute",
            top: 300,
            left: 0,
            right: 0,
            textAlign: "center",
            fontFamily: F.display,
            fontWeight: 700,
            fontSize: 52,
            color: C.ink,
            opacity: 0,
          }}
        >
          {title}
        </div>
      ) : null}
      {elements.map((element, index) => {
        const id = typeof element?.id === "string" ? element.id.trim() : "";
        if (!id) return null;
        const Comp = KIND[element.kind];
        if (!Comp) return null;
        return (
          <div key={`${id}-${index}`} data-el={id} style={{ position: "absolute", inset: 0, opacity: 0 }}>
            <Comp {...element} id={id} />
          </div>
        );
      })}
    </div>
  );
};
