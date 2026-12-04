import type { CaptionMode, SceneMusicMood, StoryLanguage, StoryProject, StoryScene } from '../types/studio';
import { getProjectAudioLocale, snapshotCurrentAudioLocale } from './audioLocales';
import {
  computeMusicTransitionProfile,
  getSceneMusicMood,
  resolveAudioForMood,
} from './musicMoods';

export const CANVAS_WIDTH = 1280;
export const CANVAS_HEIGHT = 720;
export const CROSSFADE_DURATION_SEC = 0.9;
export const NARRATION_PREROLL_SEC = 0.15;
export const TITLE_CARD_DURATION_SEC = 2.6;
export const TITLE_CARD_CROSSFADE_SEC = 0.85;
export const END_CARD_DURATION_SEC = 3.5;
export const END_CARD_CROSSFADE_SEC = 1.1;

function mediaValueSignature(val: string | undefined): string {
  if (!val) return '';
  if (val.length <= 220) return val;
  const mid = Math.floor(val.length / 2);
  return `${val.length}:${val.slice(0, 64)}:${val.slice(mid - 32, mid + 32)}:${val.slice(-64)}`;
}

/**
 * Deterministic fingerprint of every visual, caption, voiceover, timing, and music input
 * that determines the exported film for a given locale (`zh` or `en`).
 * Used to guarantee Google Drive never uploads a stale or mismatched `06_renders/master_*.mp4`.
 */
export async function computeLocaleRenderFingerprint(
  project: StoryProject,
  locale: StoryLanguage
): Promise<string> {
  const snap = snapshotCurrentAudioLocale(project);
  const activeLocale = getProjectAudioLocale(snap);
  const bundle = snap.audioLocales?.[locale];

  const masterTracks =
    locale === activeLocale
      ? snap.masterNarrationTracks || bundle?.masterNarrationTracks || {}
      : bundle?.masterNarrationTracks || {};

  const sortedMasterTracks = Object.keys(masterTracks)
    .sort()
    .map((k) => [k, mediaValueSignature(masterTracks[k])]);

  const moods: SceneMusicMood[] = ['heroic-warm', 'somber-tense', 'joyful-finale'];
  const musicCuesSig = moods.map((m) => [m, mediaValueSignature(snap.musicCues?.[m]?.audio)]);

  const scenesSig = snap.scenes.map((scene) => {
    const ls = bundle?.scenes?.[scene.id];
    const isAct = locale === activeLocale;
    const narrationText = ls?.narrationText ?? (isAct ? scene.narrationText : scene.translationText);
    const translationText = ls?.translationText ?? (isAct ? scene.translationText : scene.narrationText);
    const narrationAudio = ls?.narrationAudio ?? (isAct ? scene.narrationAudio : undefined);
    const narrationDurationSec =
      ls?.narrationDurationSec ?? (isAct ? scene.narrationDurationSec : undefined);
    const oneTakeTrackId = ls?.oneTakeTrackId ?? (isAct ? scene.oneTakeTrackId : undefined);
    const oneTakeStartSec = ls?.oneTakeStartSec ?? (isAct ? scene.oneTakeStartSec : undefined);
    const oneTakeEndSec = ls?.oneTakeEndSec ?? (isAct ? scene.oneTakeEndSec : undefined);

    return {
      id: scene.id,
      title: scene.title,
      motionMode: scene.motionMode,
      backgroundTone: scene.backgroundTone,
      musicMood: scene.musicMood || 'heroic-warm',
      durationSec: scene.durationSec,
      keyframe: mediaValueSignature(scene.keyframeImage),
      video: mediaValueSignature(scene.videoClipUrl),
      videoDurationSec: scene.videoDurationSec ?? null,
      narrationText: narrationText || '',
      translationText: translationText || '',
      narrationAudio: mediaValueSignature(narrationAudio),
      narrationDurationSec: narrationDurationSec ?? null,
      oneTakeTrackId: oneTakeTrackId ?? null,
      oneTakeStartSec: oneTakeStartSec ?? null,
      oneTakeEndSec: oneTakeEndSec ?? null,
    };
  });

  const payload = JSON.stringify({
    v: 1,
    locale,
    title: snap.title,
    nativeTitle: snap.nativeTitle,
    captionMode: snap.captionMode,
    musicVolume: snap.musicVolume,
    musicAudio: mediaValueSignature(snap.musicAudio),
    musicCues: musicCuesSig,
    masterTracks: sortedMasterTracks,
    scenes: scenesSig,
  });

  const bytes = new TextEncoder().encode(payload);
  if (typeof crypto !== 'undefined' && crypto.subtle) {
    const digest = await crypto.subtle.digest('SHA-256', bytes);
    return Array.from(new Uint8Array(digest))
      .map((b) => b.toString(16).padStart(2, '0'))
      .join('');
  }
  return `len-${bytes.length}-${payload.slice(0, 48)}`;
}

export function getSceneOneTakeSpan(
  scene: StoryScene,
  masterNarrationTracks?: Record<string, string>
): { trackId: string; trackUrl: string; startSec: number; endSec: number } | null {
  if (!scene.oneTakeTrackId) return null;
  const trackUrl = masterNarrationTracks?.[scene.oneTakeTrackId];
  if (!trackUrl) return null;
  if (
    typeof scene.oneTakeStartSec !== 'number' ||
    typeof scene.oneTakeEndSec !== 'number' ||
    !Number.isFinite(scene.oneTakeStartSec) ||
    !Number.isFinite(scene.oneTakeEndSec) ||
    scene.oneTakeEndSec <= scene.oneTakeStartSec + 0.1
  ) {
    return null;
  }
  return {
    trackId: scene.oneTakeTrackId,
    trackUrl,
    startSec: scene.oneTakeStartSec,
    endSec: scene.oneTakeEndSec,
  };
}

export function isContiguousOneTakePair(
  prevScene: StoryScene | null | undefined,
  nextScene: StoryScene | null | undefined,
  masterNarrationTracks?: Record<string, string>
): boolean {
  if (!prevScene || !nextScene) return false;
  const a = getSceneOneTakeSpan(prevScene, masterNarrationTracks);
  const b = getSceneOneTakeSpan(nextScene, masterNarrationTracks);
  if (!a || !b) return false;
  return a.trackId === b.trackId && Math.abs(b.startSec - a.endSec) <= 0.08;
}

export function getEffectiveSceneDuration(
  scene: StoryScene,
  isFinalScene = false,
  _nextScene?: StoryScene | null,
  masterNarrationTracks?: Record<string, string>
): number {
  const closingTail = isFinalScene ? 0.45 : 0;

  // Contiguous One-Take master beat: match the exact unbroken master audio span
  const masterSpan = getSceneOneTakeSpan(scene, masterNarrationTracks);
  if (masterSpan) {
    const spanDur = masterSpan.endSec - masterSpan.startSec + closingTail;
    return Math.max(2.0, Math.round(spanDur * 100) / 100);
  }

  const narrationEnd =
    scene.narrationDurationSec && scene.narrationDurationSec > 0
      ? scene.narrationDurationSec + NARRATION_PREROLL_SEC + closingTail
      : 0;

  // When voiceover is recorded, let the voiceover drive the scene cut cleanly
  if (narrationEnd > 0) {
    return Math.max(2.5, Math.round(narrationEnd * 100) / 100);
  }

  if (scene.motionMode === 'ai-video' && scene.videoClipUrl && scene.videoDurationSec) {
    const dissolveLead = isFinalScene ? 0.45 : 0.65;
    const liveAdvance = Math.max(3, scene.videoDurationSec - dissolveLead);
    return Math.max(3, Math.round(liveAdvance * 100) / 100);
  }

  return Math.max(4, scene.durationSec || 6);
}

