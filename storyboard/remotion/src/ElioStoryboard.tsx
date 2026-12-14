import React from "react";
import {
  AbsoluteFill,
  Audio,
  Img,
  Sequence,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import timeline from "./resolved_timeline.json";

interface ResolvedShot {
  shot_id: string;
  scene: string;
  start_sec: number;
  end_sec: number;
  duration: number;
  camera_motion: string;
  zoom_intensity: number;
  dialogue: string;
}

const SHOTS: ResolvedShot[] = timeline.shots;

const ShotView: React.FC<{ shot: ResolvedShot }> = ({ shot }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const totalFrames = Math.max(1, Math.round(shot.duration * fps));
  const progress = Math.min(1, frame / totalFrames);

  let scale = 1;
  let translateX = 0;
  let translateY = 0;
  const intensity = shot.zoom_intensity || 1.12;

  if (shot.camera_motion === "zoom_in") {
    scale = interpolate(progress, [0, 1], [1, intensity]);
  } else if (shot.camera_motion === "zoom_out") {
    scale = interpolate(progress, [0, 1], [intensity, 1]);
  } else if (shot.camera_motion === "pan_right") {
    scale = intensity;
    translateX = interpolate(progress, [0, 1], [30, -30]);
  } else if (shot.camera_motion === "pan_left") {
    scale = intensity;
    translateX = interpolate(progress, [0, 1], [-30, 30]);
  } else if (shot.camera_motion === "tilt_down") {
    scale = intensity;
    translateY = interpolate(progress, [0, 1], [35, -35]);
  } else if (shot.camera_motion === "tilt_up") {
    scale = intensity;
    translateY = interpolate(progress, [0, 1], [-35, 35]);
  }

  const captionPop = spring({
    frame,
    fps,
    config: { damping: 14, stiffness: 160, mass: 0.7 },
  });

  const panelUrl = staticFile(`active/panels/${shot.shot_id}.png`);

  return (
    <AbsoluteFill style={{ backgroundColor: "#0b1020", overflow: "hidden" }}>
      <Img
        src={panelUrl}
        style={{
          position: "absolute",
          inset: -60,
          width: "calc(100% + 120px)",
          height: "calc(100% + 120px)",
          objectFit: "cover",
          filter: "blur(36px) brightness(0.45)",
        }}
      />

      <AbsoluteFill style={{ justifyContent: "center", alignItems: "center" }}>
        <Img
          src={panelUrl}
          style={{
            width: "100%",
            height: "100%",
            objectFit: "cover",
            transform: `scale(${scale}) translate(${translateX}px, ${translateY}px)`,
          }}
        />
      </AbsoluteFill>

      {shot.dialogue ? (
        <div
          style={{
            position: "absolute",
            bottom: 0,
            left: 0,
            right: 0,
            padding: "120px 44px 96px",
            background: "linear-gradient(0deg, rgba(8,12,24,0.88) 0%, rgba(8,12,24,0) 100%)",
            display: "flex",
            justifyContent: "center",
          }}
        >
          <div
            style={{
              transform: `translateY(${interpolate(captionPop, [0, 1], [28, 0])}px) scale(${interpolate(captionPop, [0, 1], [0.94, 1])})`,
              opacity: captionPop,
              background: "rgba(15, 23, 42, 0.85)",
              border: "2px solid rgba(255, 214, 92, 0.65)",
              borderRadius: 24,
              padding: "22px 32px",
              color: "#ffffff",
              fontFamily: "system-ui, -apple-system, sans-serif",
              fontWeight: 700,
              fontSize: 44,
              lineHeight: 1.28,
              textAlign: "center",
              boxShadow: "0 14px 36px rgba(0,0,0,0.45)",
            }}
          >
            {shot.dialogue}
          </div>
        </div>
      ) : null}
    </AbsoluteFill>
  );
};

export const ElioStoryboard: React.FC = () => {
  const { fps } = useVideoConfig();

  return (
    <AbsoluteFill style={{ backgroundColor: "#000" }}>
      <Audio src={staticFile("active/mix_final.wav")} />
      {SHOTS.map((shot) => {
        const from = Math.round(shot.start_sec * fps);
        const durationInFrames = Math.max(1, Math.round(shot.duration * fps));
        return (
          <Sequence key={shot.shot_id} from={from} durationInFrames={durationInFrames}>
            <ShotView shot={shot} />
          </Sequence>
        );
      })}
    </AbsoluteFill>
  );
};
