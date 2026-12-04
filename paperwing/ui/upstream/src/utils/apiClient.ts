import type {
  GroundingSource,
  ImageQualityTier,
  PaletteSwatch,
  ReferenceMode,
  SceneMusicMood,
  StoryLanguage,
  StoryProject,
  StoryScene,
  StyleProfile,
  VideoDurationMode,
  VoiceName,
} from '../types/studio';

async function getJson<T>(url: string, signal?: AbortSignal): Promise<T> {
  const response = await fetch(url, { method: 'GET', signal });
  const rawText = await response.text();
  let payload: unknown = null;
  if (rawText.trim()) {
    try {
      payload = JSON.parse(rawText);
    } catch {
      throw new Error(`Request failed with status ${response.status}`);
    }
  }
  if (!response.ok) {
    const errMsg =
      payload && typeof payload === 'object' && 'error' in payload && typeof (payload as { error?: unknown }).error === 'string'
        ? (payload as { error: string }).error
        : `Request failed with status ${response.status}`;
    throw new Error(errMsg);
  }
  return payload as T;
}

async function postJson<T>(url: string, body: unknown, signal?: AbortSignal): Promise<T> {
  const response = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
    signal,
  });

  const rawText = await response.text();
  let payload: unknown = null;
  if (rawText.trim()) {
    try {
      payload = JSON.parse(rawText);
    } catch {
      if (!response.ok) {
        throw new Error(`Request failed with status ${response.status}`);
      }
      throw new Error(
        'Server returned an unexpected non-JSON response (the request may have timed out). Please try again.'
      );
    }
  }

  if (!response.ok) {
    const errMsg =
      payload && typeof payload === 'object' && 'error' in payload && typeof (payload as { error?: unknown }).error === 'string'
        ? (payload as { error: string }).error
        : `Request failed with status ${response.status}`;
    throw new Error(errMsg);
  }

  if (!payload || typeof payload !== 'object') {
    throw new Error(
      'Server returned an empty response (the request may have timed out). Please try again.'
    );
  }

  return payload as T;
}

export interface ExtractedCastCharacter {
  id: string;
  name: string;
  role: string;
  description: string;
}

export interface StoryboardApiResponse {
  characters?: ExtractedCastCharacter[];
  characterBible: string;
  styleNotes: string;
  musicPrompt: string;
  musicCuePrompts?: {
    heroicWarm: string;
    somberTense: string;
    joyfulFinale: string;
  };
  palette: PaletteSwatch[];
  groundingNotes?: string;
  groundingSources?: GroundingSource[];
  promptBeforeGrounding?: string;
  promptAfterGrounding?: string;
  scenes: Array<{
    title: string;
    narrationText: string;
    translationText: string;
    visualPrompt: string;
    motionPrompt: string;
    backgroundTone: 'daylight-paper' | 'moonlit-indigo' | 'warm-dusk';
    musicMood?: SceneMusicMood;
    characterIds?: string[];
    referenceMode?: ReferenceMode;
    durationSec: number;
  }>;
}

export function requestStoryboard(
  params: {
    title: string;
    nativeTitle: string;
    language: StoryLanguage;
    sourceText: string;
    useSearchGrounding?: boolean;
    preserveLockedCast?: boolean;
    lockedCharacters?: ExtractedCastCharacter[];
  },
  signal?: AbortSignal
) {
  return postJson<StoryboardApiResponse>('/api/pipeline/storyboard', params, signal);
}

export interface StudioArchiveSummary {
  series: string;
  project: string;
  archiveKey: string;
  publicBaseUrl: string;
  title: string;
  nativeTitle: string;
  subtitle: string;
  language: StoryLanguage;
  activeAudioLocale: StoryLanguage;
  availableLocales: StoryLanguage[];
  sceneCount: number;
  keyframesReady: number;
  videosReady: number;
  voicesReady: number;
  characterCount: number;
  characterSheetsReady: number;
  coverImage?: string;
  renders: Array<{ file: string; url: string; format: 'mp4' | 'webm' }>;
  locked?: boolean;
  historyCount?: number;
  updatedAt: number;
}

