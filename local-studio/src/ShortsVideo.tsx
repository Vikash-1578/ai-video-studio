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

export interface WordItem {
  word: string;
  start: number;
  end: number;
}

const SCENES = ['scene_1.png', 'scene_2.png', 'scene_3.png'];

const SceneClip: React.FC<{ src: string; duration: number }> = ({ src, duration }) => {
  const frame = useCurrentFrame();
  const scale = interpolate(frame, [0, duration], [1, 1.12], { extrapolateRight: 'clamp' });
  const opacity = interpolate(frame, [0, 12], [0, 1], { extrapolateRight: 'clamp' });

  return (
    <AbsoluteFill style={{ opacity }}>
      <Img
        src={staticFile(src)}
        style={{
          width: '100%',
          height: '100%',
          objectFit: 'cover',
          transform: `scale(${scale})`,
        }}
      />
    </AbsoluteFill>
  );
};

export const ShortsVideo: React.FC<{ words: WordItem[]; hasBgMusic?: boolean }> = ({
  words,
  hasBgMusic = false,
}) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const currentTime = frame / fps;

  const sceneDuration = Math.ceil(durationInFrames / SCENES.length);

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

      {/* AI Generated Background Scenes with Ken Burns Zoom */}
      {SCENES.map((src, index) => (
        <Sequence
          key={src}
          from={Math.max(0, index * sceneDuration - (index > 0 ? 12 : 0))}
          durationInFrames={sceneDuration + (index > 0 ? 12 : 0)}
        >
          <SceneClip src={src} duration={sceneDuration + 12} />
        </Sequence>
      ))}

      {/* Dark Cinematic Overlay for Caption Readability */}
      <AbsoluteFill
        style={{
          background:
            'linear-gradient(180deg, rgba(0,0,0,0.45) 0%, rgba(0,0,0,0.25) 45%, rgba(0,0,0,0.75) 100%)',
        }}
      />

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

      {/* Animated Word-by-Word Captions */}
      <div
        style={{
          position: 'absolute',
          bottom: 240,
          display: 'flex',
          flexWrap: 'wrap',
          justifyContent: 'center',
          alignItems: 'center',
          gap: '34px',
          padding: '0 65px',
          textAlign: 'center',
          zIndex: 10,
        }}
      >
        {activeChunk.map((item, idx) => {
          const isActive = currentTime >= item.start && currentTime <= item.end + 0.08;
          const pop = spring({
            frame: isActive ? Math.max(0, frame - Math.floor(item.start * fps)) : 0,
            fps,
            config: { damping: 12, stiffness: 200 },
          });
          const scale = isActive ? interpolate(pop, [0, 1], [1, 1.15]) : 1;

          return (
            <span
              key={`${item.word}-${idx}`}
              style={{
                display: 'inline-block',
                fontSize: 76,
                fontWeight: 900,
                color: isActive ? '#facc15' : '#ffffff',
                textShadow: isActive
                  ? '0 0 28px rgba(250,204,21,0.65), 0 6px 20px rgba(0,0,0,0.95)'
                  : '0 6px 20px rgba(0,0,0,0.95)',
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
