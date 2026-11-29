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

export interface WordItem {
  word: string;
  start: number;
  end: number;
}

export const ShortsVideo: React.FC<{
  words: WordItem[];
  hasBgMusic?: boolean;
  hasSfx?: boolean;
  hookTitle?: string;
  callouts?: CalloutItem[];
}> = ({ words, hasBgMusic = false, hasSfx = false, hookTitle = '', callouts = [] }) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const currentTime = frame / fps;

  const chunkSize = 3;
  const chunks: WordItem[][] = [];
  for (let i = 0; i < words.length; i += chunkSize) {
    chunks.push(words.slice(i, i + chunkSize));
  }

  const activeChunk =
    chunks.find((chunk) => {
      const first = chunk[0]?.start ?? 0;
      const last = chunk[chunk.length - 1]?.end ?? 0;
      return currentTime >= first - 0.15 && currentTime <= last + 0.25;
    }) || chunks[chunks.length - 1] || [];

  const progress = interpolate(frame, [0, durationInFrames], [0, 100], {
    extrapolateRight: 'clamp',
  });

  return (
    <AbsoluteFill
      style={{
        backgroundColor: '#090d16',
        justifyContent: 'center',
        alignItems: 'center',
        fontFamily: 'system-ui, -apple-system, sans-serif',
        overflow: 'hidden',
      }}
    >
      <Audio src={staticFile('voiceover.mp3')} />
      {hasBgMusic && <Audio src={staticFile('bg_music.mp3')} volume={0.14} loop />}

      {/* 2.5s Dynamic Beat Cuts with TransitionSeries + Zoom Blur */}
      <DynamicBeatBackdrop hasSfx={hasSfx} />

      {/* Dark Cinematic Gradient + Vignette + Animated Film Grain */}
      <AbsoluteFill
        style={{
          background:
            'linear-gradient(180deg, rgba(0,0,0,0.45) 0%, rgba(0,0,0,0.22) 45%, rgba(0,0,0,0.78) 100%)',
          pointerEvents: 'none',
        }}
      />
      <CinematicFilmOverlay idPrefix="shorts" />
      <KineticHookOverlay hookTitle={hookTitle} isVertical hasSfx={hasSfx} />
      <VoxCalloutOverlay callouts={callouts} isVertical hasSfx={hasSfx} />

      {/* Top Badge */}
      <div
        style={{
          position: 'absolute',
          top: 110,
          padding: '12px 28px',
          borderRadius: 999,
          border: '1px solid rgba(56,189,248,0.5)',
          backgroundColor: 'rgba(15,23,42,0.75)',
          color: '#38bdf8',
          fontSize: 28,
          fontWeight: 700,
          letterSpacing: 3,
          zIndex: 10,
        }}
      >
        AI VIDEO STUDIO
      </div>

      {/* Moving Pill Word-by-Word Captions */}
      <div
        style={{
          position: 'absolute',
          bottom: 240,
          display: 'flex',
          flexWrap: 'wrap',
          justifyContent: 'center',
          alignItems: 'center',
          gap: '24px',
          padding: '0 60px',
          textAlign: 'center',
          zIndex: 10,
        }}
      >
        {activeChunk.map((item, idx) => {
          const isActive = currentTime >= item.start && currentTime <= item.end + 0.08;
          const pop = spring({
            frame: isActive ? Math.max(0, frame - Math.floor(item.start * fps)) : 0,
            fps,
            config: { damping: 14, stiffness: 220 },
          });
          const scale = isActive ? interpolate(pop, [0, 1], [1, 1.08]) : 1;

          return (
            <span
              key={`${item.word}-${idx}`}
              style={{
                display: 'inline-block',
                fontSize: 72,
                fontWeight: 900,
                borderRadius: 14,
                padding: isActive ? '4px 16px' : '4px 6px',
                backgroundColor: isActive ? '#facc15' : 'transparent',
                color: isActive ? '#090d16' : '#ffffff',
                boxShadow: isActive
                  ? '0 0 26px rgba(250,204,21,0.55), 0 6px 18px rgba(0,0,0,0.65)'
                  : 'none',
                textShadow: isActive ? 'none' : '0 6px 20px rgba(0,0,0,0.95)',
                transform: `scale(${scale})`,
              }}
            >
              {item.word}
            </span>
          );
        })}
      </div>

      {/* Bottom Progress Bar */}
      <div
        style={{
          position: 'absolute',
          bottom: 90,
          width: '80%',
          height: 10,
          borderRadius: 999,
          backgroundColor: 'rgba(255,255,255,0.2)',
          overflow: 'hidden',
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