export function getSceneCaptionLines(
  scene: StoryScene,
  captionMode: CaptionMode,
  language: StoryLanguage
): string[] {
  if (captionMode === 'off') return [];

  const nativeLine = scene.narrationText || '';
  const translatedLine = scene.translationText || '';
  const enLine = language === 'en' ? nativeLine : translatedLine;
  const zhLine = language === 'zh' ? nativeLine : translatedLine;

  if (captionMode === 'en') return [enLine || nativeLine].filter(Boolean);
  if (captionMode === 'zh') return [zhLine || nativeLine].filter(Boolean);
  if (captionMode === 'native') return [nativeLine].filter(Boolean);

  // bilingual: single source voiceover/native line first, paired translation second
  return [nativeLine, translatedLine].filter(
    (line, idx, arr) => Boolean(line) && arr.indexOf(line) === idx
  );
}

function wrapCanvasText(
  ctx: CanvasRenderingContext2D,
  text: string,
  maxWidth: number
): string[] {
  // Handle both space-delimited Latin and character-delimited CJK smoothly
  const hasSpaces = /\s/.test(text);
  const tokens = hasSpaces ? text.split(/(\s+)/) : Array.from(text);
  const lines: string[] = [];
  let current = '';

  for (const token of tokens) {
    const test = current + token;
    if (ctx.measureText(test).width > maxWidth && current.trim()) {
      lines.push(current.trim());
      current = token.trimStart();
    } else {
      current = test;
    }
  }
  if (current.trim()) {
    lines.push(current.trim());
  }
  return lines;
}

function drawSceneVisualLayer(params: {
  ctx: CanvasRenderingContext2D;
  scene: StoryScene;
  sceneProgress: number;
  mediaElement: HTMLImageElement | HTMLVideoElement | null;
  storyTitle: string;
  alpha: number;
}) {
  const { ctx, scene, sceneProgress, mediaElement, storyTitle, alpha } = params;
  const w = CANVAS_WIDTH;
  const h = CANVAS_HEIGHT;

  ctx.save();
  ctx.globalAlpha = Math.max(0, Math.min(1, alpha));

  // Base archival paper surface for this layer
  ctx.fillStyle =
    scene.backgroundTone === 'moonlit-indigo'
      ? '#162038'
      : scene.backgroundTone === 'warm-dusk'
        ? '#F7EFE4'
        : '#FAF8F3';
  ctx.fillRect(0, 0, w, h);

  if (mediaElement) {
    const isVideo = mediaElement instanceof HTMLVideoElement;
    const natW = isVideo ? mediaElement.videoWidth || w : mediaElement.naturalWidth || w;
    const natH = isVideo ? mediaElement.videoHeight || h : mediaElement.naturalHeight || h;

    if (natW > 0 && natH > 0) {
      const coverScale = Math.max(w / natW, h / natH);
      let drawScale = coverScale;
      let offsetX = 0;
      let offsetY = 0;
      let rotRad = 0;

      if (!isVideo) {
        // 2D Paper-Cutout Motion: gentle stepped storybook breath + directional Ken Burns drift
        const clampedProgress = Math.max(0, Math.min(1.15, sceneProgress));
        const steppedTime = Math.floor(clampedProgress * 48) / 48; // Charming handcrafted 12fps-feel cadence
        const direction = scene.index % 2 === 0 ? -1 : 1;
        drawScale = coverScale * (1.03 + 0.045 * clampedProgress);
        offsetX = direction * (clampedProgress - 0.5) * 32;
        offsetY = Math.sin(steppedTime * Math.PI * 2) * 5;
        rotRad = direction * Math.sin(steppedTime * Math.PI) * 0.0045;
      }

      const drawW = natW * drawScale;
      const drawH = natH * drawScale;

      ctx.translate(w / 2 + offsetX, h / 2 + offsetY);
      if (rotRad !== 0) {
        ctx.rotate(rotRad);
      }
      ctx.drawImage(mediaElement, -drawW / 2, -drawH / 2, drawW, drawH);
    }
  } else {
    // Graceful archival paper placeholder for scenes not yet illustrated
    ctx.strokeStyle = 'rgba(24, 24, 27, 0.12)';
    ctx.lineWidth = 2;
    ctx.strokeRect(48, 48, w - 96, h - 96);

    ctx.fillStyle = scene.backgroundTone === 'moonlit-indigo' ? '#F4F1EA' : '#27272A';
    ctx.font = '600 34px "Fraunces", "Noto Serif SC", Georgia, serif';
    ctx.textAlign = 'center';
    ctx.fillText(`Scene ${scene.index}: ${scene.title}`, w / 2, h / 2 - 18);

    ctx.fillStyle = scene.backgroundTone === 'moonlit-indigo' ? 'rgba(244,241,234,0.72)' : '#57534E';
    ctx.font = '400 20px "Plus Jakarta Sans", "Noto Sans SC", sans-serif';
    ctx.fillText(
      `Generate collage keyframe in Stage 3 to illustrate "${storyTitle}"`,
      w / 2,
      h / 2 + 24
    );
  }

  ctx.restore();
}

