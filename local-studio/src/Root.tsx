import React from 'react';
import { Composition, Still, staticFile } from 'remotion';
import { ShortsVideo, WordItem } from './ShortsVideo';
import { DocumentaryVideo } from './DocumentaryVideo';
import { Thumbnail, ThumbnailProps } from './Thumbnail';
import type { CalloutItem } from './ProVisuals';

const FPS = 30;
const DEFAULT_DURATION_IN_FRAMES = 300;
const DEFAULT_HOOK_TEXT = 'UNSOLVED MYSTERY';

const calculateSubtitleMetadata = async () => {
  let hasBgMusic = false;
  try {
    const bgRes = await fetch(staticFile('bg_music.mp3'), { method: 'HEAD' });
    hasBgMusic = bgRes.ok;
  } catch {
    hasBgMusic = false;
  }

  let hasSfx = false;
  try {
    const [whooshRes, popRes] = await Promise.all([
      fetch(staticFile('sfx/whoosh.mp3'), { method: 'HEAD' }),
      fetch(staticFile('sfx/pop.mp3'), { method: 'HEAD' }),
    ]);
    hasSfx = whooshRes.ok && popRes.ok;
  } catch {
    hasSfx = false;
  }

  let hookTitle = '';
  let callouts: CalloutItem[] = [];
  try {
    const metaRes = await fetch(staticFile('story_meta.json'));
    if (metaRes.ok) {
      const meta = await metaRes.json();
      if (typeof meta?.hookTitle === 'string') {
        hookTitle = meta.hookTitle;
      }
      if (Array.isArray(meta?.callouts)) {
        callouts = meta.callouts;
      }
    }
  } catch {
    hookTitle = '';
    callouts = [];
  }

  try {
    const res = await fetch(staticFile('subtitles.json'));
    const words: WordItem[] = await res.json();
    const lastEnd = words.length > 0 ? words[words.length - 1].end : 8;
    return {
      durationInFrames: Math.max(90, Math.ceil((lastEnd + 0.8) * FPS)),
      props: { words, hasBgMusic, hasSfx, hookTitle, callouts },
    };
  } catch {
    return {
      durationInFrames: DEFAULT_DURATION_IN_FRAMES,
      props: { words: [], hasBgMusic, hasSfx, hookTitle, callouts },
    };
  }
};

const calculateThumbnailMetadata = async (): Promise<{ props: ThumbnailProps }> => {
  let hasBg = false;
  try {
    const bgRes = await fetch(staticFile('thumbnail_bg.png'), { method: 'HEAD' });
    hasBg = bgRes.ok;
  } catch {
    hasBg = false;
  }

  let hookText = DEFAULT_HOOK_TEXT;
  try {
    const res = await fetch(staticFile('thumbnail.json'));
    if (res.ok) {
      const data = await res.json();
      if (typeof data?.hookText === 'string' && data.hookText.trim()) {
        hookText = data.hookText.trim();
      }
    }
  } catch {
    hookText = DEFAULT_HOOK_TEXT;
  }

  return { props: { hookText, hasBg } };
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
        defaultProps={{
          words: [] as WordItem[],
          hasBgMusic: false,
          hasSfx: false,
          hookTitle: '',
          callouts: [] as CalloutItem[],
        }}
        calculateMetadata={calculateSubtitleMetadata}
      />
      <Composition
        id="DocumentaryVideo"
        component={DocumentaryVideo}
        durationInFrames={DEFAULT_DURATION_IN_FRAMES}
        fps={FPS}
        width={1920}
        height={1080}
        defaultProps={{
          words: [] as WordItem[],
          hasBgMusic: false,
          hasSfx: false,
          hookTitle: '',
          callouts: [] as CalloutItem[],
        }}
        calculateMetadata={calculateSubtitleMetadata}
      />
      <Still
        id="Thumbnail"
        component={Thumbnail}
        width={1280}
        height={720}
        defaultProps={{ hookText: DEFAULT_HOOK_TEXT, hasBg: false }}
        calculateMetadata={calculateThumbnailMetadata}
      />
    </>
  );
};
