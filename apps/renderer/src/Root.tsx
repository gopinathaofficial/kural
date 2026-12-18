import React from "react";
import { Composition } from "remotion";
import { Reel } from "./Reel";
import { TL } from "./template/timeline";

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="Reel"
      component={Reel}
      durationInFrames={TL.totalFrames}
      fps={TL.fps}
      width={TL.width}
      height={TL.height}
    />
  );
};
