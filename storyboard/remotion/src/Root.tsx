import React from "react";
import { Composition } from "remotion";
import { ElioStoryboard } from "./ElioStoryboard";
import timeline from "./resolved_timeline.json";

export const RemotionRoot: React.FC = () => {
  const fps = timeline.fps || 30;
  const durationInFrames = Math.max(1, Math.round(timeline.total_duration * fps));

  return (
    <Composition
      id="ElioStoryboard"
      component={ElioStoryboard}
      durationInFrames={durationInFrames}
      fps={fps}
      width={timeline.resolution.width}
      height={timeline.resolution.height}
    />
  );
};