export interface ArchiveHistoryTake {
  historyRelPath: string;
  activeRelPath: string;
  version: string;
  fileName: string;
  department: string;
  sizeBytes: number;
  savedAt: number;
  url: string;
  mediaKind: 'image' | 'video' | 'audio' | 'text';
}

export interface CastLibraryEntry {
  archiveKey: string;
  series: string;
  project: string;
  title: string;
  nativeTitle: string;
  coverImage?: string;
  styleProfile: StyleProfile;
  characters: Array<{
    id: string;
    name: string;
    role: string;
    description: string;
    referenceSheetImage?: string;
  }>;
  updatedAt: number;
}

export function requestListArchives(signal?: AbortSignal) {
  return getJson<{ archives: StudioArchiveSummary[] }>('/api/archive/list', signal);
}

export function requestCastLibrary(signal?: AbortSignal) {
  return getJson<{ entries: CastLibraryEntry[] }>('/api/archive/cast-library', signal);
}

export function requestLoadArchive(series: string, project: string, signal?: AbortSignal) {
  const qs = new URLSearchParams({ series, project }).toString();
  return getJson<{ project: StoryProject }>(`/api/archive/load?${qs}`, signal);
}

export function requestSaveArchive(
  params: {
    series: string;
    projectSlug: string;
    project: StoryProject;
  },
  signal?: AbortSignal
) {
  return postJson<{
    series: string;
    project: string;
    archiveKey: string;
    publicBaseUrl: string;
    writtenFiles: number;
    syncedAt: number;
  }>('/api/archive/save', params, signal);
}

const ARCHIVE_UPLOAD_CHUNK_BYTES = 8 * 1024 * 1024; // 8 MB chunks stay safely below Cloud Run's 32 MB request limit

export async function requestUploadArchiveAsset(params: {
  series: string;
  projectSlug: string;
  relPath: string;
  blob: Blob;
  signal?: AbortSignal;
}): Promise<{ relPath: string; url: string }> {
  const totalBytes = params.blob.size;
  const totalChunks = Math.max(1, Math.ceil(totalBytes / ARCHIVE_UPLOAD_CHUNK_BYTES));
  let lastResult: { relPath: string; url: string } | null = null;

  for (let chunkIndex = 0; chunkIndex < totalChunks; chunkIndex++) {
    const start = chunkIndex * ARCHIVE_UPLOAD_CHUNK_BYTES;
    const end = Math.min(totalBytes, start + ARCHIVE_UPLOAD_CHUNK_BYTES);
    const chunkBlob = totalChunks === 1 ? params.blob : params.blob.slice(start, end);

    const qs = new URLSearchParams({
      series: params.series,
      project: params.projectSlug,
      relPath: params.relPath,
      chunkIndex: String(chunkIndex),
      totalChunks: String(totalChunks),
    }).toString();

    let uploadedChunk: { relPath: string; url: string } | null = null;
    const retryDelaysMs = [600, 1500, 3000];
    for (let attempt = 0; attempt <= retryDelaysMs.length; attempt++) {
      let response: Response;
      try {
        response = await fetch(`/api/archive/upload-asset?${qs}`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/octet-stream' },
          body: chunkBlob,
          cache: 'no-store',
          signal: params.signal,
        });
      } catch (networkErr) {
        if (params.signal?.aborted) throw networkErr;
        if (attempt < retryDelaysMs.length) {
          await new Promise((r) => setTimeout(r, retryDelaysMs[attempt]));
          continue;
        }
        throw new Error(
          `Network error while uploading ${params.relPath}. Click Save to resume from this file.`
        );
      }

      const rawText = await response.text();
      let payload: unknown = null;
      if (rawText.trim()) {
        try {
          payload = JSON.parse(rawText);
        } catch {
          payload = null;
        }
      }

      const validResult =
        response.ok &&
        payload &&
        typeof payload === 'object' &&
        'url' in payload &&
        typeof (payload as { url?: unknown }).url === 'string' &&
        'relPath' in payload &&
        typeof (payload as { relPath?: unknown }).relPath === 'string';

      if (validResult) {
        uploadedChunk = payload as { relPath: string; url: string };
        break;
      }

      const isTransient = !response.ok
        ? response.status === 429 ||
          response.status === 502 ||
          response.status === 503 ||
          response.status === 504
        : !payload;

      if (attempt < retryDelaysMs.length && isTransient && !params.signal?.aborted) {
        await new Promise((r) => setTimeout(r, retryDelaysMs[attempt]));
        continue;
      }

      const contentType = response.headers.get('content-type') || 'unknown';
      const errMsg =
        payload &&
        typeof payload === 'object' &&
        'error' in payload &&
        typeof (payload as { error?: unknown }).error === 'string'
          ? (payload as { error: string }).error
          : !response.ok
            ? `Failed to upload ${params.relPath} (HTTP ${response.status}). Click Save to resume.`
            : `Upload interrupted on ${params.relPath} (HTTP ${response.status}, ${contentType}). Click Save to resume.`;
      throw new Error(errMsg);
    }

    if (!uploadedChunk) {
      throw new Error(`Upload did not complete for ${params.relPath}. Click Save to resume.`);
    }
    lastResult = uploadedChunk;
  }

  if (!lastResult) {
    throw new Error(`No upload result returned for ${params.relPath}.`);
  }
  return lastResult;
}