export function drawTitleCardFrame(params: {
  ctx: CanvasRenderingContext2D;
  storyTitle: string;
  nativeTitle: string;
  language: StoryLanguage;
  captionMode: CaptionMode;
  titleProgress: number; // 0..1 across TITLE_CARD_DURATION_SEC
  firstScene?: StoryScene | null;
  firstMediaElement?: HTMLImageElement | HTMLVideoElement | null;
  isPlaying?: boolean;
}) {
  const {
    ctx,
    storyTitle,
    nativeTitle,
    language,
    captionMode,
    titleProgress,
    firstScene,
    firstMediaElement,
    isPlaying = false,
  } = params;
  const w = CANVAS_WIDTH;
  const h = CANVAS_HEIGHT;

  // Warm archival paper opening spread
  ctx.fillStyle = '#FAF8F3';
  ctx.fillRect(0, 0, w, h);

  const dissolveStart = (TITLE_CARD_DURATION_SEC - TITLE_CARD_CROSSFADE_SEC) / TITLE_CARD_DURATION_SEC;
  const rawDissolve =
    titleProgress > dissolveStart
      ? Math.max(0, Math.min(1, (titleProgress - dissolveStart) / (1 - dissolveStart)))
      : 0;
  const dissolveBlend = rawDissolve * rawDissolve * (3 - 2 * rawDissolve);

  // Subtle whisper-soft preview of Scene 1 that blooms smoothly to 100% during the final 0.85s dissolve
  if (firstScene) {
    const artworkAlpha = 0.1 + dissolveBlend * 0.9;
    drawSceneVisualLayer({
      ctx,
      scene: firstScene,
      sceneProgress: 0,
      mediaElement: firstMediaElement ?? null,
      storyTitle,
      alpha: artworkAlpha,
    });
  }

  // Soft archival radial veil that lifts completely as Scene 1 blooms through
  const plateAlpha = 1 - dissolveBlend;
  if (plateAlpha > 0.01) {
    ctx.save();
    ctx.globalAlpha = plateAlpha;
    const radial = ctx.createRadialGradient(w / 2, h / 2, 120, w / 2, h / 2, w * 0.62);
    radial.addColorStop(0, 'rgba(250, 248, 243, 0.95)');
    radial.addColorStop(0.65, 'rgba(250, 248, 243, 0.88)');
    radial.addColorStop(1, 'rgba(244, 240, 232, 0.93)');
    ctx.fillStyle = radial;
    ctx.fillRect(0, 0, w, h);

    // Delicate archival bookplate inner hairline border
    ctx.strokeStyle = 'rgba(24, 24, 27, 0.1)';
    ctx.lineWidth = 1;
    ctx.strokeRect(36, 36, w - 72, h - 72);
    ctx.restore();
  }

  // Keep title typography crisp at full opacity on paused frame 0; gently settle in when playing
  const enterAlpha =
    !isPlaying && titleProgress <= 0.02
      ? 1
      : (() => {
          const t = Math.max(0, Math.min(1, titleProgress / 0.18));
          return t * t * (3 - 2 * t);
        })();
  const exitAlpha = Math.max(0, Math.min(1, 1 - dissolveBlend * 1.35));
  const textAlpha = enterAlpha * exitAlpha;
  const floatOffsetY = (1 - enterAlpha) * 8;

  if (textAlpha > 0.01) {
    ctx.save();
    ctx.globalAlpha = textAlpha;
    ctx.textAlign = 'center';

    const primaryTitle =
      captionMode === 'en' ? storyTitle : nativeTitle || storyTitle;
    const showSecondaryTitle =
      Boolean(storyTitle && nativeTitle && storyTitle.trim() !== nativeTitle.trim()) &&
      captionMode !== 'en' &&
      captionMode !== 'native' &&
      captionMode !== 'zh';

    const kickerLabel =
      language === 'zh'
        ? captionMode === 'en'
          ? 'P A P E R W I N G   P I C T U R E   B O O K'
          : captionMode === 'zh' || captionMode === 'native'
            ? '纸 翼 拼 贴 绘 本'
            : '纸 翼 绘 本   ·   P A P E R W I N G'
        : 'P A P E R W I N G   P I C T U R E   B O O K';

    const centerY = h / 2 + floatOffsetY;

    // Quiet opening archival kicker
    ctx.fillStyle = '#78716C';
    ctx.font = '500 14px "JetBrains Mono", "Noto Sans SC", monospace';
    ctx.fillText(kickerLabel, w / 2, centerY - 82);

    // Cinnabar red picture-book ornament rule
    ctx.fillStyle = '#D63A2A';
    ctx.fillRect(w / 2 - 28, centerY - 56, 56, 2.5);

    // Primary story title
    ctx.fillStyle = '#18181B';
    ctx.font = '600 50px "Fraunces", "Noto Serif SC", Georgia, serif';
    ctx.fillText(primaryTitle, w / 2, centerY + 6);

    // Optional paired bilingual title
    if (showSecondaryTitle) {
      ctx.fillStyle = '#57534E';
      ctx.font = '400 22px "Plus Jakarta Sans", "Noto Sans SC", sans-serif';
      ctx.fillText(storyTitle, w / 2, centerY + 48);
    }

    ctx.restore();
  }

  // Outer frame edge
  ctx.save();
  ctx.strokeStyle = 'rgba(24, 24, 27, 0.08)';
  ctx.lineWidth = 1;
  ctx.strokeRect(0.5, 0.5, w - 1, h - 1);
  ctx.restore();
}

