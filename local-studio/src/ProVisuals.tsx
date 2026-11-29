import React from 'react';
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
} from 'remotion';
import { TransitionSeries, springTiming } from '@remotion/transitions';
import { fade } from '@remotion/transitions/fade';
import { slide } from '@remotion/transitions/slide';

export type CalloutItem = {
  label: string;
  value: string;
};

const SCENES = ['scene_1.png', 'scene_2.png', 'scene_3.png'];
const BEAT_FRAMES = 75; // 2.5s at 30fps
const TRANSITION_FRAMES = 12;

type MotionType = 'zoom-in' | 'pan-left' | 'zoom-out' | 'pan-right';
const MOTIONS: MotionType[] = ['zoom-in', 'pan-left', 'zoom-out', 'pan-right'];

const BeatClip: React.FC<{
  src: string;
  duration: number;
  motion: MotionType;
}> = ({ src, duration, motion }) => {
  const frame = useCurrentFrame();

  let scale = 1.1;
  let tx = 0;

  if (motion === 'zoom-in') {
    scale = interpolate(frame, [0, duration], [1.06, 1.18], { extrapolateRight: 'clamp' });
  } else if (motion === 'zoom-out') {
    scale = interpolate(frame, [0, duration], [1.18, 1.06], { extrapolateRight: 'clamp' });
  } else if (motion === 'pan-left') {
    scale = 1.14;
    tx = interpolate(frame, [0, duration], [2.2, -2.2], { extrapolateRight: 'clamp' });
  } else {
    scale = 1.14;
    tx = interpolate(frame, [0, duration], [-2.2, 2.2], { extrapolateRight: 'clamp' });
  }

  const blurIn = interpolate(frame, [0, 6], [4, 0], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });
  const blurOut = interpolate(frame, [Math.max(0, duration - 6), duration], [0, 4], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });
  const blurPx = Math.max(blurIn, blurOut);

  return (
    <AbsoluteFill style={{ overflow: 'hidden' }}>
      <Img
        src={staticFile(src)}
        style={{
          width: '100%',
          height: '100%',
          objectFit: 'cover',
          transform: `scale(${scale}) translateX(${tx}%)`,
          filter: blurPx > 0.05 ? `blur(${blurPx.toFixed(2)}px)` : undefined,
        }}
      />
    </AbsoluteFill>
  );
};

export const DynamicBeatBackdrop: React.FC<{ hasSfx?: boolean }> = ({
  hasSfx = false,
}) => {
  const { durationInFrames } = useVideoConfig();
  const numBeats = Math.max(1, Math.ceil(durationInFrames / BEAT_FRAMES));
  const seqDuration = BEAT_FRAMES + TRANSITION_FRAMES;

  return (
    <>
      <TransitionSeries>
        {Array.from({ length: numBeats }).map((_, idx) => {
          const src = SCENES[idx % SCENES.length];
          const motion = MOTIONS[idx % MOTIONS.length];
          const timing = springTiming({
            config: { damping: 200 },
            durationInFrames: TRANSITION_FRAMES,
          });

          return (
            <React.Fragment key={`beat-${idx}`}>
              <TransitionSeries.Sequence durationInFrames={seqDuration}>
                <BeatClip src={src} duration={seqDuration} motion={motion} />
              </TransitionSeries.Sequence>
              {idx < numBeats - 1 && (
                <TransitionSeries.Transition
                  presentation={
                    idx % 2 === 0
                      ? slide({ direction: idx % 4 === 0 ? 'from-right' : 'from-left' })
                      : fade()
                  }
                  timing={timing}
                />
              )}
            </React.Fragment>
          );
        })}
      </TransitionSeries>

      {hasSfx &&
        Array.from({ length: Math.max(0, numBeats - 1) }).map((_, idx) => (
          <Sequence
            key={`whoosh-${idx}`}
            from={Math.max(0, (idx + 1) * BEAT_FRAMES - 4)}
            durationInFrames={15}
          >
            <Audio src={staticFile('sfx/whoosh.mp3')} volume={0.2} />
          </Sequence>
        ))}
    </>
  );
};

export const CinematicFilmOverlay: React.FC<{ idPrefix: string }> = ({ idPrefix }) => {
  const frame = useCurrentFrame();
  const filterId = `${idPrefix}-film-grain`;

  return (
    <>
      {/* Subtle Dark Vignette */}
      <AbsoluteFill
        style={{
          background:
            'radial-gradient(ellipse at center, rgba(0,0,0,0.08) 42%, rgba(0,0,0,0.7) 100%)',
          pointerEvents: 'none',
        }}
      />
      {/* Low-Opacity Animated Film Grain SVG Overlay */}
      <AbsoluteFill
        style={{
          opacity: 0.04,
          mixBlendMode: 'overlay',
          pointerEvents: 'none',
        }}
      >
        <svg width="100%" height="100%">
          <filter id={filterId}>
            <feTurbulence
              type="fractalNoise"
              baseFrequency="0.8"
              numOctaves="3"
              seed={frame % 12}
            />
          </filter>
          <rect width="100%" height="100%" filter={`url(#${filterId})`} />
        </svg>
      </AbsoluteFill>
    </>
  );
};

