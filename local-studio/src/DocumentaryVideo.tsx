import React from 'react';
import {
  AbsoluteFill,
  Audio,
  Img,
  Sequence,
  interpolate,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from 'remotion';
import type { WordItem } from './ShortsVideo';

const SCENES = ['scene_1.png', 'scene_2.png', 'scene_3.png'];
const TRANSITION_FRAMES = 18;
const WORDS_PER_LINE = 5;

interface PanPreset {
  scaleFrom: number;
  scaleTo: number;
  xFrom: number;
  xTo: number;
  yFrom: number;
  yTo: number;
}

const PAN_PRESETS: PanPreset[] = [
  { scaleFrom: 1.08, scaleTo: 1.16, xFrom: -1.8, xTo: 1.8, yFrom: 0.8, yTo: -0.8 },
  { scaleFrom: 1.15, scaleTo: 1.08, xFrom: 1.8, xTo: -1.8, yFrom: -0.6, yTo: 0.8 },
  { scaleFrom: 1.08, scaleTo: 1.17, xFrom: -1.2, xTo: 1.4, yFrom: -1.0, yTo: 1.0 },
];

const DocumentaryScene: React.FC<{
  src: string;
  duration: number;
  index: number;
}> = ({ src, duration, index }) => {
  const frame = useCurrentFrame();
  const preset = PAN_PRESETS[index % PAN_PRESETS.length];

  const scale = interpolate(frame, [0, duration], [preset.scaleFrom, preset.scaleTo], {
    extrapolateRight: 'clamp',
  });
  const translateX = interpolate(frame, [0, duration], [preset.xFrom, preset.xTo], {
    extrapolateRight: 'clamp',
  });
  const translateY = interpolate(frame, [0, duration], [preset.yFrom, preset.yTo], {
    extrapolateRight: 'clamp',
  });
  const opacity =
    index === 0
      ? 1
      : interpolate(frame, [0, TRANSITION_FRAMES], [0, 1], {
          extrapolateRight: 'clamp',
        });

  return (
    <AbsoluteFill style={{ opacity }}>
      <Img
        src={staticFile(src)}
        style={{
          width: '100%',
          height: '100%',
          objectFit: 'cover',
          transform: `scale(${scale}) translate(${translateX}%, ${translateY}%)`,
        }}
      />
    </AbsoluteFill>
  );
};

export const DocumentaryVideo: React.FC<{
  words: WordItem[];
  hasBgMusic?: boolean;
}> = ({ words, hasBgMusic = false }) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const currentTime = frame / fps;

  const sceneDuration = Math.ceil(durationInFrames / SCENES.length);

  const chunks: WordItem[][] = [];
  for (let i = 0; i < words.length; i += WORDS_PER_LINE) {
    chunks.push(words.slice(i, i + WORDS_PER_LINE));
  }

  const activeChunk =
    chunks.find((chunk) => {
      const first = chunk[0]?.start ?? 0;
      const last = chunk[chunk.length - 1]?.end ?? 0;
      return currentTime >= first - 0.15 && currentTime <= last + 0.25;
    }) ||
    chunks[chunks.length - 1] ||
    [];

  const progress = interpolate(frame, [0, durationInFrames], [0, 100], {
    extrapolateRight: 'clamp',
  });

  return (
    <AbsoluteFill
      style={{
        backgroundColor: '#060911',
        fontFamily: 'system-ui, -apple-system, BlinkMacSystemFont, sans-serif',
        overflow: 'hidden',
      }}
    >
      <Audio src={staticFile('voiceover.mp3')} />
      {hasBgMusic && <Audio src={staticFile('bg_music.mp3')} volume={0.14} loop />}

      {/* Widescreen Ken Burns Zoom + Pan Scenes */}
      {SCENES.map((src, index) => {
        const overlap = index > 0 ? TRANSITION_FRAMES : 0;
        const from = Math.max(0, index * sceneDuration - overlap);
        const duration = sceneDuration + overlap;
        return (
          <Sequence key={src} from={from} durationInFrames={duration}>
            <DocumentaryScene src={src} duration={duration} index={index} />
          </Sequence>
        );
      })}

      {/* Subtle Dark Vignette + Lower-Third Readability Gradient */}
      <AbsoluteFill
        style={{
          background:
            'radial-gradient(ellipse at center, rgba(0,0,0,0.06) 45%, rgba(0,0,0,0.65) 100%)',
          pointerEvents: 'none',
        }}
      />
      <AbsoluteFill
        style={{
          background:
            'linear-gradient(180deg, rgba(0,0,0,0) 62%, rgba(0,0,0,0.72) 100%)',
          pointerEvents: 'none',
        }}
      />

      {/* Bottom Lower-Third Cinematic Subtitle Bar */}
      {activeChunk.length > 0 && (
        <div
          style={{
            position: 'absolute',
            bottom: 64,
            left: 0,
            right: 0,
            display: 'flex',
            justifyContent: 'center',
            padding: '0 120px',
            zIndex: 10,
          }}
        >
          <div
            style={{
              display: 'inline-flex',
              flexWrap: 'wrap',
              justifyContent: 'center',
              alignItems: 'center',
              gap: '14px',
              maxWidth: 1480,
              padding: '18px 36px',
              borderRadius: 10,
              backgroundColor: 'rgba(10, 15, 28, 0.8)',
              border: '1px solid rgba(255, 255, 255, 0.14)',
              borderLeft: '4px solid #38bdf8',
              boxShadow: '0 14px 40px rgba(0, 0, 0, 0.6)',
              textAlign: 'center',
            }}
          >
            {activeChunk.map((item, idx) => {
              const isActive =
                currentTime >= item.start && currentTime <= item.end + 0.08;

              return (
                <span
                  key={`${item.word}-${idx}`}
                  style={{
                    fontSize: 42,
                    fontWeight: isActive ? 800 : 600,
                    lineHeight: 1.3,
                    letterSpacing: 0.3,
                    color: isActive ? '#facc15' : '#f1f5f9',
                    textShadow: isActive
                      ? '0 0 18px rgba(250, 204, 21, 0.45), 0 2px 8px rgba(0, 0, 0, 0.9)'
                      : '0 2px 6px rgba(0, 0, 0, 0.85)',
                  }}
                >
                  {item.word}
                </span>
              );
            })}
          </div>
        </div>
      )}

      {/* Subtle Bottom Timeline Progress */}
      <div
        style={{
          position: 'absolute',
          bottom: 0,
          left: 0,
          width: '100%',
          height: 5,
          backgroundColor: 'rgba(255, 255, 255, 0.12)',
          zIndex: 10,
        }}
      >
        <div
          style={{
            width: `${progress}%`,
            height: '100%',
            background: 'linear-gradient(90deg, #38bdf8, #facc15)',
          }}
        />
      </div>
    </AbsoluteFill>
  );
};