export function drawStoryFrame(params: {
  ctx: CanvasRenderingContext2D;
  scene: StoryScene;
  sceneProgress: number; // 0..1 within current scene
  mediaElement: HTMLImageElement | HTMLVideoElement | null;
  captionMode: CaptionMode;
  language: StoryLanguage;
  storyTitle: string;
  outgoingScene?: StoryScene | null;
  outgoingMediaElement?: HTMLImageElement | HTMLVideoElement | null;
  outgoingSceneProgress?: number;
  crossfadeProgress?: number; // 0..1 when blending from outgoingScene into scene
  isFirstScene?: boolean;
  isFinalScene?: boolean;
  isPlaying?: boolean;
}) {
  const {
    ctx,
    scene,
    sceneProgress,
    mediaElement,
    captionMode,
    language,
    storyTitle,
    outgoingScene,
    outgoingMediaElement,
    outgoingSceneProgress = 1,
    crossfadeProgress = 1,
    isFinalScene = false,
  } = params;
  const w = CANVAS_WIDTH;
  const h = CANVAS_HEIGHT;

  // Base archival backdrop
  ctx.fillStyle =
    scene.backgroundTone === 'moonlit-indigo'
      ? '#162038'
      : scene.backgroundTone === 'warm-dusk'
        ? '#F7EFE4'
        : '#FAF8F3';
  ctx.fillRect(0, 0, w, h);

  // Smooth picture-book cross-dissolve between consecutive scenes (keeping outgoing scene alive)
  if (outgoingScene && crossfadeProgress < 1) {
    const t = Math.max(0, Math.min(1, crossfadeProgress));
    const smoothBlend = t * t * (3 - 2 * t);
    drawSceneVisualLayer({
      ctx,
      scene: outgoingScene,
      sceneProgress: outgoingSceneProgress,
      mediaElement: outgoingMediaElement ?? null,
      storyTitle,
      alpha: 1,
    });
    drawSceneVisualLayer({
      ctx,
      scene,
      sceneProgress,
      mediaElement,
      storyTitle,
      alpha: smoothBlend,
    });
  } else {
    drawSceneVisualLayer({
      ctx,
      scene,
      sceneProgress,
      mediaElement,
      storyTitle,
      alpha: 1,
    });
  }

  // Soft archival paper border vignette
  ctx.save();
  ctx.strokeStyle = 'rgba(24, 24, 27, 0.08)';
  ctx.lineWidth = 1;
  ctx.strokeRect(0.5, 0.5, w - 1, h - 1);
  ctx.restore();

  // Measured contrast scrim & smoothly crossfaded storybook captions
  const incomingCaptions = getSceneCaptionLines(scene, captionMode, language);
  const outgoingCaptions =
    outgoingScene && crossfadeProgress < 1
      ? getSceneCaptionLines(outgoingScene, captionMode, language)
      : [];

  const isCrossfading = Boolean(outgoingScene && crossfadeProgress < 1);
  const t = Math.max(0, Math.min(1, crossfadeProgress));
  const smoothBlend = t * t * (3 - 2 * t);

  // On the final scene, gently clear captions over the last 12% so they fade gracefully before the End Card dissolve
  const finalCaptionFade =
    isFinalScene && sceneProgress > 0.88
      ? Math.max(0, Math.min(1, (0.98 - sceneProgress) / 0.1))
      : 1;

  const outgoingCaptionAlpha =
    isCrossfading && outgoingCaptions.length > 0 ? Math.max(0, 1 - smoothBlend * 2) : 0;
  const incomingCaptionAlpha =
    incomingCaptions.length > 0
      ? (isCrossfading
          ? Math.max(0, Math.min(1, (smoothBlend - 0.35) / 0.65))
          : 1) * finalCaptionFade
      : 0;

  const baseScrimAlpha =
    incomingCaptions.length > 0 && outgoingCaptions.length > 0
      ? 1
      : incomingCaptions.length > 0
        ? isCrossfading
          ? smoothBlend
          : 1
        : outgoingCaptions.length > 0
          ? 1 - smoothBlend
          : 0;
  const scrimAlpha = baseScrimAlpha * (isFinalScene && !isCrossfading ? finalCaptionFade : 1);

  if (scrimAlpha > 0.01) {
    ctx.save();
    ctx.globalAlpha = scrimAlpha;
    const scrimGrad = ctx.createLinearGradient(0, h - 220, 0, h);
    scrimGrad.addColorStop(0, 'rgba(18, 18, 22, 0)');
    scrimGrad.addColorStop(0.45, 'rgba(18, 18, 22, 0.52)');
    scrimGrad.addColorStop(1, 'rgba(18, 18, 22, 0.84)');
    ctx.fillStyle = scrimGrad;
    ctx.fillRect(0, h - 220, w, 220);
    ctx.restore();
  }

  const drawCaptionText = (lines: string[], alpha: number) => {
    if (lines.length === 0 || alpha <= 0.01) return;
    ctx.save();
    ctx.globalAlpha = Math.max(0, Math.min(1, alpha));
    ctx.textAlign = 'center';
    const maxTextWidth = w - 180;
    const renderedBlocks: Array<{ text: string; isSecondary: boolean }> = [];

    lines.forEach((rawLine, idx) => {
      const isSecondary = idx > 0;
      ctx.font = isSecondary
        ? '400 22px "Plus Jakarta Sans", "Noto Sans SC", sans-serif'
        : '600 28px "Fraunces", "Noto Serif SC", Georgia, serif';
      const wrapped = wrapCanvasText(ctx, rawLine, maxTextWidth);
      wrapped.forEach((line) => renderedBlocks.push({ text: line, isSecondary }));
    });

    const lineHeights = renderedBlocks.map((b) => (b.isSecondary ? 30 : 38));
    const totalHeight = lineHeights.reduce((sum, val) => sum + val, 0);
    let y = h - 34 - totalHeight + (lineHeights[0] || 34);

    renderedBlocks.forEach((block, i) => {
      ctx.font = block.isSecondary
        ? '400 22px "Plus Jakarta Sans", "Noto Sans SC", sans-serif'
        : '600 28px "Fraunces", "Noto Serif SC", Georgia, serif';
      ctx.fillStyle = block.isSecondary ? 'rgba(250, 250, 248, 0.86)' : '#FFFFFF';
      ctx.fillText(block.text, w / 2, y);
      y += lineHeights[i];
    });
    ctx.restore();
  };

  drawCaptionText(outgoingCaptions, outgoingCaptionAlpha);
  drawCaptionText(incomingCaptions, incomingCaptionAlpha);
}

export function drawEndCardFrame(params: {
  ctx: CanvasRenderingContext2D;
  storyTitle: string;
  nativeTitle: string;
  language: StoryLanguage;
  captionMode: CaptionMode;
  endCardProgress: number; // 0..1 across END_CARD_DURATION_SEC
  outgoingScene?: StoryScene | null;
  outgoingMediaElement?: HTMLImageElement | HTMLVideoElement | null;
  crossfadeProgress?: number; // 0..1 across END_CARD_CROSSFADE_SEC
}) {
  const {
    ctx,
    storyTitle,
    nativeTitle,
    language,
    captionMode,
    endCardProgress,
    outgoingScene,
    outgoingMediaElement,
    crossfadeProgress = 1,
  } = params;
  const w = CANVAS_WIDTH;
  const h = CANVAS_HEIGHT;

  // Warm archival paper closing spread
  ctx.fillStyle = '#FAF8F3';
  ctx.fillRect(0, 0, w, h);

  const t = Math.max(0, Math.min(1, crossfadeProgress));
  const smoothBlend = t * t * (3 - 2 * t);

  // Smoothly dissolve from the final scene artwork down to a whisper-soft 8% paper echo
  if (outgoingScene) {
    const residualEchoAlpha = 1 - smoothBlend * 0.92;
    drawSceneVisualLayer({
      ctx,
      scene: outgoingScene,
      sceneProgress: 1 + endCardProgress * 0.08,
      mediaElement: outgoingMediaElement ?? null,
      storyTitle,
      alpha: Math.max(0.08, residualEchoAlpha),
    });
  }

  // Soft warm archival radial veil to ensure crisp legibility for the closing typography
  ctx.save();
  ctx.globalAlpha = smoothBlend;
  const radial = ctx.createRadialGradient(w / 2, h / 2, 120, w / 2, h / 2, w * 0.62);
  radial.addColorStop(0, 'rgba(250, 248, 243, 0.94)');
  radial.addColorStop(0.65, 'rgba(250, 248, 243, 0.86)');
  radial.addColorStop(1, 'rgba(244, 240, 232, 0.92)');
  ctx.fillStyle = radial;
  ctx.fillRect(0, 0, w, h);

  // Delicate archival bookplate inner hairline border
  ctx.strokeStyle = 'rgba(24, 24, 27, 0.1)';
  ctx.lineWidth = 1;
  ctx.strokeRect(36, 36, w - 72, h - 72);
  ctx.restore();

  // Fade in the closing colophon smoothly right as the final scene settles
  const textFade = Math.max(0, Math.min(1, (endCardProgress - 0.14) / 0.3));
  const textAlpha = textFade * textFade * (3 - 2 * textFade);
  const floatOffsetY = (1 - textAlpha) * 10;

  if (textAlpha > 0.01) {
    ctx.save();
    ctx.globalAlpha = textAlpha;
    ctx.textAlign = 'center';

    const primaryTitle =
      captionMode === 'en' ? storyTitle : nativeTitle || storyTitle;
    const showSecondaryTitle =
      Boolean(storyTitle && nativeTitle && storyTitle.trim() !== nativeTitle.trim()) &&
      captionMode !== 'en' &&
      captionMode !== 'native' &&
      captionMode !== 'zh';

    const closingLabel =
      language === 'zh'
        ? captionMode === 'en'
          ? 'T H E   E N D'
          : captionMode === 'zh' || captionMode === 'native'
            ? '完'
            : '完   ·   T H E   E N D'
        : 'T H E   E N D';

    const centerY = h / 2 + floatOffsetY;

    // Cinnabar red picture-book ornament rule
    ctx.fillStyle = '#D63A2A';
    ctx.fillRect(w / 2 - 28, centerY - 64, 56, 2.5);

    // Primary story title
    ctx.fillStyle = '#18181B';
    ctx.font = '600 46px "Fraunces", "Noto Serif SC", Georgia, serif';
    ctx.fillText(primaryTitle, w / 2, centerY - 6);

    // Optional paired bilingual title
    if (showSecondaryTitle) {
      ctx.fillStyle = '#57534E';
      ctx.font = '400 22px "Plus Jakarta Sans", "Noto Sans SC", sans-serif';
      ctx.fillText(storyTitle, w / 2, centerY + 34);
    }

    // Closing colophon ("完 · THE END" or "THE END")
    ctx.fillStyle = '#78716C';
    ctx.font = '500 16px "JetBrains Mono", "Noto Sans SC", monospace';
    ctx.fillText(closingLabel, w / 2, centerY + (showSecondaryTitle ? 82 : 52));
    ctx.restore();
  }

  // Outer frame edge
  ctx.save();
  ctx.strokeStyle = 'rgba(24, 24, 27, 0.08)';
  ctx.lineWidth = 1;
  ctx.strokeRect(0.5, 0.5, w - 1, h - 1);
  ctx.restore();
}

