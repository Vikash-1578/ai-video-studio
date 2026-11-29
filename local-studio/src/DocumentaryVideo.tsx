import React from 'react';
import {
  AbsoluteFill,
  Audio,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from 'remotion';
import {
  CalloutItem,
  CinematicFilmOverlay,
  DynamicBeatBackdrop,
  KineticHookOverlay,
  VoxCalloutOverlay,
} from './ProVisuals';
import type { WordItem } from './ShortsVideo';

const WORDS_PER_LINE = 5;

export const DocumentaryVideo: React.FC<{
  words: WordItem[];
  hasBgMusic?: boolean;
  hasSfx?: boolean;
  hookTitle?: string;
  callouts?: CalloutItem[];
}> = ({ words, hasBgMusic = false, hasSfx = false, hookTitle = '', callouts = [] }) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const currentTime = frame / fps;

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

      {/* 2.5s Dynamic Beat Cuts with TransitionSeries + Zoom Blur */}
      <DynamicBeatBackdrop hasSfx={hasSfx} />

      {/* Subtle Dark Vignette + Film Grain + Lower-Third Readability Gradient */}
      <CinematicFilmOverlay idPrefix="doc" />
      <KineticHookOverlay hookTitle={hookTitle} hasSfx={hasSfx} />
      <VoxCalloutOverlay callouts={callouts} hasSfx={hasSfx} />
      <AbsoluteFill
        style={{
          background:
            'linear-gradient(180deg, rgba(0,0,0,0) 62%, rgba(0,0,0,0.74) 100%)',
          pointerEvents: 'none',
        }}
      />

      {/* Bottom Lower-Third Cinematic Subtitle Bar with Moving Pill */}
      {activeChunk.length > 0 && (
        <div
          style={{
            position: 'absolute',
            bottom: 64,
            left: 0,
            right: 0,
            display: 'flex',
            justifyContent: 'center',
            padding: '0 100px',
            zIndex: 10,
          }}
        >
          <div
            style={{
              display: 'inline-flex',
              flexWrap: 'wrap',
              justifyContent: 'center',
              alignItems: 'center',
              gap: '24px',
              maxWidth: 1540,
              padding: '16px 34px',
              borderRadius: 14,
              backgroundColor: 'rgba(10, 15, 28, 0.82)',
              border: '1px solid rgba(255, 255, 255, 0.14)',
              borderLeft: '4px solid #38bdf8',
              boxShadow: '0 14px 40px rgba(0, 0, 0, 0.6)',
              textAlign: 'center',
            }}
          >
            {activeChunk.map((item, idx) => {
              const isActive =
                currentTime >= item.start && currentTime <= item.end + 0.08;
              const pop = spring({
                frame: isActive ? Math.max(0, frame - Math.floor(item.start * fps)) : 0,
                fps,
                config: { damping: 14, stiffness: 220 },
              });
              const scale = isActive ? interpolate(pop, [0, 1], [1, 1.07]) : 1;

              return (
                <span
                  key={`${item.word}-${idx}`}
                  style={{
                    display: 'inline-block',
                    fontSize: 40,
                    fontWeight: isActive ? 800 : 600,
                    lineHeight: 1.25,
                    letterSpacing: 0.3,
                    borderRadius: 14,
                    padding: isActive ? '4px 16px' : '4px 6px',
                    backgroundColor: isActive ? '#facc15' : 'transparent',
                    color: isActive ? '#090d16' : '#f1f5f9',
                    boxShadow: isActive
                      ? '0 0 20px rgba(250,204,21,0.45), 0 4px 14px rgba(0,0,0,0.55)'
                      : 'none',
                    textShadow: isActive ? 'none' : '0 2px 6px rgba(0, 0, 0, 0.85)',
                    transform: `scale(${scale})`,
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
