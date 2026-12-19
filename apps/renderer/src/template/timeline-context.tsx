import React, { createContext, useContext } from "react";
import type { TimelineT } from "./timeline";

const TimelineContext = createContext<TimelineT | null>(null);

/** Timeline for the current composition. Fed from inputProps so concurrent jobs never share state. */
export const TimelineProvider: React.FC<{ timeline: TimelineT; children: React.ReactNode }> = ({
  timeline,
  children,
}) => <TimelineContext.Provider value={timeline}>{children}</TimelineContext.Provider>;

export function useTimeline(): TimelineT {
  const tl = useContext(TimelineContext);
  if (!tl) throw new Error("Reel is missing timeline inputProps");
  return tl;
}
