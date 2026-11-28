import React from 'react';
import { Composition, staticFile } from 'remotion';
import { ShortsVideo, WordItem } from './ShortsVideo';

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="ShortsVideo"
      component={ShortsVideo}
      durationInFrames={300}
      fps={30}
      width={1080}
      height={1920}
      defaultProps={{ words: [] as WordItem[] }}
      calculateMetadata={async () => {
        try {
          const res = await fetch(staticFile('subtitles.json'));
          const words: WordItem[] = await res.json();
          const lastEnd = words.length > 0 ? words[words.length - 1].end : 8;
          return {
            durationInFrames: Math.max(90, Math.ceil((lastEnd + 0.8) * 30)),
            props: { words },
          };
        } catch {
          return { durationInFrames: 300, props: { words: [] } };
        }
      }}
    />
  );
};