export function loadImageElement(src: string): Promise<HTMLImageElement> {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.crossOrigin = 'anonymous';
    img.onload = () => resolve(img);
    img.onerror = () => reject(new Error('Failed to load image asset'));
    img.src = src;
  });
}

export function loadVideoElement(src: string): Promise<HTMLVideoElement> {
  return new Promise((resolve, reject) => {
    const video = document.createElement('video');
    video.crossOrigin = 'anonymous';
    video.muted = true;
    video.playsInline = true;
    // Never loop mid-scene: each AI clip plays once from start to finish cleanly
    video.loop = false;
    video.preload = 'auto';
    video.onloadeddata = () => resolve(video);
    video.onerror = () => reject(new Error('Failed to load video clip'));
    video.src = src;
    video.load();
  });
}

async function decodeDataUrlAudio(
  audioCtx: AudioContext,
  dataUrl: string
): Promise<AudioBuffer | null> {
  try {
    const res = await fetch(dataUrl);
    const arr = await res.arrayBuffer();
    return await audioCtx.decodeAudioData(arr.slice(0));
  } catch {
    return null;
  }
}

export async function exportStoryFilmWebm(params: {
  project: StoryProject;
  onProgress: (percent: number, label: string) => void;
  signal: AbortSignal;
}): Promise<Blob> {
  const { project, onProgress, signal } = params;
  const scenes = project.scenes;
  if (scenes.length === 0) {
    throw new Error('No scenes available to export.');
  }

  if (typeof MediaRecorder === 'undefined') {
    throw new Error('This browser does not support MediaRecorder video export.');
  }

  onProgress(3, 'Loading collage frames and audio tracks...');

  const canvas = document.createElement('canvas');
  canvas.width = CANVAS_WIDTH;
  canvas.height = CANVAS_HEIGHT;
  const ctx = canvas.getContext('2d');
  if (!ctx) {
    throw new Error('Could not initialize 2D export canvas.');
  }

  const audioCtx = new AudioContext();
  if (audioCtx.state === 'suspended') {
    await audioCtx.resume();
  }
  const audioDest = audioCtx.createMediaStreamDestination();

  // Preload all visual & audio assets (strictly single-shot <= 15s per beat)
  const sceneAssets = await Promise.all(
    scenes.map(async (scene, idx) => {
      let visual: HTMLImageElement | HTMLVideoElement | null = null;
      if (scene.motionMode === 'ai-video' && scene.videoClipUrl) {
        try {
          visual = await loadVideoElement(scene.videoClipUrl);
        } catch {
          visual = scene.keyframeImage ? await loadImageElement(scene.keyframeImage).catch(() => null) : null;
        }
      } else if (scene.keyframeImage) {
        visual = await loadImageElement(scene.keyframeImage).catch(() => null);
      }
      const masterSpan = getSceneOneTakeSpan(scene, project.masterNarrationTracks);
      const narrationBuf =
        !masterSpan && scene.narrationAudio
          ? await decodeDataUrlAudio(audioCtx, scene.narrationAudio)
          : null;
      const mood = getSceneMusicMood(scene);
      const resolvedTrack = resolveAudioForMood(project, mood);
      return {
        scene,
        visual,
        masterSpan,
        narrationBuf,
        mood,
        musicKey: resolvedTrack?.key ?? null,
        durationSec: getEffectiveSceneDuration(
          scene,
          idx === scenes.length - 1,
          scenes[idx + 1] ?? null,
          project.masterNarrationTracks
        ),
      };
    })
  );

  // Decode every unique One-Take master narration track once so contiguous beats play unbroken
  const decodedMasterTracks = new Map<string, AudioBuffer>();
  for (const asset of sceneAssets) {
    const span = asset.masterSpan;
    if (span && !decodedMasterTracks.has(span.trackId)) {
      const buf = await decodeDataUrlAudio(audioCtx, span.trackUrl);
      if (buf) {
        decodedMasterTracks.set(span.trackId, buf);
      }
    }
  }

  // Decode every unique mood soundtrack used in the film for seamless crossfading
  const uniqueMusicUrls = new Map<string, string>();
  for (const scene of scenes) {
    const resolved = resolveAudioForMood(project, getSceneMusicMood(scene));
    if (resolved && !uniqueMusicUrls.has(resolved.key)) {
      uniqueMusicUrls.set(resolved.key, resolved.url);
    }
  }

  const decodedMusicTracks = new Map<
    string,
    { source: AudioBufferSourceNode; gain: GainNode }
  >();
  for (const [key, url] of uniqueMusicUrls.entries()) {
    const buffer = await decodeDataUrlAudio(audioCtx, url);
    if (!buffer) continue;
    const source = audioCtx.createBufferSource();
    source.buffer = buffer;
    source.loop = true;
    const gain = audioCtx.createGain();
    gain.gain.value = 0.0001;
    source.connect(gain);
    gain.connect(audioDest);
    decodedMusicTracks.set(key, { source, gain });
  }

  if (signal.aborted) {
    await audioCtx.close();
    throw new Error('Export cancelled.');
  }

  const crossfadeMusicTo = (
    targetKey: string | null,
    targetVolume: number,
    options: {
      kind: 'hold' | 'crossfade' | 'v-fade';
      fadeOutSec: number;
      dipHoldSec: number;
      fadeInSec: number;
    }
  ) => {
    const now = audioCtx.currentTime;
    const safeVol = Math.max(0.0001, Math.min(0.85, targetVolume));
    for (const [key, track] of decodedMusicTracks.entries()) {
      const currentVal = Math.max(0.0001, track.gain.gain.value);
      track.gain.gain.cancelScheduledValues(now);
      track.gain.gain.setValueAtTime(currentVal, now);
      if (targetKey && key === targetKey) {
        if (options.kind === 'v-fade' && currentVal < safeVol * 0.25) {
          // Wait for outgoing cue to taper + quiet dramatic breath before swelling in
          const swellStart = now + options.fadeOutSec + options.dipHoldSec;
          track.gain.gain.setValueAtTime(currentVal, swellStart);
          track.gain.gain.linearRampToValueAtTime(safeVol, swellStart + options.fadeInSec);
        } else {
          track.gain.gain.linearRampToValueAtTime(safeVol, now + options.fadeInSec);
        }
      } else {
        track.gain.gain.linearRampToValueAtTime(0.0001, now + options.fadeOutSec);
      }
    }
  };

  // Pick best supported WebM MIME type
  const mimeCandidates = [
    'video/webm;codecs=vp9,opus',
    'video/webm;codecs=vp8,opus',
    'video/webm',
  ];
  const chosenMime = mimeCandidates.find((m) => MediaRecorder.isTypeSupported(m)) || '';

  const canvasStream = canvas.captureStream(30);
  const combinedTracks: MediaStreamTrack[] = [
    ...canvasStream.getVideoTracks(),
    ...audioDest.stream.getAudioTracks(),
  ];
  const combinedStream = new MediaStream(combinedTracks);

  const chunks: Blob[] = [];
  const recorder = chosenMime
    ? new MediaRecorder(combinedStream, { mimeType: chosenMime, videoBitsPerSecond: 4_500_000 })
    : new MediaRecorder(combinedStream);

  recorder.ondataavailable = (ev) => {
    if (ev.data && ev.data.size > 0) {
      chunks.push(ev.data);
    }
  };

  const recorderStopped = new Promise<Blob>((resolve, reject) => {
    recorder.onstop = () => resolve(new Blob(chunks, { type: chosenMime || 'video/webm' }));
    recorder.onerror = () => reject(new Error('Video encoder failed during export.'));
  });

  // Background-safe 30fps ticker (Web Worker timers are NOT paused when switching browser tabs)
  const createBackgroundSafeTicker = () => {
    let listener: (() => void) | null = null;
    let worker: Worker | null = null;
    let workerUrl: string | null = null;
    let fallbackInterval: number | null = null;

    const handleTick = () => {
      if (listener) listener();
    };

    try {
      const blob = new Blob(['setInterval(() => postMessage(0), 33);'], {
        type: 'application/javascript',
      });
      workerUrl = URL.createObjectURL(blob);
      worker = new Worker(workerUrl);
      worker.onmessage = handleTick;
    } catch {
      fallbackInterval = window.setInterval(handleTick, 33);
    }

    return {
      runUntil: (deadlineMs: number, onTick: (nowMs: number) => void) =>
        new Promise<void>((resolve) => {
          const step = () => {
            if (signal.aborted) {
              listener = null;
              resolve();
              return;
            }
            const nowMs = performance.now();
            onTick(nowMs);
            if (nowMs >= deadlineMs) {
              listener = null;
              resolve();
            }
          };
          listener = step;
          step();
        }),
      stop: () => {
        listener = null;
        if (worker) {
          worker.terminate();
          worker = null;
        }
        if (workerUrl) {
          URL.revokeObjectURL(workerUrl);
          workerUrl = null;
        }
        if (fallbackInterval !== null) {
          window.clearInterval(fallbackInterval);
          fallbackInterval = null;
        }
      },
    };
  };

  const ticker = createBackgroundSafeTicker();

  // Pre-draw frame 0 onto canvas BEFORE starting MediaRecorder so video & audio PTS both start at t = 0
  const firstAsset = sceneAssets[0];
  if (firstAsset.visual instanceof HTMLVideoElement) {
    firstAsset.visual.pause();
    firstAsset.visual.currentTime = 0;
  }
  drawTitleCardFrame({
    ctx,
    storyTitle: project.title,
    nativeTitle: project.nativeTitle,
    language: project.language,
    captionMode: project.captionMode,
    titleProgress: 0,
    firstScene: firstAsset.scene,
    firstMediaElement: firstAsset.visual,
    isPlaying: true,
  });

  // Start all decoded mood tracks silently at t = 0 so crossfades are sample-accurate and click-free
  for (const track of decodedMusicTracks.values()) {
    track.source.start();
  }

  recorder.start(250);

  const totalDurationSec =
    TITLE_CARD_DURATION_SEC +
    sceneAssets.reduce((sum, item) => sum + item.durationSec, 0) +
    END_CARD_DURATION_SEC;
  const exportOriginMs = performance.now();
  let elapsedBeforeSegment = 0;

  try {
    // 1. Opening Storybook Title Card + gentle musical prelude
    if (firstAsset.musicKey) {
      crossfadeMusicTo(firstAsset.musicKey, Math.max(0.05, project.musicVolume * 0.72), {
        kind: 'hold',
        fadeOutSec: 0.4,
        dipHoldSec: 0,
        fadeInSec: 1.0,
      });
    }

    const titleStartMs = exportOriginMs;
    const titleDurationMs = TITLE_CARD_DURATION_SEC * 1000;
    const titleDeadlineMs = exportOriginMs + titleDurationMs;
    await ticker.runUntil(titleDeadlineMs, (nowMs) => {
      const elapsedMs = Math.max(0, nowMs - titleStartMs);
      const titleProgress = Math.min(1, elapsedMs / titleDurationMs);
      drawTitleCardFrame({
        ctx,
        storyTitle: project.title,
        nativeTitle: project.nativeTitle,
        language: project.language,
        captionMode: project.captionMode,
        titleProgress,
        firstScene: firstAsset.scene,
        firstMediaElement: firstAsset.visual,
        isPlaying: true,
      });
      const globalPercent = Math.min(
        98,
        Math.round(((elapsedMs / 1000) / totalDurationSec) * 95) + 3
      );
      onProgress(globalPercent, 'Recording opening picture-book title plate...');
    });
    elapsedBeforeSegment += TITLE_CARD_DURATION_SEC;

    let activeMasterNarration: {
      source: AudioBufferSourceNode;
      trackId: string;
      runEndIndex: number;
    } | null = null;

    const stopActiveMasterNarration = () => {
      if (activeMasterNarration) {
        try {
          activeMasterNarration.source.stop();
        } catch {
          // Already ended
        }
        activeMasterNarration = null;
      }
    };

    // 2. Render each scene with live outgoing video cross-dissolves and smooth mood music crossfades
    for (let i = 0; i < sceneAssets.length; i++) {
      if (signal.aborted) {
        stopActiveMasterNarration();
        throw new Error('Export cancelled.');
      }
      const { scene, visual, masterSpan, narrationBuf, mood, musicKey, durationSec } = sceneAssets[i];
      const previousAsset = i > 0 ? sceneAssets[i - 1] : null;
      const nextAsset = i < sceneAssets.length - 1 ? sceneAssets[i + 1] : null;
      let pausedPreviousVideo = false;
      const hasVoiceForScene = Boolean(
        narrationBuf || (masterSpan && decodedMasterTracks.has(masterSpan.trackId))
      );

      if (visual instanceof HTMLVideoElement) {
        visual.loop = false;
        visual.currentTime = 0;
        await visual.play().catch(() => {});
      }

      // Story-driven musical transition: V-fade dip-and-swell for sharp turns, lush overlap for gentle shifts
      const targetMusicVol = hasVoiceForScene
        ? Math.max(0.04, project.musicVolume * 0.45)
        : Math.max(0.05, project.musicVolume * 0.75);
      const moodChanged = Boolean(previousAsset && previousAsset.musicKey !== musicKey);
      const enterProfile = moodChanged
        ? computeMusicTransitionProfile(previousAsset?.mood, mood)
        : { kind: 'hold' as const, fadeOutSec: 0.45, dipHoldSec: 0, fadeInSec: 0.45, preLeadSec: 0 };

      crossfadeMusicTo(musicKey, targetMusicVol, {
        kind: enterProfile.kind,
        // Remaining tail after pre-cut lead taper finishes cleanly over ~0.55s (v-fade) or ~1.45s (crossfade)
        fadeOutSec:
          enterProfile.kind === 'v-fade'
            ? 0.55
            : enterProfile.kind === 'crossfade'
              ? 1.45
              : 0.45,
        dipHoldSec: enterProfile.dipHoldSec,
        fadeInSec: enterProfile.fadeInSec,
      });

      // Schedule musical anticipation pre-taper before the next scene if the next scene changes mood
      const nextMoodChanged = Boolean(nextAsset && nextAsset.musicKey !== musicKey);
      if (nextMoodChanged && musicKey && decodedMusicTracks.has(musicKey)) {
        const exitProfile = computeMusicTransitionProfile(mood, nextAsset?.mood);
        const leadSec = Math.min(exitProfile.preLeadSec, Math.max(0.3, durationSec * 0.25));
        const taperStart = audioCtx.currentTime + Math.max(0.1, durationSec - leadSec);
        const track = decodedMusicTracks.get(musicKey)!;
        const preCutFloor =
          exitProfile.kind === 'v-fade'
            ? Math.max(0.0001, targetMusicVol * 0.28)
            : Math.max(0.0001, targetMusicVol * 0.62);
        track.gain.gain.setValueAtTime(targetMusicVol, taperStart);
        track.gain.gain.linearRampToValueAtTime(preCutFloor, taperStart + leadSec);
      }

      let standaloneNarrationSource: AudioBufferSourceNode | null = null;
      const masterBuf = masterSpan ? decodedMasterTracks.get(masterSpan.trackId) : undefined;
      if (masterSpan && masterBuf) {
        const continuingMasterRun =
          activeMasterNarration &&
          activeMasterNarration.trackId === masterSpan.trackId &&
          i <= activeMasterNarration.runEndIndex;
        if (!continuingMasterRun) {
          stopActiveMasterNarration();
          let runEndIdx = i;
          while (
            runEndIdx + 1 < sceneAssets.length &&
            isContiguousOneTakePair(
              sceneAssets[runEndIdx].scene,
              sceneAssets[runEndIdx + 1].scene,
              project.masterNarrationTracks
            )
          ) {
            runEndIdx++;
          }
          const runEndSpan = sceneAssets[runEndIdx].masterSpan!;
          const runDur = Math.max(0.1, runEndSpan.endSec - masterSpan.startSec);
          const masterSource = audioCtx.createBufferSource();
          masterSource.buffer = masterBuf;
          masterSource.connect(audioDest);
          masterSource.start(audioCtx.currentTime, masterSpan.startSec, runDur);
          activeMasterNarration = {
            source: masterSource,
            trackId: masterSpan.trackId,
            runEndIndex: runEndIdx,
          };
        }
      } else {
        stopActiveMasterNarration();
        const preRollSec = NARRATION_PREROLL_SEC;
        if (narrationBuf) {
          standaloneNarrationSource = audioCtx.createBufferSource();
          standaloneNarrationSource.buffer = narrationBuf;
          standaloneNarrationSource.connect(audioDest);
          standaloneNarrationSource.start(audioCtx.currentTime + preRollSec);
        }
      }

      const sceneStartMs = exportOriginMs + elapsedBeforeSegment * 1000;
      const durationMs = durationSec * 1000;
      const sceneDeadlineMs = exportOriginMs + (elapsedBeforeSegment + durationSec) * 1000;
      const crossfadeMs = Math.min(CROSSFADE_DURATION_SEC * 1000, durationMs * 0.35);

      await ticker.runUntil(sceneDeadlineMs, (nowMs) => {
        const elapsedMs = Math.max(0, nowMs - sceneStartMs);
        const sceneProgress = Math.min(1, elapsedMs / durationMs);
        const crossfadeProgress =
          previousAsset && crossfadeMs > 0 ? Math.min(1, elapsedMs / crossfadeMs) : 1;

        // Keep outgoing video live throughout the crossfade; pause it cleanly once dissolve finishes
        if (
          !pausedPreviousVideo &&
          crossfadeProgress >= 1 &&
          previousAsset?.visual instanceof HTMLVideoElement
        ) {
          previousAsset.visual.pause();
          pausedPreviousVideo = true;
        }

        drawStoryFrame({
          ctx,
          scene,
          sceneProgress,
          mediaElement: visual,
          captionMode: project.captionMode,
          language: project.language,
          storyTitle: project.title,
          outgoingScene: previousAsset?.scene ?? null,
          outgoingMediaElement: previousAsset?.visual ?? null,
          outgoingSceneProgress: 1 + (elapsedMs / Math.max(1000, durationMs)) * 0.12,
          crossfadeProgress,
          isFirstScene: i === 0,
          isFinalScene: i === sceneAssets.length - 1,
          isPlaying: true,
        });

        const globalPercent = Math.min(
          98,
          Math.round(((elapsedBeforeSegment + elapsedMs / 1000) / totalDurationSec) * 95) + 3
        );
        onProgress(
          globalPercent,
          `Recording scene ${i + 1} of ${sceneAssets.length}: ${scene.title}`
        );
      });

      if (standaloneNarrationSource) {
        try {
          standaloneNarrationSource.stop();
        } catch {
          // Already ended
        }
      }
      if (activeMasterNarration && (signal.aborted || i >= activeMasterNarration.runEndIndex)) {
        stopActiveMasterNarration();
      }
      if (!pausedPreviousVideo && previousAsset?.visual instanceof HTMLVideoElement) {
        previousAsset.visual.pause();
      }
      // Deliberately do NOT pause current `visual` here so it stays live during the next scene's dissolve!
      elapsedBeforeSegment += durationSec;
    }

    stopActiveMasterNarration();

    // 3. Render graceful picture-book closing plate + smooth acoustic soundtrack swell & fade-out
    if (!signal.aborted && sceneAssets.length > 0) {
      const lastAsset = sceneAssets[sceneAssets.length - 1];
      let pausedLastVideo = false;

      const now = audioCtx.currentTime;
      const swellVol = Math.max(0.05, Math.min(0.85, project.musicVolume * 0.75));
      for (const [key, track] of decodedMusicTracks.entries()) {
        track.gain.gain.cancelScheduledValues(now);
        track.gain.gain.setValueAtTime(Math.max(0.0001, track.gain.gain.value), now);
        if (lastAsset.musicKey && key === lastAsset.musicKey) {
          track.gain.gain.linearRampToValueAtTime(swellVol, now + 0.6);
          track.gain.gain.linearRampToValueAtTime(0.0001, now + END_CARD_DURATION_SEC - 0.15);
        } else {
          track.gain.gain.linearRampToValueAtTime(0.0001, now + 0.4);
        }
      }

      const endStartMs = exportOriginMs + elapsedBeforeSegment * 1000;
      const endDurationMs = END_CARD_DURATION_SEC * 1000;
      const endDeadlineMs = exportOriginMs + totalDurationSec * 1000;
      const endCrossfadeMs = END_CARD_CROSSFADE_SEC * 1000;

      await ticker.runUntil(endDeadlineMs, (nowMs) => {
        const elapsedMs = Math.max(0, nowMs - endStartMs);
        const endCardProgress = Math.min(1, elapsedMs / endDurationMs);
        const crossfadeProgress = Math.min(1, elapsedMs / endCrossfadeMs);

        if (
          !pausedLastVideo &&
          crossfadeProgress >= 1 &&
          lastAsset.visual instanceof HTMLVideoElement
        ) {
          lastAsset.visual.pause();
          pausedLastVideo = true;
        }

        drawEndCardFrame({
          ctx,
          storyTitle: project.title,
          nativeTitle: project.nativeTitle,
          language: project.language,
          captionMode: project.captionMode,
          endCardProgress,
          outgoingScene: lastAsset.scene,
          outgoingMediaElement: lastAsset.visual,
          crossfadeProgress,
        });

        const globalPercent = Math.min(
          98,
          Math.round(((elapsedBeforeSegment + elapsedMs / 1000) / totalDurationSec) * 95) + 3
        );
        onProgress(globalPercent, 'Recording closing picture-book plate...');
      });

      if (!pausedLastVideo && lastAsset.visual instanceof HTMLVideoElement) {
        lastAsset.visual.pause();
      }
    }

    onProgress(99, 'Finalizing recorded storybook stream...');
    recorder.stop();
    const blob = await recorderStopped;
    onProgress(100, 'Recording complete');
    return blob;
  } finally {
    ticker.stop();
    for (const asset of sceneAssets) {
      if (asset.visual instanceof HTMLVideoElement) {
        asset.visual.pause();
      }
    }
    for (const track of decodedMusicTracks.values()) {
      try {
        track.source.stop();
      } catch {
        // Ignore
      }
    }
    if (recorder.state !== 'inactive') {
      try {
        recorder.stop();
      } catch {
        // Ignore
      }
    }
    combinedStream.getTracks().forEach((t) => {
      try {
        t.stop();
      } catch {
        // Ignore
      }
    });
    await audioCtx.close().catch(() => {});
  }
}

