import React from "react";
import type { CameraMoveT, WorldKit, WorldT } from "../cinema/types";
import type { SceneT } from "../timeline";
import { TerrainWorld } from "./TerrainWorld";
import { CorridorWorld, FieldWorld, NetworkWorld, OrbitWorld, StackWorld } from "./kits";

export type WorldProps = { scene: SceneT; world: WorldT; camera?: CameraMoveT[] };

/** Kit registry. Keys must match WorldKit in cinema/types.ts. */
export const WORLDS: Partial<Record<WorldKit, React.FC<WorldProps>>> = {
  terrain: TerrainWorld,
  network: NetworkWorld,
  field: FieldWorld,
  corridor: CorridorWorld,
  stack: StackWorld,
  orbit: OrbitWorld,
};

export const WORLD_KITS: WorldKit[] = ["terrain", "network", "field", "corridor", "stack", "orbit"];
