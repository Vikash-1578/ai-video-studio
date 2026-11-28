import React from 'react';
import { AbsoluteFill, Img, staticFile } from 'remotion';

export type ThumbnailProps = {
  hookText: string;
  hasBg: boolean;
};

export const Thumbnail: React.FC<ThumbnailProps> = ({
  hookText = 'UNSOLVED MYSTERY',
  hasBg = false,
}) => {
  const words = hookText.trim().split(/\s+/).filter(Boolean);

  return (
    <AbsoluteFill
      style={{
        backgroundColor: '#090d16',
        fontFamily: 'system-ui, -apple-system, BlinkMacSystemFont, sans-serif',
        overflow: 'hidden',
      }}
    >
      {/* Background Image or Dark Gradient Fallback */}
      {hasBg ? (
        <AbsoluteFill>
          <Img
            src={staticFile('thumbnail_bg.png')}
            style={{
              width: '100%',
              height: '100%',
              objectFit: 'cover',
            }}
          />
        </AbsoluteFill>
      ) : (
        <AbsoluteFill
          style={{
            background:
              'linear-gradient(135deg, #090d16 0%, #1e293b 52%, #0f172a 100%)',
          }}
        />
      )}

      {/* Dark Cinematic Gradient Overlay */}
      <AbsoluteFill
        style={{
          background:
            'linear-gradient(90deg, rgba(6,9,17,0.9) 0%, rgba(6,9,17,0.58) 52%, rgba(6,9,17,0.18) 100%)',
        }}
      />
      <AbsoluteFill
        style={{
          background:
            'linear-gradient(180deg, rgba(6,9,17,0.2) 0%, rgba(6,9,17,0.75) 100%)',
        }}
      />

      {/* Subtle Top-Left Studio Badge */}
      <div
        style={{
          position: 'absolute',
          top: 52,
          left: 64,
          padding: '10px 24px',
          borderRadius: 999,
          border: '1px solid rgba(56,189,248,0.55)',
          backgroundColor: 'rgba(15,23,42,0.82)',
          color: '#38bdf8',
          fontSize: 22,
          fontWeight: 800,
          letterSpacing: 3,
          boxShadow: '0 8px 24px rgba(0,0,0,0.45)',
          zIndex: 10,
        }}
      >
        AI VIDEO STUDIO
      </div>

      {/* Left/Bottom High-Contrast Hook Text */}
      <div
        style={{
          position: 'absolute',
          left: 64,
          bottom: 68,
          maxWidth: 860,
          display: 'flex',
          flexWrap: 'wrap',
          gap: '14px 22px',
          zIndex: 10,
        }}
      >
        {words.map((word, idx) => {
          const isYellow = idx % 2 === 1;
          return (
            <span
              key={`${word}-${idx}`}
              style={{
                fontSize: 98,
                fontWeight: 900,
                lineHeight: 1.04,
                letterSpacing: -1,
                textTransform: 'uppercase',
                color: isYellow ? '#facc15' : '#ffffff',
                textShadow: isYellow
                  ? '0 0 32px rgba(250,204,21,0.45), 0 8px 26px rgba(0,0,0,0.98)'
                  : '0 8px 26px rgba(0,0,0,0.98)',
              }}
            >
              {word}
            </span>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};