export async function exportStoryFilmMp4(params: {
  project: StoryProject;
  onProgress: (percent: number, label: string) => void;
  signal: AbortSignal;
}): Promise<Blob> {
  const { project, onProgress, signal } = params;

  const webmBlob = await exportStoryFilmWebm({
    project,
    onProgress: (pct, label) => {
      const scaled = Math.min(86, Math.round(pct * 0.86));
      onProgress(scaled, label);
    },
    signal,
  });

  if (signal.aborted) {
    throw new Error('Export cancelled.');
  }

  // Upload recorded stream in 8 MB chunks to stay safely below Cloud Run's 32 MB HTTP body limit
  const CHUNK_BYTES = 8 * 1024 * 1024;
  const totalUploadChunks = Math.max(1, Math.ceil(webmBlob.size / CHUNK_BYTES));
  const ext = webmBlob.type?.startsWith('video/mp4') ? 'mp4' : 'webm';
  const jobId =
    typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function'
      ? crypto.randomUUID()
      : `job-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;

  try {
    for (let idx = 0; idx < totalUploadChunks; idx++) {
      if (signal.aborted) {
        throw new Error('Export cancelled.');
      }
      const start = idx * CHUNK_BYTES;
      const end = Math.min(webmBlob.size, start + CHUNK_BYTES);
      const slice = webmBlob.slice(start, end);
      const pct = 86 + Math.round(((idx + 1) / totalUploadChunks) * 5);
      onProgress(
        pct,
        totalUploadChunks > 1
          ? `Uploading stream for MP4 encoding (part ${idx + 1}/${totalUploadChunks})...`
          : 'Uploading stream for MP4 encoding...'
      );

      const chunkRes = await fetch(
        `/api/export/mp4/chunk?jobId=${encodeURIComponent(jobId)}&chunkIndex=${idx}&ext=${ext}`,
        {
          method: 'POST',
          headers: {
            'Content-Type': 'application/octet-stream',
          },
          body: slice,
          signal,
        }
      );

      if (!chunkRes.ok) {
        const errPayload = await chunkRes.json().catch(() => ({}));
        throw new Error(
          typeof errPayload?.error === 'string' && errPayload.error
            ? errPayload.error
            : `MP4 upload failed on part ${idx + 1}/${totalUploadChunks} (status ${chunkRes.status}).`
        );
      }
    }

    onProgress(93, 'Encoding universal .mp4 (H.264 + AAC for iMessage & iPhone)...');
    const finRes = await fetch(`/api/export/mp4/finalize?jobId=${encodeURIComponent(jobId)}`, {
      method: 'POST',
      signal,
    });
    if (!finRes.ok) {
      const errPayload = await finRes.json().catch(() => ({}));
      throw new Error(
        typeof errPayload?.error === 'string' && errPayload.error
          ? errPayload.error
          : `MP4 conversion failed (status ${finRes.status}).`
      );
    }

    const finData = (await finRes.json()) as {
      jobId: string;
      sizeBytes: number;
      chunkSizeBytes: number;
      totalChunks: number;
    };

    const mp4Parts: Blob[] = [];
    const totalDown = Math.max(1, Number(finData.totalChunks) || 1);
    for (let idx = 0; idx < totalDown; idx++) {
      if (signal.aborted) {
        throw new Error('Export cancelled.');
      }
      const pct = 94 + Math.round(((idx + 1) / totalDown) * 5);
      onProgress(
        pct,
        totalDown > 1
          ? `Downloading encoded .mp4 (part ${idx + 1}/${totalDown})...`
          : 'Downloading encoded .mp4...'
      );
      const downRes = await fetch(
        `/api/export/mp4/download?jobId=${encodeURIComponent(jobId)}&chunkIndex=${idx}`,
        { signal }
      );
      if (!downRes.ok) {
        const errPayload = await downRes.json().catch(() => ({}));
        throw new Error(
          typeof errPayload?.error === 'string' && errPayload.error
            ? errPayload.error
            : `MP4 download failed (status ${downRes.status}).`
        );
      }
      mp4Parts.push(await downRes.blob());
    }

    const mp4Blob = new Blob(mp4Parts, { type: 'video/mp4' });
    onProgress(100, 'MP4 export complete');
    return mp4Blob;
  } finally {
    void fetch(`/api/export/mp4/job?jobId=${encodeURIComponent(jobId)}`, {
      method: 'DELETE',
    }).catch(() => {});
  }
}

