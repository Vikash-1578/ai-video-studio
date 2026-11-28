import React from 'react';
import { Composition, staticFile } from 'remotion';
import { ShortsVideo, WordItem } from './ShortsVideo';
import { DocumentaryVideo } from './DocumentaryVideo';

const FPS = 30;
const DEFAULT_DURATION_IN_FRAMES = 300;

const calculateSubtitleMetadata = async () => {
  try {
    const res = await fetch(staticFile('subtitles.json'));
    const words: WordItem[] = await res.json();
    const lastEnd = words.length > 0 ? words[words.length - 1].end : 8;
    return {
      durationInFrames: Math.max(90, Math.ceil((lastEnd + 0.8) * FPS)),
      props: { words },
    };
  } catch {
    return { durationInFrames: DEFAULT_DURATION_IN_FRAMES, props: { words: [] } };
  }
};

export const RemotionRoot: React.FC = () => {
  return (
    <>
      <Composition
        id="ShortsVideo"
        component={ShortsVideo}
        durationInFrames={DEFAULT_DURATION_IN_FRAMES}
        fps={FPS}
        width={1080}
        height={1920}
        defaultProps={{ words: [] as WordItem[] }}
        calculateMetadata={calculateSubtitleMetadata}
      />
      <Composition
        id="DocumentaryVideo"
        component={DocumentaryVideo}
        durationInFrames={DEFAULT_DURATION_IN_FRAMES}
        fps={FPS}
        width={1920}
        height={1080}
        defaultProps={{ words: [] as WordItem[] }}
        calculateMetadata={calculateSubtitleMetadata}
      />
    </>
  );
};