export async function requestSaveArchiveRender(params: {
  series: string;
  projectSlug: string;
  locale: StoryLanguage;
  format: 'mp4' | 'webm';
  blob: Blob;
}): Promise<{ file: string; url: string }> {
  const file = `master_${params.locale === 'en' ? 'en' : 'zh'}.${params.format === 'webm' ? 'webm' : 'mp4'}`;
  // Use chunked binary upload for renders over 12 MB so large films never hit HTTP 413
  if (params.blob.size > 12 * 1024 * 1024) {
    const uploaded = await requestUploadArchiveAsset({
      series: params.series,
      projectSlug: params.projectSlug,
      relPath: `06_renders/${file}`,
      blob: params.blob,
    });
    return { file, url: uploaded.url };
  }

  const qs = new URLSearchParams({
    series: params.series,
    project: params.projectSlug,
    locale: params.locale,
    format: params.format,
  }).toString();
  const response = await fetch(`/api/archive/save-render?${qs}`, {
    method: 'POST',
    headers: {
      'Content-Type': params.format === 'mp4' ? 'video/mp4' : 'video/webm',
    },
    body: params.blob,
  });
  const payload = await response.json().catch(() => null);
  if (!response.ok) {
    throw new Error(payload?.error || `Failed to save render (${response.status})`);
  }
  return payload as { file: string; url: string };
}

export function requestSetArchiveLock(
  params: {
    series: string;
    projectSlug: string;
    locked: boolean;
  },
  signal?: AbortSignal
) {
  return postJson<{
    series: string;
    project: string;
    archiveKey: string;
    locked: boolean;
  }>('/api/archive/lock', params, signal);
}

export function requestArchiveHistory(series: string, project: string, signal?: AbortSignal) {
  const qs = new URLSearchParams({ series, project }).toString();
  return getJson<{
    series: string;
    project: string;
    locked: boolean;
    takes: ArchiveHistoryTake[];
  }>(`/api/archive/history?${qs}`, signal);
}

export interface ArchiveFileHashEntry {
  sha256: string;
  sizeBytes: number;
  url: string;
}

export function requestArchiveFileHashes(series: string, project: string, signal?: AbortSignal) {
  const qs = new URLSearchParams({ series, project }).toString();
  return getJson<{
    series: string;
    project: string;
    hashes: Record<string, ArchiveFileHashEntry>;
  }>(`/api/archive/hashes?${qs}`, signal);
}

export interface LocalArchiveExtraFile {
  relPath: string;
  sizeBytes: number;
  sha256: string;
  url: string;
  mimeType: string;
}

export function requestArchiveExtraFiles(series: string, project: string, signal?: AbortSignal) {
  const qs = new URLSearchParams({ series, project }).toString();
  return getJson<{
    series: string;
    project: string;
    files: LocalArchiveExtraFile[];
  }>(`/api/archive/extra-files?${qs}`, signal);
}