export const KineticHookOverlay: React.FC<{
  hookTitle?: string;
  isVertical?: boolean;
  hasSfx?: boolean;
}> = ({ hookTitle, isVertical = false, hasSfx = false }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  if (!hookTitle || !hookTitle.trim()) {
    return null;
  }

  const popSfx = hasSfx ? (
    <Sequence durationInFrames={12}>
      <Audio src={staticFile('sfx/pop.mp3')} volume={0.28} />
    </Sequence>
  ) : null;

  if (frame >= 60) {
    return popSfx;
  }

  const slam = spring({
    frame,
    fps,
    config: { damping: 12, stiffness: 220 },
  });
  const scale = interpolate(slam, [0, 1], [1.32, 1]);
  const translateY = interpolate(slam, [0, 1], [-22, 0]);
  const blurPx = interpolate(frame, [0, 10], [10, 0], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });
  const opacity = interpolate(frame, [0, 6, 50, 60], [0, 1, 1, 0], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });

  return (
    <>
      {popSfx}
      <div
        style={{
          position: 'absolute',
          top: isVertical ? 220 : 68,
          left: 0,
          right: 0,
          display: 'flex',
          justifyContent: 'center',
          padding: isVertical ? '0 56px' : '0 140px',
          zIndex: 15,
          pointerEvents: 'none',
          opacity,
        }}
      >
        <div
          style={{
            padding: isVertical ? '20px 34px' : '16px 36px',
            borderRadius: 18,
            backgroundColor: 'rgba(10, 15, 28, 0.78)',
            backdropFilter: 'blur(12px)',
            border: '1px solid rgba(250, 204, 21, 0.5)',
            boxShadow: '0 18px 46px rgba(0, 0, 0, 0.65)',
            textAlign: 'center',
            transform: `translateY(${translateY}px) scale(${scale})`,
            filter: blurPx > 0.05 ? `blur(${blurPx.toFixed(2)}px)` : undefined,
          }}
        >
          <div
            style={{
              fontSize: isVertical ? 54 : 46,
              fontWeight: 900,
              letterSpacing: 1,
              lineHeight: 1.15,
              textTransform: 'uppercase',
              color: '#facc15',
              textShadow: '0 4px 18px rgba(0, 0, 0, 0.85)',
            }}
          >
            {hookTitle}
          </div>
        </div>
      </div>
    </>
  );
};

export const VoxCalloutOverlay: React.FC<{
  callouts?: CalloutItem[];
  isVertical?: boolean;
  hasSfx?: boolean;
}> = ({ callouts, isVertical = false, hasSfx = false }) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();

  if (!callouts || callouts.length === 0) {
    return null;
  }

  const calloutDuration = 75;
  const count = callouts.length;

  return (
    <>
      {callouts.map((item, idx) => {
        const fraction =
          count === 1
            ? 0.45
            : count === 2
              ? idx === 0
                ? 0.3
                : 0.65
              : 0.26 + (idx * 0.48) / (count - 1);
        const startFrame = Math.floor(durationInFrames * fraction);
        const localFrame = frame - startFrame;

        const popSfx = hasSfx ? (
          <Sequence from={startFrame} durationInFrames={12}>
            <Audio src={staticFile('sfx/pop.mp3')} volume={0.28} />
          </Sequence>
        ) : null;

        if (localFrame < 0 || localFrame >= calloutDuration) {
          return <React.Fragment key={`${item.label}-${idx}`}>{popSfx}</React.Fragment>;
        }

        // 12fps stepped stutter animation
        const steppedFrame = Math.floor(localFrame / 2.5) * 2.5;
        const enterProgress = interpolate(steppedFrame, [0, 10], [0, 1], {
          extrapolateLeft: 'clamp',
          extrapolateRight: 'clamp',
        });
        const sweepWidth = interpolate(steppedFrame, [4, 22], [0, 100], {
          extrapolateLeft: 'clamp',
          extrapolateRight: 'clamp',
        });
        const exitOpacity = interpolate(
          localFrame,
          [calloutDuration - 10, calloutDuration],
          [1, 0],
          { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' }
        );
        const translateY = interpolate(enterProgress, [0, 1], [18, 0]);

        return (
          <React.Fragment key={`${item.label}-${idx}`}>
            {popSfx}
            <div
              style={{
                position: 'absolute',
                top: isVertical ? 410 : 90,
                right: isVertical ? undefined : 72,
                left: isVertical ? '50%' : undefined,
                transform: isVertical
                  ? `translate(-50%, ${translateY}px)`
                  : `translateY(${translateY}px)`,
                opacity: Math.min(enterProgress, exitOpacity),
                zIndex: 14,
                pointerEvents: 'none',
              }}
            >
              <div
                style={{
                  minWidth: isVertical ? 380 : 300,
                  padding: '16px 24px',
                  borderRadius: 12,
                  backgroundColor: 'rgba(9, 13, 22, 0.88)',
                  border: '1px solid rgba(255, 255, 255, 0.16)',
                  borderLeft: '5px solid #facc15',
                  boxShadow: '0 16px 38px rgba(0, 0, 0, 0.65)',
                }}
              >
                <div
                  style={{
                    fontSize: isVertical ? 22 : 17,
                    fontWeight: 800,
                    letterSpacing: 2.2,
                    textTransform: 'uppercase',
                    color: '#94a3b8',
                    marginBottom: 6,
                  }}
                >
                  {item.label}
                </div>
                <div
                  style={{
                    position: 'relative',
                    display: 'inline-block',
                    padding: '2px 8px',
                  }}
                >
                  {/* Animated Yellow Vox Highlighter Sweep */}
                  <div
                    style={{
                      position: 'absolute',
                      left: 0,
                      top: 0,
                      bottom: 0,
                      width: `${sweepWidth}%`,
                      backgroundColor: '#facc15',
                      borderRadius: 6,
                      zIndex: 0,
                    }}
                  />
                  <span
                    style={{
                      position: 'relative',
                      zIndex: 1,
                      fontSize: isVertical ? 44 : 36,
                      fontWeight: 900,
                      color: sweepWidth > 45 ? '#090d16' : '#ffffff',
                    }}
                  >
                    {item.value}
                  </span>
                </div>
              </div>
            </div>
          </React.Fragment>
        );
      })}
    </>
  );
};
