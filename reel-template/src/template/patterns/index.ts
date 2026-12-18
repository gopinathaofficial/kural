import type { FC } from "react";
import type { SceneT } from "../timeline";
import { TitlePattern } from "./TitlePattern";
import { ComparisonPattern } from "./ComparisonPattern";
import { ProcessBoxPattern } from "./ProcessBoxPattern";
import { ThreadsPattern } from "./ThreadsPattern";
import { RacePattern } from "./RacePattern";
import { IsolationPattern } from "./IsolationPattern";
import { KeyPointPattern } from "./KeyPointPattern";
import { BulletsPattern } from "./BulletsPattern";
import { CodePattern } from "./CodePattern";
import { CtaPattern } from "./CtaPattern";

export type PatternComponent = FC<{ scene: SceneT }>;

// The scene library. Add a new pattern component and register it here to
// make its `type` available to content authors.
export const PATTERNS: Record<string, PatternComponent> = {
  title: TitlePattern,
  comparison: ComparisonPattern,
  process: ProcessBoxPattern,
  threads: ThreadsPattern,
  race: RacePattern,
  isolation: IsolationPattern,
  keypoint: KeyPointPattern,
  bullets: BulletsPattern,
  code: CodePattern,
  cta: CtaPattern,
};