export function requestRestoreArchiveTake(
  params: {
    series: string;
    projectSlug: string;
    historyRelPath: string;
  },
  signal?: AbortSignal
) {
  return postJson<{
    activeRelPath: string;
    restoredFrom: string;
    url: string;
  }>('/api/archive/restore-take', params, signal);
}

export function requestExtractCast(
  params: {
    storyTitle: string;
    characterBible: string;
    scenes: Array<{
      id: string;
      title: string;
      narrationText: string;
      visualPrompt: string;
    }>;
  },
  signal?: AbortSignal
) {
  return postJson<{
    characters: ExtractedCastCharacter[];
    sceneTags: Record<string, string[]>;
  }>('/api/pipeline/extract-cast', params, signal);
}

export interface SplitBeatApiResponse {
  beats: Array<{
    title: string;
    narrationText: string;
    translationText: string;
    visualPrompt: string;
    motionPrompt: string;
    backgroundTone: 'daylight-paper' | 'moonlit-indigo' | 'warm-dusk';
    musicMood?: SceneMusicMood;
    characterIds?: string[];
    referenceMode?: ReferenceMode;
    durationSec: number;
  }>;
}

export function requestSplitBeat(
  params: {
    storyTitle: string;
    language: StoryLanguage;
    characterBible: string;
    characters?: ExtractedCastCharacter[];
    targetParts?: number;
    scene: {
      title: string;
      narrationText: string;
      translationText: string;
      visualPrompt: string;
      motionPrompt: string;
      backgroundTone: 'daylight-paper' | 'moonlit-indigo' | 'warm-dusk';
      musicMood?: SceneMusicMood;
      characterIds?: string[];
    };
  },
  signal?: AbortSignal
) {
  return postJson<SplitBeatApiResponse>('/api/pipeline/split-beat', params, signal);
}

export function requestStyleSheet(
  params: {
    title: string;
    styleProfile: StyleProfile;
    imageQuality: ImageQualityTier;
    character?: ExtractedCastCharacter;
    styleAnchorImage?: string;
  },
  signal?: AbortSignal
) {
  return postJson<{ imageDataUrl: string; modelUsed: string }>(
    '/api/pipeline/style-sheet',
    params,
    signal
  );
}

export function requestSceneKeyframe(
  params: {
    storyTitle: string;
    sceneTitle: string;
    visualPrompt: string;
    backgroundTone: 'daylight-paper' | 'moonlit-indigo' | 'warm-dusk';
    styleProfile: StyleProfile;
    imageQuality: ImageQualityTier;
    useCastMode?: boolean;
    characterReferences?: Array<{
      id: string;
      name: string;
      description: string;
      image?: string;
    }>;
    referenceSheetImage?: string;
    previousKeyframeImage?: string;
    referenceMode?: ReferenceMode;
  },
  signal?: AbortSignal
) {
  return postJson<{
    imageDataUrl: string;
    modelUsed: string;
    resolvedReferenceMode: 'full' | 'style-only';
  }>('/api/pipeline/keyframe', params, signal);
}

export function requestSceneVideo(
  params: {
    keyframeImage: string;
    motionPrompt: string;
    visualPrompt?: string;
    narrationText?: string;
    translationText?: string;
    language?: StoryLanguage;
    styleProfile: StyleProfile;
    characterReferences?: Array<{
      id: string;
      name: string;
      description: string;
      image?: string;
    }>;
    durationSec: number;
  },
  signal?: AbortSignal
) {
  return postJson<{
    videoDataUrl: string;
    mimeType: string;
    interactionId?: string;
    durationSec: number;
  }>('/api/pipeline/animate', params, signal);
}

export function requestSceneNarration(
  params: {
    text: string;
    language: StoryLanguage;
    voiceName: VoiceName;
    mood?: SceneMusicMood;
    pronunciationGuide?: string;
  },
  signal?: AbortSignal
) {
  return postJson<{ audioDataUrl: string }>('/api/pipeline/narration', params, signal);
}

