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
import { DiagramPattern } from "./DiagramPattern";
import { StepsPattern } from "./StepsPattern";
import { StatPattern } from "./StatPattern";
import { TablePattern } from "./TablePattern";
import { QuizPattern } from "./QuizPattern";
import { TerminalPattern } from "./TerminalPattern";
import { ComplexityPattern } from "./ComplexityPattern";
import { CodeDiffPattern } from "./CodeDiffPattern";
import { MetaphorPattern } from "./MetaphorPattern";

export type PatternComponent = FC<{ scene: SceneT }>;

// The scene library. Add a new pattern component and register it here to
// make its `type` available to content authors. Keep server/catalog.ts in sync.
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
  diagram: DiagramPattern,
  steps: StepsPattern,
  stat: StatPattern,
  table: TablePattern,
  quiz: QuizPattern,
  terminal: TerminalPattern,
  complexity: ComplexityPattern,
  codeDiff: CodeDiffPattern,
  metaphor: MetaphorPattern,
};