export function requestOneTakeNarrationSession(
  params: {
    scenes: Array<{
      id: string;
      title: string;
      narrationText: string;
      musicMood?: SceneMusicMood;
      pronunciationNotes?: string;
    }>;
    language: StoryLanguage;
    voiceName: VoiceName;
    pronunciationGuide?: string;
  },
  signal?: AbortSignal
) {
  return postJson<{
    chaptersCount: number;
    masterTracks?: Array<{
      id: string;
      audioDataUrl: string;
      durationSec: number;
    }>;
    segments: Array<{
      sceneId: string;
      audioDataUrl: string;
      durationSec: number;
      pauseAfterSec?: number;
      masterTrackId?: string;
      masterStartSec?: number;
      masterEndSec?: number;
      source: 'one-take' | 'pickup-fallback';
    }>;
  }>('/api/pipeline/narration-session', params, signal);
}

export function requestAcousticMusic(
  params: { musicPrompt: string; mood?: SceneMusicMood },
  signal?: AbortSignal
) {
  return postJson<{ audioDataUrl: string; notes: string }>('/api/pipeline/music', params, signal);
}

export function estimateSpeechSeconds(text: string, language: StoryLanguage): number {
  const trimmed = text.trim();
  if (!trimmed) return 5;
  if (language === 'zh') {
    const cjkChars = trimmed.replace(/\s+/g, '').length;
    return Math.max(3, Math.ceil(cjkChars / 3.1 + 0.6));
  }
  const words = trimmed.split(/\s+/).filter(Boolean).length;
  return Math.max(3, Math.ceil(words / 2.15 + 0.6));
}

export function computeTargetVideoDurationSec(
  scene: Pick<StoryScene, 'durationSec' | 'narrationDurationSec' | 'narrationText'>,
  mode: VideoDurationMode,
  language: StoryLanguage
): number {
  if (mode && mode !== 'auto') {
    const parsed = parseInt(mode.replace(/[^0-9]/g, ''), 10);
    if (Number.isFinite(parsed)) {
      return Math.max(3, Math.min(15, parsed));
    }
  }
  if (scene.narrationDurationSec && scene.narrationDurationSec > 0) {
    // Strictly single-shot 3s–15s Omni Flash clip covering narration + dissolve tail
    return Math.max(3, Math.min(15, Math.ceil(scene.narrationDurationSec + 0.9)));
  }
  const estimated = estimateSpeechSeconds(scene.narrationText, language);
  return Math.max(3, Math.min(15, Math.ceil(Math.max(scene.durationSec || 6, estimated))));
}

export async function measureAudioDuration(dataUrl: string): Promise<number> {
  // Trim trailing WAV silence so quiet padding doesn't artificially inflate clip duration
  try {
    const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
    if (AudioCtx) {
      const res = await fetch(dataUrl);
      const buf = await res.arrayBuffer();
      const ctx = new AudioCtx();
      try {
        const decoded = await ctx.decodeAudioData(buf.slice(0));
        const channel = decoded.getChannelData(0);
        const sampleRate = decoded.sampleRate || 24000;
        const threshold = 0.008; // ~ -42 dB silence floor
        let lastAudibleIdx = channel.length - 1;
        while (lastAudibleIdx > 0 && Math.abs(channel[lastAudibleIdx]) < threshold) {
          lastAudibleIdx--;
        }
        const trimmedSec = Math.min(decoded.duration, lastAudibleIdx / sampleRate + 0.25);
        return Math.max(2.5, Math.ceil(trimmedSec * 10) / 10);
      } finally {
        await ctx.close().catch(() => {});
      }
    }
  } catch {
    // Fallback to HTMLAudioElement metadata below
  }

  return new Promise((resolve) => {
    const audio = new Audio();
    audio.preload = 'metadata';
    audio.onloadedmetadata = () => {
      const dur = Number.isFinite(audio.duration) ? audio.duration : 6;
      resolve(Math.max(2.5, Math.ceil(dur * 10) / 10));
    };
    audio.onerror = () => resolve(6);
    audio.src = dataUrl;
  });
}

export function measureVideoDuration(dataUrl: string): Promise<number | null> {
  return new Promise((resolve) => {
    const video = document.createElement('video');
    video.preload = 'metadata';
    video.onloadedmetadata = () => {
      const dur = Number.isFinite(video.duration) && video.duration > 0 ? Math.round(video.duration) : null;
      resolve(dur);
    };
    video.onerror = () => resolve(null);
    video.src = dataUrl;
  });
}
