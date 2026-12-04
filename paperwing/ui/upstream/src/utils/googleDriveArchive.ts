import type {
  CharacterProfile,
  LocaleAudioBundle,
  LocaleSceneAudio,
  MoodCueTrack,
  SceneMusicMood,
  StoryLanguage,
  StoryProject,
  StoryScene,
  StyleProfile,
} from '../types/studio';
import {
  countLocaleRecordedBeats,
  getProjectAudioLocale,
  sanitizeArchiveSegment,
  snapshotCurrentAudioLocale,
} from './audioLocales';
import {
  CROSSFADE_DURATION_SEC,
  END_CARD_DURATION_SEC,
  NARRATION_PREROLL_SEC,
  TITLE_CARD_DURATION_SEC,
  computeLocaleRenderFingerprint,
  getEffectiveSceneDuration,
} from './cinemaEngine';
import { clearCachedAccessToken } from './googleAuth';
import { loadProjectRendersFromDb } from './projectStorage';

const DRIVE_API_BASE = 'https://www.googleapis.com/drive/v3';
const DRIVE_UPLOAD_BASE = 'https://www.googleapis.com/upload/drive/v3';
const FOLDER_MIME = 'application/vnd.google-apps.folder';
const ROOT_STUDIO_FOLDER_NAME = 'Paperwing Studio';
const HISTORY_DIR_NAME = '_history';
const HISTORY_FILE_REGEX = /^(v(\d{3,}))_(\d{8}-\d{6})_(.+)$/;
const MULTIPART_THRESHOLD_BYTES = 4 * 1024 * 1024; // Use resumable upload for files >= 4 MB

const MIME_TO_EXT: Record<string, string> = {
  'image/png': '.png',
  'image/jpeg': '.jpg',
  'image/jpg': '.jpg',
  'image/webp': '.webp',
  'video/mp4': '.mp4',
  'video/webm': '.webm',
  'audio/wav': '.wav',
  'audio/x-wav': '.wav',
  'audio/wave': '.wav',
  'audio/mpeg': '.mp3',
  'audio/mp3': '.mp3',
  'audio/ogg': '.ogg',
};

const EXT_TO_MIME: Record<string, string> = {
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.webp': 'image/webp',
  '.mp4': 'video/mp4',
  '.webm': 'video/webm',
  '.wav': 'audio/wav',
  '.mp3': 'audio/mpeg',
  '.ogg': 'audio/ogg',
  '.json': 'application/json',
  '.txt': 'text/plain',
  '.md': 'text/markdown',
  '.srt': 'text/plain',
  '.sh': 'text/x-shellscript',
  '.mjs': 'text/javascript',
};

const VERSIONED_EXTS = new Set([
  '.png',
  '.jpg',
  '.jpeg',
  '.webp',
  '.mp4',
  '.webm',
  '.wav',
  '.mp3',
  '.ogg',
]);

export class DriveAuthExpiredError extends Error {
  constructor(
    message = 'Your Google Drive session expired. Please sign in with Google again.'
  ) {
    super(message);
    this.name = 'DriveAuthExpiredError';
  }
}

export interface DriveFileMeta {
  id: string;
  name: string;
  mimeType: string;
  parents?: string[];
  size?: string;
  modifiedTime?: string;
  webViewLink?: string;
  appProperties?: Record<string, string>;
}

export interface PlannedDriveFile {
  relPath: string;
  mimeType: string;
  blob: Blob;
  sha256: string;
  sizeBytes: number;
  versionHistory: boolean;
  renderFingerprint?: string;
}

export interface DriveSyncPlan {
  series: string;
  project: string;
  archiveKey: string;
  folderDisplayPath: string;
  existingProjectFolderId: string | null;
  isLockedInDrive: boolean;
  toCreate: PlannedDriveFile[];
  toUpdate: Array<{ file: PlannedDriveFile; existing: DriveFileMeta }>;
  unchangedCount: number;
  totalUploadBytes: number;
  renderNotices: string[];
}

export interface DriveSyncResult {
  series: string;
  project: string;
  archiveKey: string;
  projectFolderId: string;
  folderUrl: string;
  createdCount: number;
  updatedCount: number;
  skippedCount: number;
  syncedAt: number;
}

export interface DriveArchiveSummary {
  series: string;
  project: string;
  archiveKey: string;
  folderId: string;
  folderUrl: string;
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
  locked: boolean;
  updatedAt: number;
}

export interface DriveHistoryTake {
  fileId: string;
  parentFolderId: string;
  historyRelPath: string;
  activeRelPath: string;
  version: string;
  fileName: string;
  department: string;
  sizeBytes: number;
  savedAt: number;
  webViewLink?: string;
  mediaKind: 'image' | 'video' | 'audio' | 'text';
}

function escapeDriveQuery(val: string): string {
  return val.replace(/\\/g, '\\\\').replace(/'/g, "\\'");
}

function getExt(name: string): string {
  const idx = name.lastIndexOf('.');
  return idx >= 0 ? name.slice(idx).toLowerCase() : '';
}

function classifyMediaKind(ext: string): 'image' | 'video' | 'audio' | 'text' {
  if (['.png', '.jpg', '.jpeg', '.webp'].includes(ext)) return 'image';
  if (['.mp4', '.webm'].includes(ext)) return 'video';
  if (['.wav', '.mp3', '.ogg'].includes(ext)) return 'audio';
  return 'text';
}

function formatHistoryTimestamp(date = new Date()): string {
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${date.getUTCFullYear()}${pad(date.getUTCMonth() + 1)}${pad(date.getUTCDate())}-${pad(
    date.getUTCHours()
  )}${pad(date.getUTCMinutes())}${pad(date.getUTCSeconds())}`;
}

async function sha256Blob(blob: Blob): Promise<string> {
  const buf = await blob.arrayBuffer();
  if (globalThis.crypto?.subtle) {
    const digest = await globalThis.crypto.subtle.digest('SHA-256', buf);
    const bytes = new Uint8Array(digest);
    let hex = '';
    for (let i = 0; i < bytes.length; i++) {
      hex += bytes[i].toString(16).padStart(2, '0');
    }
    return hex;
  }
  // Fallback fingerprint if SubtleCrypto unavailable
  const bytes = new Uint8Array(buf);
  let hash = 2166136261;
  for (let i = 0; i < bytes.length; i++) {
    hash ^= bytes[i];
    hash = Math.imul(hash, 16777619);
  }
  return `${bytes.length}-${(hash >>> 0).toString(16)}`;
}

async function blobToDataUrl(blob: Blob, fallbackMime: string): Promise<string> {
  const typedBlob = blob.type ? blob : new Blob([blob], { type: fallbackMime });
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onloadend = () => {
      if (typeof reader.result === 'string') {
        resolve(reader.result);
      } else {
        reject(new Error('Failed to decode media from Google Drive.'));
      }
    };
    reader.onerror = () => reject(new Error('Failed to read Google Drive media stream.'));
    reader.readAsDataURL(typedBlob);
  });
}

async function driveFetch(
  token: string,
  url: string,
  init?: RequestInit
): Promise<Response> {
  const retryDelays = [500, 1500, 3000];
  for (let attempt = 0; attempt <= retryDelays.length; attempt++) {
    const headers = new Headers(init?.headers || {});
    if (!headers.has('Authorization')) {
      headers.set('Authorization', `Bearer ${token}`);
    }
    const response = await fetch(url, { ...init, headers });
    if (response.status === 401) {
      clearCachedAccessToken();
      throw new DriveAuthExpiredError();
    }
    if (
      (response.status === 429 ||
        response.status === 500 ||
        response.status === 502 ||
        response.status === 503 ||
        response.status === 504) &&
      attempt < retryDelays.length
    ) {
      await new Promise((r) => setTimeout(r, retryDelays[attempt]));
      continue;
    }
    return response;
  }
  throw new Error('Google Drive request failed after multiple retries.');
}

async function driveJson<T>(token: string, url: string, init?: RequestInit): Promise<T> {
  const res = await driveFetch(token, url, init);
  if (!res.ok) {
    const text = await res.text().catch(() => '');
    if (
      res.status === 403 &&
      (text.includes('ACCESS_TOKEN_SCOPE_INSUFFICIENT') ||
        text.toLowerCase().includes('insufficient authentication scopes'))
    ) {
      clearCachedAccessToken();
      throw new DriveAuthExpiredError(
        'Google Drive permission is missing from this sign-in session. Click "Sign in with Google" again and check the Google Drive access checkbox before clicking Continue.'
      );
    }
    let msg = `Google Drive request failed (${res.status})`;
    try {
      const parsed = JSON.parse(text);
      if (parsed?.error?.message) msg = parsed.error.message;
    } catch {
      if (text.trim()) msg = text.slice(0, 180);
    }
    throw new Error(msg);
  }
  return (await res.json()) as T;
}

async function listDriveChildren(
  token: string,
  parentId: string,
  extraFilter?: string
): Promise<DriveFileMeta[]> {
  const items: DriveFileMeta[] = [];
  let pageToken: string | undefined;
  const qParts = [`'${escapeDriveQuery(parentId)}' in parents`, 'trashed = false'];
  if (extraFilter) qParts.push(extraFilter);
  const q = qParts.join(' and ');

  do {
    const params = new URLSearchParams({
      q,
      fields: 'nextPageToken,files(id,name,mimeType,parents,size,modifiedTime,webViewLink,appProperties)',
      pageSize: '200',
      spaces: 'drive',
    });
    if (pageToken) params.set('pageToken', pageToken);
    const data = await driveJson<{ nextPageToken?: string; files?: DriveFileMeta[] }>(
      token,
      `${DRIVE_API_BASE}/files?${params.toString()}`
    );
    if (Array.isArray(data.files)) {
      items.push(...data.files);
    }
    pageToken = data.nextPageToken;
  } while (pageToken);

  return items;
}

async function findChildFolder(
  token: string,
  parentId: string,
  name: string
): Promise<DriveFileMeta | null> {
  const q = [
    `'${escapeDriveQuery(parentId)}' in parents`,
    `name = '${escapeDriveQuery(name)}'`,
    `mimeType = '${FOLDER_MIME}'`,
    'trashed = false',
  ].join(' and ');
  const params = new URLSearchParams({
    q,
    fields: 'files(id,name,mimeType,webViewLink,modifiedTime)',
    pageSize: '1',
    spaces: 'drive',
  });
  const data = await driveJson<{ files?: DriveFileMeta[] }>(
    token,
    `${DRIVE_API_BASE}/files?${params.toString()}`
  );
  return data.files?.[0] || null;
}

async function createFolder(
  token: string,
  parentId: string,
  name: string
): Promise<DriveFileMeta> {
  return driveJson<DriveFileMeta>(
    token,
    `${DRIVE_API_BASE}/files?fields=id,name,mimeType,webViewLink`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        name,
        mimeType: FOLDER_MIME,
        parents: [parentId],
      }),
    }
  );
}

async function ensureFolder(
  token: string,
  parentId: string,
  name: string,
  cache?: Map<string, string>
): Promise<string> {
  const cacheKey = `${parentId}/${name}`;
  const cached = cache?.get(cacheKey);
  if (cached) return cached;

  const existing = await findChildFolder(token, parentId, name);
  if (existing) {
    cache?.set(cacheKey, existing.id);
    return existing.id;
  }
  const created = await createFolder(token, parentId, name);
  cache?.set(cacheKey, created.id);
  return created.id;
}

async function ensureRelativeSubfolder(
  token: string,
  rootFolderId: string,
  relDir: string,
  cache: Map<string, string>
): Promise<string> {
  const parts = relDir.split('/').filter(Boolean);
  let currentId = rootFolderId;
  for (const part of parts) {
    currentId = await ensureFolder(token, currentId, part, cache);
  }
  return currentId;
}

async function indexDriveFolderTree(
  token: string,
  rootFolderId: string
): Promise<{
  filesByRelPath: Map<string, DriveFileMeta>;
  foldersByRelPath: Map<string, string>;
}> {
  const filesByRelPath = new Map<string, DriveFileMeta>();
  const foldersByRelPath = new Map<string, string>();
  foldersByRelPath.set('', rootFolderId);

  const walk = async (folderId: string, prefix: string) => {
    const children = await listDriveChildren(token, folderId);
    for (const child of children) {
      if (child.name === HISTORY_DIR_NAME) continue;
      const rel = prefix ? `${prefix}/${child.name}` : child.name;
      if (child.mimeType === FOLDER_MIME) {
        foldersByRelPath.set(rel, child.id);
        await walk(child.id, rel);
      } else {
        filesByRelPath.set(rel, child);
      }
    }
  };

  await walk(rootFolderId, '');
  return { filesByRelPath, foldersByRelPath };
}

async function downloadDriveBlob(token: string, fileId: string): Promise<Blob> {
  const res = await driveFetch(token, `${DRIVE_API_BASE}/files/${encodeURIComponent(fileId)}?alt=media`);
  if (!res.ok) {
    throw new Error(`Failed to download file ${fileId} from Google Drive (${res.status}).`);
  }
  return res.blob();
}

async function downloadDriveText(token: string, fileId: string): Promise<string> {
  const blob = await downloadDriveBlob(token, fileId);
  return blob.text();
}

async function archiveDriveFileToHistory(
  token: string,
  existing: DriveFileMeta,
  parentFolderId: string,
  folderCache: Map<string, string>
): Promise<void> {
  const historyFolderId = await ensureFolder(token, parentFolderId, HISTORY_DIR_NAME, folderCache);
  const existingHist = await listDriveChildren(token, historyFolderId);
  let maxVer = 0;
  for (const hf of existingHist) {
    const m = hf.name.match(HISTORY_FILE_REGEX);
    if (m) {
      const n = Number.parseInt(m[2], 10);
      if (Number.isFinite(n) && n > maxVer) maxVer = n;
    }
  }
  const nextVer = `v${String(maxVer + 1).padStart(3, '0')}`;
  const historyName = `${nextVer}_${formatHistoryTimestamp()}_${existing.name}`;

  await driveJson<DriveFileMeta>(
    token,
    `${DRIVE_API_BASE}/files/${encodeURIComponent(existing.id)}/copy?fields=id,name`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        name: historyName,
        parents: [historyFolderId],
      }),
    }
  );
}

async function uploadFileMultipart(params: {
  token: string;
  fileId?: string;
  parentFolderId?: string;
  name: string;
  mimeType: string;
  blob: Blob;
  appProperties: Record<string, string>;
}): Promise<DriveFileMeta> {
  const boundary = `paperwing_${Date.now()}_${Math.random().toString(36).slice(2)}`;
  const metadata: Record<string, unknown> = {
    name: params.name,
    mimeType: params.mimeType,
    appProperties: params.appProperties,
  };
  if (!params.fileId && params.parentFolderId) {
    metadata.parents = [params.parentFolderId];
  }

  const preamble =
    `--${boundary}\r\n` +
    `Content-Type: application/json; charset=UTF-8\r\n\r\n` +
    `${JSON.stringify(metadata)}\r\n` +
    `--${boundary}\r\n` +
    `Content-Type: ${params.mimeType}\r\n\r\n`;
  const closing = `\r\n--${boundary}--`;

  const bodyBlob = new Blob([preamble, params.blob, closing], {
    type: `multipart/related; boundary=${boundary}`,
  });

  const url = params.fileId
    ? `${DRIVE_UPLOAD_BASE}/files/${encodeURIComponent(params.fileId)}?uploadType=multipart&fields=id,name,size,appProperties`
    : `${DRIVE_UPLOAD_BASE}/files?uploadType=multipart&fields=id,name,size,appProperties`;

  return driveJson<DriveFileMeta>(params.token, url, {
    method: params.fileId ? 'PATCH' : 'POST',
    headers: { 'Content-Type': `multipart/related; boundary=${boundary}` },
    body: bodyBlob,
  });
}

async function uploadFileResumable(params: {
  token: string;
  fileId?: string;
  parentFolderId?: string;
  name: string;
  mimeType: string;
  blob: Blob;
  appProperties: Record<string, string>;
}): Promise<DriveFileMeta> {
  const metadata: Record<string, unknown> = {
    name: params.name,
    mimeType: params.mimeType,
    appProperties: params.appProperties,
  };
  if (!params.fileId && params.parentFolderId) {
    metadata.parents = [params.parentFolderId];
  }

  const initUrl = params.fileId
    ? `${DRIVE_UPLOAD_BASE}/files/${encodeURIComponent(params.fileId)}?uploadType=resumable&fields=id,name,size,appProperties`
    : `${DRIVE_UPLOAD_BASE}/files?uploadType=resumable&fields=id,name,size,appProperties`;

  const initRes = await driveFetch(params.token, initUrl, {
    method: params.fileId ? 'PATCH' : 'POST',
    headers: {
      'Content-Type': 'application/json; charset=UTF-8',
      'X-Upload-Content-Type': params.mimeType,
      'X-Upload-Content-Length': String(params.blob.size),
    },
    body: JSON.stringify(metadata),
  });

  if (!initRes.ok) {
    const errText = await initRes.text().catch(() => '');
    throw new Error(`Failed to initiate Google Drive resumable upload (${initRes.status}): ${errText.slice(0, 120)}`);
  }

  const uploadUrl = initRes.headers.get('Location');
  if (!uploadUrl) {
    throw new Error('Google Drive did not return a resumable upload session URL.');
  }

  const putRes = await driveFetch(params.token, uploadUrl, {
    method: 'PUT',
    headers: {
      'Content-Type': params.mimeType,
    },
    body: params.blob,
  });

  if (!putRes.ok) {
    const errText = await putRes.text().catch(() => '');
    throw new Error(`Failed to upload "${params.name}" to Google Drive (${putRes.status}): ${errText.slice(0, 120)}`);
  }

  return (await putRes.json()) as DriveFileMeta;
}

async function uploadDriveFile(params: {
  token: string;
  fileId?: string;
  parentFolderId?: string;
  name: string;
  mimeType: string;
  blob: Blob;
  sha256: string;
  relPath: string;
  renderFingerprint?: string;
}): Promise<DriveFileMeta> {
  const appProperties: Record<string, string> = {
    sha256: params.sha256,
    studioRelPath: params.relPath,
  };
  if (params.renderFingerprint) {
    appProperties.renderFingerprint = params.renderFingerprint;
  }
  if (params.blob.size >= MULTIPART_THRESHOLD_BYTES) {
    return uploadFileResumable({ ...params, appProperties });
  }
  return uploadFileMultipart({ ...params, appProperties });
}

// --- Studio File Packaging (matches server/studioArchive.ts 6-department structure) ---

function sceneFolderSlug(scene: StoryScene, idx: number): string {
  const num = String(idx + 1).padStart(2, '0');
  const asciiTitle = String(scene.title || '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 28);
  const safeId = sanitizeArchiveSegment(scene.id, `beat-${num}`).slice(0, 24);
  return `scene_${num}_${asciiTitle || safeId}`;
}

function formatSrtTime(sec: number): string {
  const clamped = Math.max(0, sec);
  const hours = Math.floor(clamped / 3600);
  const minutes = Math.floor((clamped % 3600) / 60);
  const seconds = Math.floor(clamped % 60);
  const millis = Math.round((clamped - Math.floor(clamped)) * 1000);
  return `${String(hours).padStart(2, '0')}:${String(minutes).padStart(2, '0')}:${String(
    seconds
  ).padStart(2, '0')},${String(millis).padStart(3, '0')}`;
}

function projectSceneForLocale(
  proj: StoryProject,
  scene: StoryScene,
  targetLocale: StoryLanguage,
  activeLocale: StoryLanguage
): StoryScene {
  const ls = proj.audioLocales?.[targetLocale]?.scenes?.[scene.id];
  if (!ls) {
    if (targetLocale === activeLocale) return scene;
    return {
      ...scene,
      narrationText: scene.translationText || scene.narrationText,
      translationText: scene.narrationText,
      narrationAudio: undefined,
      narrationDurationSec: undefined,
      oneTakeTrackId: undefined,
      oneTakeStartSec: undefined,
      oneTakeEndSec: undefined,
    };
  }
  return {
    ...scene,
    narrationText: ls.narrationText ?? (targetLocale === activeLocale ? scene.narrationText : scene.translationText),
    translationText: ls.translationText ?? (targetLocale === activeLocale ? scene.translationText : scene.narrationText),
    narrationAudio: ls.narrationAudio,
    narrationDurationSec: ls.narrationDurationSec,
    oneTakeTrackId: ls.oneTakeTrackId,
    oneTakeStartSec: ls.oneTakeStartSec,
    oneTakeEndSec: ls.oneTakeEndSec,
  };
}

function resolveLocaleEffectiveDuration(
  proj: StoryProject,
  locale: StoryLanguage,
  activeLocale: StoryLanguage,
  idx: number
): number {
  const scene = proj.scenes[idx];
  const nextScene = proj.scenes[idx + 1] ?? null;
  const locScene = projectSceneForLocale(proj, scene, locale, activeLocale);
  const locNext = nextScene ? projectSceneForLocale(proj, nextScene, locale, activeLocale) : null;
  const masterTracks =
    locale === activeLocale
      ? proj.masterNarrationTracks || proj.audioLocales?.[locale]?.masterNarrationTracks
      : proj.audioLocales?.[locale]?.masterNarrationTracks;
  return getEffectiveSceneDuration(locScene, idx === proj.scenes.length - 1, locNext, masterTracks);
}

function buildSrt(
  proj: StoryProject,
  mode: 'zh' | 'en' | 'bilingual',
  activeLocale: StoryLanguage
): string {
  const timingLocale: StoryLanguage = mode === 'bilingual' ? activeLocale : mode;
  let cursor = TITLE_CARD_DURATION_SEC;
  const blocks: string[] = [];
  proj.scenes.forEach((scene, idx) => {
    const dur = resolveLocaleEffectiveDuration(proj, timingLocale, activeLocale, idx);
    const start = cursor;
    const end = cursor + Math.max(0.5, dur - 0.15);
    cursor += dur;

    const zhScene = projectSceneForLocale(proj, scene, 'zh', activeLocale);
    const enScene = projectSceneForLocale(proj, scene, 'en', activeLocale);
    const zhText = zhScene.narrationText || (activeLocale === 'zh' ? scene.narrationText : scene.translationText);
    const enText = enScene.narrationText || (activeLocale === 'en' ? scene.narrationText : scene.translationText);

    let body = '';
    if (mode === 'zh') body = zhText || enText;
    else if (mode === 'en') body = enText || zhText;
    else {
      const primary = activeLocale === 'zh' ? zhText : enText;
      const secondary = activeLocale === 'zh' ? enText : zhText;
      body = [primary, secondary]
        .filter((line, i, arr) => Boolean(line) && arr.indexOf(line) === i)
        .join('\n');
    }
    blocks.push(`${idx + 1}\n${formatSrtTime(start)} --> ${formatSrtTime(end)}\n${body.trim()}\n`);
  });
  return blocks.join('\n');
}

function buildRebuildFilmMjs(): string {
  return `#!/usr/bin/env node
/**
 * Paperwing Studio — Standalone Offline FFmpeg Film Rebuilder
 *
 * Reconstructs an H.264/AAC MP4 directly from this downloaded Drive folder
 * without needing a browser. Swap any keyframe, clip, voiceover WAV, music cue,
 * or SRT subtitle on disk and run:
 *
 *   ./scripts/rebuild_film.sh --locale zh
 *   ./scripts/rebuild_film.sh --locale en --subtitles mux
 */
import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, '..');

function parseArgs(argv) {
  const opts = { locale: null, subtitles: 'mux', output: null, musicVolume: null };
  for (let i = 0; i < argv.length; i++) {
    const arg = argv[i];
    if (arg === '--locale' && argv[i + 1]) opts.locale = argv[++i];
    else if (arg === '--subtitles' && argv[i + 1]) opts.subtitles = argv[++i];
    else if (arg === '--output' && argv[i + 1]) opts.output = argv[++i];
    else if (arg === '--music-volume' && argv[i + 1]) opts.musicVolume = Number(argv[++i]);
  }
  return opts;
}

function runFfmpeg(args, label) {
  const res = spawnSync('ffmpeg', ['-y', '-hide_banner', '-loglevel', 'error', ...args], {
    stdio: 'inherit',
    shell: false,
  });
  if (res.status !== 0) {
    throw new Error(\`FFmpeg failed during \${label} (exit \${res.status})\`);
  }
}

function resolveFile(rel) {
  if (!rel) return null;
  const p = path.resolve(ROOT, rel);
  return fs.existsSync(p) ? p : null;
}

function main() {
  const opts = parseArgs(process.argv.slice(2));
  const timelinePath = path.join(ROOT, '06_renders', 'timeline.json');
  if (!fs.existsSync(timelinePath)) {
    throw new Error('Missing 06_renders/timeline.json.');
  }
  const timeline = JSON.parse(fs.readFileSync(timelinePath, 'utf8'));
  const locale = opts.locale || timeline.activeLocale || timeline.activeAudioLocale || 'zh';
  const musicVol = Number.isFinite(opts.musicVolume)
    ? Math.max(0, Math.min(1, opts.musicVolume))
    : Number(timeline.musicVolume ?? 0.25);

  const localeTimeline = timeline.locales?.[locale] || timeline.locales?.[timeline.activeLocale] || null;
  const scenes = localeTimeline?.scenes || timeline.scenes || [];
  if (scenes.length === 0) {
    throw new Error('Timeline has no scenes to render.');
  }

  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'paperwing-rebuild-'));
  try {
    const renderedSegments = [];
    for (let i = 0; i < scenes.length; i++) {
      const seg = scenes[i];
      const dur = Math.max(2, Number(seg.effectiveDurationSec || seg.durationSec) || 6);
      const outSeg = path.join(tmpDir, \`seg_\${String(i + 1).padStart(2, '0')}.mp4\`);
      const useVideo = seg.motionMode !== 'cutout-2d';
      const clipPath = useVideo ? resolveFile(seg.videoClipPath) : null;
      const keyframePath = resolveFile(seg.keyframePath);
      const voPath = resolveFile(seg.voiceoverPath || seg.voiceoverPaths?.[locale]);

      const args = [];
      if (clipPath) {
        args.push('-i', clipPath);
      } else if (keyframePath) {
        args.push('-loop', '1', '-i', keyframePath);
      } else {
        args.push('-f', 'lavfi', '-i', \`color=c=0xFAF8F3:s=1280x720:r=30:d=\${dur}\`);
      }

      if (voPath) {
        args.push('-i', voPath);
      } else {
        args.push('-f', 'lavfi', '-i', 'anullsrc=channel_layout=stereo:sample_rate=48000');
      }

      const vf = clipPath
        ? \`scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720,fps=30,tpad=stop_mode=clone:stop_duration=\${dur},format=yuv420p\`
        : 'scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720,fps=30,format=yuv420p';
      args.push(
        '-t', String(dur),
        '-map', '0:v:0',
        '-map', '1:a:0',
        '-vf', vf,
        '-af', \`apad=whole_dur=\${dur},aresample=48000\`,
        '-c:v', 'libx264',
        '-preset', 'veryfast',
        '-crf', '18',
        '-c:a', 'aac',
        '-b:a', '192k',
        '-ar', '48000',
        '-ac', '2',
        outSeg
      );

      runFfmpeg(args, \`scene \${i + 1}\`);
      renderedSegments.push(outSeg);
    }

    const concatListPath = path.join(tmpDir, 'concat.txt');
    fs.writeFileSync(
      concatListPath,
      renderedSegments.map((p) => \`file '\${p.replace(/'/g, "'\\\\''")}'\`).join('\\n') + '\\n',
      'utf8'
    );

    const stitchedPath = path.join(tmpDir, 'stitched.mp4');
    runFfmpeg(['-f', 'concat', '-safe', '0', '-i', concatListPath, '-c', 'copy', stitchedPath], 'scene concat');

    const musicCandidate =
      resolveFile(timeline.music?.cues?.['heroic-warm']) ||
      resolveFile(timeline.music?.master) ||
      resolveFile(timeline.music?.cues?.['joyful-finale']) ||
      resolveFile(timeline.music?.cues?.['somber-tense']);

    const mixedPath = path.join(tmpDir, 'mixed.mp4');
    if (musicCandidate && musicVol > 0.01) {
      const duckedVol = (musicVol * 0.45).toFixed(3);
      runFfmpeg(
        [
          '-i', stitchedPath,
          '-stream_loop', '-1', '-i', musicCandidate,
          '-filter_complex',
          \`[1:a]volume=\${duckedVol},aresample=48000[bg];[0:a][bg]amix=inputs=2:duration=first:dropout_transition=2:normalize=0[aout]\`,
          '-map', '0:v:0',
          '-map', '[aout]',
          '-c:v', 'copy',
          '-c:a', 'aac',
          '-b:a', '192k',
          '-ar', '48000',
          '-ac', '2',
          '-shortest',
          mixedPath,
        ],
        'music mix'
      );
    } else {
      fs.copyFileSync(stitchedPath, mixedPath);
    }

    const outPath = opts.output
      ? path.resolve(process.cwd(), opts.output)
      : path.join(ROOT, '06_renders', \`rebuilt_\${locale}.mp4\`);
    fs.mkdirSync(path.dirname(outPath), { recursive: true });

    const srtPath =
      resolveFile(\`05_subtitles/captions_\${locale}.srt\`) ||
      resolveFile('05_subtitles/captions_bilingual.srt');

    if (opts.subtitles === 'mux' && srtPath) {
      runFfmpeg(
        [
          '-i', mixedPath,
          '-i', srtPath,
          '-c:v', 'copy',
          '-c:a', 'copy',
          '-c:s', 'mov_text',
          '-metadata:s:s:0', \`language=\${locale === 'zh' ? 'zho' : 'eng'}\`,
          '-movflags', '+faststart',
          outPath,
        ],
        'subtitle mux'
      );
    } else {
      runFfmpeg(['-i', mixedPath, '-c', 'copy', '-movflags', '+faststart', outPath], 'final faststart');
    }

    console.log(\`Rebuilt film saved to: \${outPath}\`);
  } finally {
    fs.rmSync(tmpDir, { recursive: true, force: true });
  }
}

main();
`;
}

function buildRebuildFilmSh(): string {
  return [
    '#!/usr/bin/env bash',
    'set -euo pipefail',
    'SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"',
    'exec node "${SCRIPT_DIR}/rebuild_film.mjs" "$@"',
    '',
  ].join('\n');
}

function buildArtDirectionMd(project: StoryProject): string {
  const sp = project.styleProfile;
  const paletteLines = (sp.palette || [])
    .map((p) => `- **${p.name}** (\`${p.hex}\`): ${p.usage}`)
    .join('\n');
  const charLines = (project.characters || [])
    .map((c) => `### ${c.name} (\`${c.id}\`) — ${c.role}\n\n${c.description}`)
    .join('\n\n');
  return [
    `# Art Direction & Visual Bible — ${project.nativeTitle} (${project.title})`,
    '',
    `- **Paper Texture:** ${sp.paperTexture}`,
    `- **Edge Craft:** ${sp.edgeStyle}`,
    `- **Backdrop Style:** ${sp.backdropStyle}`,
    '',
    '## Painted Tissue Palette',
    paletteLines || '_No swatches defined._',
    '',
    '## Combined Character Bible',
    sp.characterBible || '_None_',
    '',
    '## Art Direction Notes',
    sp.styleNotes || '_None_',
    '',
    '## Cast Roster',
    charLines || '_No individual cast cards extracted._',
    '',
  ].join('\n');
}

function buildScenePromptsTxt(scene: StoryScene, idx: number): string {
  return [
    `SCENE ${String(idx + 1).padStart(2, '0')} — ${scene.title} (${scene.id})`,
    `Duration: ${scene.durationSec}s | Motion: ${scene.motionMode} | Tone: ${scene.backgroundTone} | Mood: ${scene.musicMood || 'heroic-warm'}`,
    `Cast IDs: ${(scene.characterIds || []).join(', ') || '(none)'}`,
    '',
    '[NARRATION]',
    scene.narrationText || '',
    '',
    '[TRANSLATION]',
    scene.translationText || '',
    '',
    '[VISUAL PROMPT]',
    scene.visualPrompt || '',
    '',
    '[MOTION PROMPT]',
    scene.motionPrompt || '',
    '',
  ].join('\n');
}

async function resolveMediaToBlob(
  value: string | undefined,
  defaultExt: string
): Promise<{ blob: Blob; ext: string; mimeType: string } | null> {
  if (!value || !value.trim()) return null;

  if (value.startsWith('data:')) {
    const commaIdx = value.indexOf(',');
    if (commaIdx === -1) return null;
    const header = value.slice(0, commaIdx);
    const match = header.match(/^data:([^;]+);base64$/i);
    if (!match) return null;
    const mimeType = match[1].toLowerCase().trim();
    const ext = MIME_TO_EXT[mimeType] || defaultExt;
    const b64 = value.slice(commaIdx + 1);
    const binaryStr = atob(b64);
    const bytes = new Uint8Array(binaryStr.length);
    for (let i = 0; i < binaryStr.length; i++) {
      bytes[i] = binaryStr.charCodeAt(i);
    }
    return {
      blob: new Blob([bytes], { type: mimeType }),
      ext,
      mimeType,
    };
  }

  if (value.startsWith('/assets/') || value.startsWith('/src/assets/') || value.startsWith('blob:')) {
    try {
      const res = await fetch(value);
      if (!res.ok) return null;
      const blob = await res.blob();
      if (blob.size === 0) return null;
      const cleanPath = value.split('?')[0];
      const urlExt = getExt(cleanPath);
      const mimeType = (blob.type || EXT_TO_MIME[urlExt] || EXT_TO_MIME[defaultExt] || 'application/octet-stream')
        .split(';')[0]
        .trim()
        .toLowerCase();
      const ext = MIME_TO_EXT[mimeType] || (urlExt && EXT_TO_MIME[urlExt] ? urlExt : defaultExt);
      return { blob, ext, mimeType };
    } catch {
      return null;
    }
  }

  return null;
}

async function makePlannedFile(
  relPath: string,
  content: Blob | string,
  mimeType: string,
  versionHistory = false,
  renderFingerprint?: string
): Promise<PlannedDriveFile> {
  const blob =
    typeof content === 'string'
      ? new Blob([content], { type: `${mimeType}; charset=utf-8` })
      : content;
  const sha256 = await sha256Blob(blob);
  return {
    relPath,
    mimeType,
    blob,
    sha256,
    sizeBytes: blob.size,
    versionHistory,
    renderFingerprint,
  };
}

interface BuiltDrivePackage {
  files: PlannedDriveFile[];
  renderNotices: string[];
  liveRenderFingerprints: Record<StoryLanguage, string>;
  includedRenderPaths: Set<string>;
}

async function buildProjectDriveFiles(params: {
  project: StoryProject;
  series: string;
  projectSlug: string;
  onProgress?: (text: string) => void;
}): Promise<BuiltDrivePackage> {
  const { series, projectSlug } = params;
  const proj = snapshotCurrentAudioLocale(params.project);
  const activeLocale = getProjectAudioLocale(proj);
  const plannedMap = new Map<string, PlannedDriveFile>();

  const addFile = async (
    relPath: string,
    content: Blob | string,
    mimeType: string,
    versionHistory = false,
    renderFingerprint?: string
  ) => {
    plannedMap.set(
      relPath,
      await makePlannedFile(relPath, content, mimeType, versionHistory, renderFingerprint)
    );
  };

  const addMedia = async (
    relBaseWithoutExt: string,
    val: string | undefined,
    defaultExt: string
  ): Promise<string | undefined> => {
    const resolved = await resolveMediaToBlob(val, defaultExt);
    if (!resolved) return undefined;
    const relPath = `${relBaseWithoutExt}${resolved.ext}`;
    await addFile(relPath, resolved.blob, resolved.mimeType, true);
    return relPath;
  };

  params.onProgress?.('Packaging story, lookdev, and scene assets...');

  // 01_story
  await addFile('01_story/manuscript.txt', (proj.sourceText || '').trim() + '\n', 'text/plain', true);
  await addFile(
    '01_story/pronunciation_guide.txt',
    (proj.pronunciationGuide || '').trim() + '\n',
    'text/plain'
  );
  if (proj.groundingTrace || (proj.groundingSources && proj.groundingSources.length > 0)) {
    await addFile(
      '01_story/grounding_trace.json',
      JSON.stringify(
        {
          useSearchGrounding: Boolean(proj.useSearchGrounding),
          sources: proj.groundingSources ?? [],
          trace: proj.groundingTrace ?? null,
        },
        null,
        2
      ) + '\n',
      'application/json'
    );
  }

  // 02_lookdev
  const coverPath = await addMedia('02_lookdev/cover', proj.coverImage, '.jpg');
  const masterSheetPath = await addMedia(
    '02_lookdev/master_reference_sheet',
    proj.referenceSheetImage,
    '.png'
  );

  await addFile(
    '02_lookdev/style_bible.json',
    JSON.stringify(proj.styleProfile, null, 2) + '\n',
    'application/json'
  );
  await addFile('02_lookdev/art_direction.md', buildArtDirectionMd(proj), 'text/markdown');

  const manifestCharacters: Array<{
    id: string;
    name: string;
    role: string;
    folder: string;
    referenceSheetPath?: string;
  }> = [];

  for (const ch of proj.characters ?? []) {
    const safeId = sanitizeArchiveSegment(ch.id, 'character');
    const folder = `02_lookdev/characters/${safeId}`;
    const sheetPath = await addMedia(`${folder}/reference_sheet`, ch.referenceSheetImage, '.png');
    await addFile(
      `${folder}/character.json`,
      JSON.stringify(
        {
          id: ch.id,
          name: ch.name,
          role: ch.role,
          description: ch.description,
          referenceSheetPath: sheetPath,
        },
        null,
        2
      ) + '\n',
      'application/json'
    );
    manifestCharacters.push({
      id: ch.id,
      name: ch.name,
      role: ch.role,
      folder,
      referenceSheetPath: sheetPath,
    });
  }

  // Locale audio & narration
  const localeBundles = proj.audioLocales || {};
  const availableLocales = (['zh', 'en'] as StoryLanguage[]).filter((l) => Boolean(localeBundles[l]));
  if (!availableLocales.includes(activeLocale)) availableLocales.push(activeLocale);

  const manifestLocales: Record<
    string,
    {
      language: StoryLanguage;
      voiceName: string;
      scriptPath: string;
      timingMapPath: string;
      masterTrackPaths: Record<string, string>;
    }
  > = {};

  for (const loc of availableLocales) {
    const bundle = localeBundles[loc];
    if (!bundle) continue;
    const masterTrackPaths: Record<string, string> = {};
    for (const [trackId, trackVal] of Object.entries(bundle.masterNarrationTracks || {})) {
      const safeTrack = sanitizeArchiveSegment(trackId, 'master');
      const p = await addMedia(
        `04_audio/narration/${loc}/one_take_${safeTrack}`,
        trackVal,
        '.wav'
      );
      if (p) masterTrackPaths[trackId] = p;
    }

    const scriptPath = `01_story/scripts/${loc}.json`;
    const timingMapPath = `04_audio/narration/${loc}/timing_map.json`;
    await addFile(
      scriptPath,
      JSON.stringify(
        {
          language: loc,
          voiceName: bundle.voiceName,
          pronunciationGuide: bundle.pronunciationGuide || '',
          scenes: proj.scenes.map((sc, idx) => {
            const ls = bundle.scenes?.[sc.id];
            return {
              sceneId: sc.id,
              index: idx + 1,
              title: sc.title,
              narrationText: ls?.narrationText ?? (loc === activeLocale ? sc.narrationText : ''),
              translationText: ls?.translationText ?? (loc === activeLocale ? sc.translationText : ''),
              pronunciationNotes: ls?.pronunciationNotes,
            };
          }),
        },
        null,
        2
      ) + '\n',
      'application/json'
    );

    await addFile(
      timingMapPath,
      JSON.stringify(
        {
          language: loc,
          voiceName: bundle.voiceName,
          masterTrackPaths,
          segments: proj.scenes.map((sc, idx) => {
            const ls = bundle.scenes?.[sc.id];
            return {
              sceneId: sc.id,
              index: idx + 1,
              narrationDurationSec: ls?.narrationDurationSec,
              oneTakeTrackId: ls?.oneTakeTrackId,
              oneTakeStartSec: ls?.oneTakeStartSec,
              oneTakeEndSec: ls?.oneTakeEndSec,
              pauseAfterSec: ls?.pauseAfterSec,
            };
          }),
        },
        null,
        2
      ) + '\n',
      'application/json'
    );

    manifestLocales[loc] = {
      language: loc,
      voiceName: bundle.voiceName,
      scriptPath,
      timingMapPath,
      masterTrackPaths,
    };
  }

  // 03_scenes
  const manifestScenes: Array<Record<string, unknown>> = [];
  const storyboardExport: Array<Record<string, unknown>> = [];

  for (let idx = 0; idx < proj.scenes.length; idx++) {
    const scene = proj.scenes[idx];
    const folder = `03_scenes/${sceneFolderSlug(scene, idx)}`;
    const keyframePath = await addMedia(`${folder}/keyframe`, scene.keyframeImage, '.png');
    const videoClipPath = await addMedia(`${folder}/clip`, scene.videoClipUrl, '.mp4');

    const voiceoverPaths: Record<string, string> = {};
    const localeSceneMeta: Record<string, Record<string, unknown>> = {};
    for (const loc of availableLocales) {
      const ls = localeBundles[loc]?.scenes?.[scene.id];
      const voVal = ls?.narrationAudio || (loc === activeLocale ? scene.narrationAudio : undefined);
      const voPath = await addMedia(`${folder}/vo_${loc}`, voVal, '.wav');
      if (voPath) voiceoverPaths[loc] = voPath;
      if (ls || loc === activeLocale) {
        localeSceneMeta[loc] = {
          narrationText: ls?.narrationText ?? scene.narrationText,
          translationText: ls?.translationText ?? scene.translationText,
          voiceoverPath: voPath,
          narrationDurationSec: ls?.narrationDurationSec ?? scene.narrationDurationSec,
          recordedNarrationText: ls?.recordedNarrationText ?? scene.recordedNarrationText,
          recordedPronunciationGuide:
            ls?.recordedPronunciationGuide ?? scene.recordedPronunciationGuide,
          oneTakeTrackId: ls?.oneTakeTrackId ?? scene.oneTakeTrackId,
          oneTakeStartSec: ls?.oneTakeStartSec ?? scene.oneTakeStartSec,
          oneTakeEndSec: ls?.oneTakeEndSec ?? scene.oneTakeEndSec,
          pauseAfterSec: ls?.pauseAfterSec ?? scene.pauseAfterSec,
          pronunciationNotes: ls?.pronunciationNotes ?? scene.pronunciationNotes,
        };
      }
    }

    await addFile(
      `${folder}/scene.json`,
      JSON.stringify(
        {
          id: scene.id,
          index: idx + 1,
          title: scene.title,
          narrationText: scene.narrationText,
          translationText: scene.translationText,
          visualPrompt: scene.visualPrompt,
          motionPrompt: scene.motionPrompt,
          backgroundTone: scene.backgroundTone,
          musicMood: scene.musicMood || 'heroic-warm',
          characterIds: scene.characterIds || [],
          referenceMode: scene.referenceMode || 'auto',
          lastResolvedReferenceMode: scene.lastResolvedReferenceMode,
          durationSec: scene.durationSec,
          motionMode: scene.motionMode,
          keyframePath,
          videoClipPath,
          videoDurationSec: scene.videoDurationSec,
          videoRenderedNarrationText: scene.videoRenderedNarrationText,
          videoInteractionId: scene.videoInteractionId,
          voiceoverPaths,
          narrationDurationSec: scene.narrationDurationSec,
          recordedNarrationText: scene.recordedNarrationText,
          recordedPronunciationGuide: scene.recordedPronunciationGuide,
          oneTakeTrackId: scene.oneTakeTrackId,
          oneTakeStartSec: scene.oneTakeStartSec,
          oneTakeEndSec: scene.oneTakeEndSec,
          pauseAfterSec: scene.pauseAfterSec,
          pronunciationNotes: scene.pronunciationNotes,
          locales: localeSceneMeta,
        },
        null,
        2
      ) + '\n',
      'application/json'
    );
    await addFile(`${folder}/prompts.txt`, buildScenePromptsTxt(scene, idx), 'text/plain');

    manifestScenes.push({
      id: scene.id,
      index: idx + 1,
      title: scene.title,
      folder,
      keyframePath,
      videoClipPath,
      voiceoverPaths,
      durationSec: scene.durationSec,
      narrationDurationSec: scene.narrationDurationSec,
      videoDurationSec: scene.videoDurationSec,
      motionMode: scene.motionMode,
      backgroundTone: scene.backgroundTone,
      musicMood: scene.musicMood || 'heroic-warm',
      characterIds: scene.characterIds || [],
      referenceMode: scene.referenceMode || 'auto',
    });

    storyboardExport.push({
      id: scene.id,
      index: idx + 1,
      title: scene.title,
      folder,
      backgroundTone: scene.backgroundTone,
      musicMood: scene.musicMood || 'heroic-warm',
      characterIds: scene.characterIds || [],
      referenceMode: scene.referenceMode || 'auto',
      durationSec: scene.durationSec,
      narrationText: scene.narrationText,
      translationText: scene.translationText,
      visualPrompt: scene.visualPrompt,
      motionPrompt: scene.motionPrompt,
    });
  }

  await addFile(
    '01_story/storyboard.json',
    JSON.stringify(
      {
        title: proj.title,
        nativeTitle: proj.nativeTitle,
        language: proj.language,
        activeAudioLocale: activeLocale,
        scenes: storyboardExport,
      },
      null,
      2
    ) + '\n',
    'application/json'
  );

  // 04_audio/music
  const musicMasterPath = await addMedia('04_audio/music/master', proj.musicAudio, '.mp3');
  const musicCuePaths: Partial<Record<SceneMusicMood, string>> = {};
  const cuesExport: Record<string, { prompt: string; path?: string }> = {};
  for (const mood of ['heroic-warm', 'somber-tense', 'joyful-finale'] as SceneMusicMood[]) {
    const cue = proj.musicCues?.[mood];
    if (!cue) continue;
    const p = await addMedia(`04_audio/music/${mood}`, cue.audio, '.mp3');
    if (p) musicCuePaths[mood] = p;
    cuesExport[mood] = { prompt: cue.prompt, path: p };
  }
  await addFile(
    '04_audio/music/cues.json',
    JSON.stringify(
      {
        musicPrompt: proj.musicPrompt,
        musicVolume: proj.musicVolume,
        masterPath: musicMasterPath,
        cues: cuesExport,
      },
      null,
      2
    ) + '\n',
    'application/json'
  );

  // 05_subtitles (exact cinemaEngine per-locale timings)
  await addFile('05_subtitles/captions_zh.srt', buildSrt(proj, 'zh', activeLocale), 'text/plain');
  await addFile('05_subtitles/captions_en.srt', buildSrt(proj, 'en', activeLocale), 'text/plain');
  await addFile(
    '05_subtitles/captions_bilingual.srt',
    buildSrt(proj, 'bilingual', activeLocale),
    'text/plain'
  );

  // Build exact per-locale timeline tracks (compatible with offline scripts/rebuild_film.mjs)
  const timelineByLocale: Record<
    string,
    {
      locale: StoryLanguage;
      totalDurationSec: number;
      scenes: Array<Record<string, unknown>>;
    }
  > = {};
  for (const loc of availableLocales) {
    const locScenes = proj.scenes.map((sc, idx) => {
      const mScene = manifestScenes[idx] as Record<string, unknown>;
      const voMap = (mScene.voiceoverPaths || {}) as Record<string, string>;
      const effectiveDur = resolveLocaleEffectiveDuration(proj, loc, activeLocale, idx);
      const locView = projectSceneForLocale(proj, sc, loc, activeLocale);
      return {
        ...mScene,
        voiceoverPath: voMap[loc],
        narrationDurationSec: locView.narrationDurationSec,
        durationSec: effectiveDur,
        effectiveDurationSec: effectiveDur,
      };
    });
    const scenesTotal = locScenes.reduce(
      (sum, item) => sum + Number(item.effectiveDurationSec || 0),
      0
    );
    timelineByLocale[loc] = {
      locale: loc,
      totalDurationSec:
        Math.round((TITLE_CARD_DURATION_SEC + scenesTotal + END_CARD_DURATION_SEC) * 100) / 100,
      scenes: locScenes,
    };
  }

  // 06_renders/timeline.json
  await addFile(
    '06_renders/timeline.json',
    JSON.stringify(
      {
        schemaVersion: 2,
        title: proj.title,
        nativeTitle: proj.nativeTitle,
        activeLocale,
        activeAudioLocale: activeLocale,
        resolution: { width: 1280, height: 720, fps: 30 },
        titleCardDurationSec: TITLE_CARD_DURATION_SEC,
        endCardDurationSec: END_CARD_DURATION_SEC,
        crossfadeDurationSec: CROSSFADE_DURATION_SEC,
        narrationPrerollSec: NARRATION_PREROLL_SEC,
        musicVolume: proj.musicVolume,
        captionMode: proj.captionMode,
        music: {
          master: musicMasterPath,
          cues: musicCuePaths,
        },
        locales: timelineByLocale,
        scenes: timelineByLocale[activeLocale]?.scenes || manifestScenes,
      },
      null,
      2
    ) + '\n',
    'application/json'
  );

  // scripts/rebuild_film.mjs & rebuild_film.sh (always generated fresh from browser state)
  await addFile('scripts/rebuild_film.mjs', buildRebuildFilmMjs(), 'text/javascript');
  await addFile('scripts/rebuild_film.sh', buildRebuildFilmSh(), 'text/x-shellscript');

  // Attach ONLY fingerprint-verified exported renders from browser IndexedDB (never unverified server disk files!)
  const liveRenderFingerprints: Record<StoryLanguage, string> = {
    zh: await computeLocaleRenderFingerprint(proj, 'zh'),
    en: await computeLocaleRenderFingerprint(proj, 'en'),
  };

  const rendersMeta: Array<{
    file: string;
    path: string;
    locale: StoryLanguage;
    format: 'mp4' | 'webm';
    fingerprint: string;
    exportedAt: number;
  }> = [];
  const renderNotices: string[] = [];
  const includedRenderPaths = new Set<string>();
  const freshLocalesExported = new Set<StoryLanguage>();
  const staleLocalesSkipped = new Set<StoryLanguage>();

  const storedRenders = await loadProjectRendersFromDb(proj.id);
  for (const render of storedRenders) {
    if (!render.blob || render.blob.size === 0) continue;
    const expectedFp = liveRenderFingerprints[render.locale];
    const relPath = `06_renders/${render.fileName}`;
    if (render.fingerprint === expectedFp) {
      await addFile(relPath, render.blob, render.mimeType, true, render.fingerprint);
      includedRenderPaths.add(relPath);
      freshLocalesExported.add(render.locale);
      rendersMeta.push({
        file: render.fileName,
        path: relPath,
        locale: render.locale,
        format: render.format,
        fingerprint: render.fingerprint,
        exportedAt: render.exportedAt,
      });
    } else {
      staleLocalesSkipped.add(render.locale);
      renderNotices.push(
        `Skipped outdated ${relPath} (staged before recent edits) — switch to ${render.locale.toUpperCase()} in Stage 05 and click Stage Film for Drive to update it.`
      );
    }
  }

  for (const loc of ['zh', 'en'] as StoryLanguage[]) {
    const recordedCount = countLocaleRecordedBeats(proj, loc);
    if (recordedCount > 0 && !freshLocalesExported.has(loc) && !staleLocalesSkipped.has(loc)) {
      renderNotices.push(
        `06_renders/master_${loc}.mp4 has not been staged yet — switch to ${loc.toUpperCase()} in Stage 05 and click Stage Film for Drive to include it.`
      );
    }
  }

  // Root project_manifest.json & README.md
  const syncedAt = Date.now();
  await addFile(
    'project_manifest.json',
    JSON.stringify(
      {
        schemaVersion: 1,
        studio: 'Paperwing Studio',
        archiveRef: {
          series,
          project: projectSlug,
          autoSave: false,
          locked: false,
          lastSyncedAt: syncedAt,
        },
        project: {
          id: proj.id,
          slug: proj.slug,
          title: proj.title,
          nativeTitle: proj.nativeTitle,
          subtitle: proj.subtitle,
          language: proj.language,
          activeAudioLocale: activeLocale,
          isPilot: proj.isPilot,
          voiceName: proj.voiceName,
          imageQuality: proj.imageQuality,
          videoClipDuration: proj.videoClipDuration,
          musicPrompt: proj.musicPrompt,
          musicVolume: proj.musicVolume,
          captionMode: proj.captionMode,
          useSearchGrounding: Boolean(proj.useSearchGrounding),
          castLocked: Boolean(proj.castLocked),
          castSourceArchive: proj.castSourceArchive || undefined,
          updatedAt: syncedAt,
        },
        departments: {
          story: {
            manuscriptPath: '01_story/manuscript.txt',
            pronunciationGuidePath: '01_story/pronunciation_guide.txt',
            storyboardPath: '01_story/storyboard.json',
            groundingTracePath:
              proj.groundingTrace || (proj.groundingSources && proj.groundingSources.length > 0)
                ? '01_story/grounding_trace.json'
                : undefined,
          },
          lookdev: {
            styleBiblePath: '02_lookdev/style_bible.json',
            artDirectionPath: '02_lookdev/art_direction.md',
            coverPath,
            masterReferenceSheetPath: masterSheetPath,
            characters: manifestCharacters,
          },
          scenes: manifestScenes,
          audio: {
            locales: manifestLocales,
            musicCuesPath: '04_audio/music/cues.json',
            musicMasterPath,
            musicCuePaths,
          },
          subtitles: {
            zh: '05_subtitles/captions_zh.srt',
            en: '05_subtitles/captions_en.srt',
            bilingual: '05_subtitles/captions_bilingual.srt',
          },
          renders: {
            timelinePath: '06_renders/timeline.json',
            files: rendersMeta,
          },
        },
      },
      null,
      2
    ) + '\n',
    'application/json'
  );

  await addFile(
    'README.md',
    [
      `# ${proj.nativeTitle} (${proj.title}) — Paperwing Studio Archive`,
      '',
      `Cloud Location: \`My Drive / ${ROOT_STUDIO_FOLDER_NAME} / ${series} / ${projectSlug}\``,
      '',
      '## Departments',
      '- `01_story/` — Source story manuscript, pronunciation guide, storyboard, locale scripts.',
      '- `02_lookdev/` — Style bible, art direction, cover, master sheet, per-character turnaround kits.',
      '- `03_scenes/` — One folder per scene (`keyframe.*`, `clip.mp4`, `vo_<locale>.wav`, `scene.json`, `prompts.txt`).',
      '- `04_audio/` — Full one-take narration tracks and acoustic music cues.',
      '- `05_subtitles/` — `zh`, `en`, and `bilingual` `.srt` subtitle tracks.',
      '- `06_renders/` — `timeline.json` and rendered film masters.',
      '- `scripts/` — Offline FFmpeg reassembly scripts.',
      '',
      'Replaced creative assets are automatically copied into sibling `_history/vNNN_...` folders before updating.',
      '',
    ].join('\n'),
    'text/markdown'
  );

  return {
    files: Array.from(plannedMap.values()),
    renderNotices,
    liveRenderFingerprints,
    includedRenderPaths,
  };
}

// --- Public Google Drive Archive Operations ---

/**
 * READ-ONLY pre-flight planner: compares local project assets against existing Google Drive files
 * (via SHA-256 stored in `appProperties`) so the user can review and explicitly confirm every write.
 */
export async function planDriveArchiveSync(params: {
  token: string;
  project: StoryProject;
  series: string;
  projectSlug: string;
  onProgress?: (text: string) => void;
}): Promise<DriveSyncPlan> {
  const series = sanitizeArchiveSegment(params.series, 'custom');
  const projectSlug = sanitizeArchiveSegment(params.projectSlug, 'story');
  const archiveKey = `${series}/${projectSlug}`;
  const folderDisplayPath = `My Drive / ${ROOT_STUDIO_FOLDER_NAME} / ${series} / ${projectSlug}`;

  const built = await buildProjectDriveFiles({
    project: params.project,
    series,
    projectSlug,
    onProgress: params.onProgress,
  });
  const plannedFiles = built.files;
  const renderNotices = [...built.renderNotices];

  params.onProgress?.('Inspecting existing Google Drive folder...');

  let existingProjectFolderId: string | null = null;
  let existingFiles = new Map<string, DriveFileMeta>();
  let isLockedInDrive = false;

  const rootFolder = await findChildFolder(params.token, 'root', ROOT_STUDIO_FOLDER_NAME);
  if (rootFolder) {
    const seriesFolder = await findChildFolder(params.token, rootFolder.id, series);
    if (seriesFolder) {
      const projectFolder = await findChildFolder(params.token, seriesFolder.id, projectSlug);
      if (projectFolder) {
        existingProjectFolderId = projectFolder.id;
        const indexed = await indexDriveFolderTree(params.token, projectFolder.id);
        existingFiles = indexed.filesByRelPath;

        const manifestMeta = existingFiles.get('project_manifest.json');
        if (manifestMeta) {
          try {
            const manifest = JSON.parse(await downloadDriveText(params.token, manifestMeta.id));
            isLockedInDrive = Boolean(manifest?.archiveRef?.locked);
          } catch {
            // Ignore corrupt manifest
          }
        }
      }
    }
  }

  // Flag any pre-existing 06_renders/master_*.mp4|webm in Drive that does not match the current project fingerprint
  for (const [relPath, existingMeta] of existingFiles.entries()) {
    const match = relPath.match(/^06_renders\/master_(zh|en)\.(mp4|webm)$/);
    if (!match) continue;
    const loc = match[1] as StoryLanguage;
    if (built.includedRenderPaths.has(relPath)) continue;
    const existingFp = existingMeta.appProperties?.renderFingerprint;
    if (existingFp !== built.liveRenderFingerprints[loc]) {
      const note = `Existing Drive file ${relPath} is out of date with your current project — switch to ${loc.toUpperCase()} in Stage 05, click Stage Film for Drive, and re-sync to replace it.`;
      if (!renderNotices.includes(note)) {
        renderNotices.push(note);
      }
    }
  }

  const toCreate: PlannedDriveFile[] = [];
  const toUpdate: Array<{ file: PlannedDriveFile; existing: DriveFileMeta }> = [];
  let unchangedCount = 0;

  for (const file of plannedFiles) {
    const existing = existingFiles.get(file.relPath);
    if (!existing) {
      toCreate.push(file);
    } else if (
      existing.appProperties?.sha256 === file.sha256 &&
      Number(existing.size || 0) === file.sizeBytes
    ) {
      unchangedCount++;
    } else {
      toUpdate.push({ file, existing });
    }
  }

  const totalUploadBytes =
    toCreate.reduce((acc, f) => acc + f.sizeBytes, 0) +
    toUpdate.reduce((acc, u) => acc + u.file.sizeBytes, 0);

  return {
    series,
    project: projectSlug,
    archiveKey,
    folderDisplayPath,
    existingProjectFolderId,
    isLockedInDrive,
    toCreate,
    toUpdate,
    unchangedCount,
    totalUploadBytes,
    renderNotices,
  };
}

/**
 * Executes a previously confirmed DriveSyncPlan.
 * MUST ONLY be invoked after explicit user confirmation in DriveConfirmModal.
 */
export async function executeDriveArchiveSync(params: {
  token: string;
  plan: DriveSyncPlan;
  onProgress?: (text: string) => void;
}): Promise<DriveSyncResult> {
  const { token, plan } = params;
  if (plan.isLockedInDrive) {
    throw new Error(
      `Google Drive archive "${plan.archiveKey}" is locked as a Golden Master. Unlock it or save to a new folder.`
    );
  }

  const folderCache = new Map<string, string>();
  params.onProgress?.('Ensuring Google Drive folder structure...');
  const rootId = await ensureFolder(token, 'root', ROOT_STUDIO_FOLDER_NAME, folderCache);
  const seriesId = await ensureFolder(token, rootId, plan.series, folderCache);
  const projectFolderId =
    plan.existingProjectFolderId || (await ensureFolder(token, seriesId, plan.project, folderCache));

  const totalOps = plan.toCreate.length + plan.toUpdate.length;
  let doneOps = 0;

  // Update existing changed files (archiving previous takes to _history/ via Drive server-side copy first)
  for (const { file, existing } of plan.toUpdate) {
    doneOps++;
    const fileName = file.relPath.split('/').pop() || file.relPath;
    const relDir = file.relPath.includes('/')
      ? file.relPath.slice(0, file.relPath.lastIndexOf('/'))
      : '';
    const parentId = relDir
      ? await ensureRelativeSubfolder(token, projectFolderId, relDir, folderCache)
      : projectFolderId;

    if (file.versionHistory || VERSIONED_EXTS.has(getExt(fileName))) {
      params.onProgress?.(`Backing up previous take (${doneOps}/${totalOps}): ${fileName}`);
      await archiveDriveFileToHistory(token, existing, parentId, folderCache);
    }

    params.onProgress?.(`Updating in Drive (${doneOps}/${totalOps}): ${fileName}`);
    await uploadDriveFile({
      token,
      fileId: existing.id,
      name: fileName,
      mimeType: file.mimeType,
      blob: file.blob,
      sha256: file.sha256,
      relPath: file.relPath,
      renderFingerprint: file.renderFingerprint,
    });
  }

  // Create new files
  for (const file of plan.toCreate) {
    doneOps++;
    const fileName = file.relPath.split('/').pop() || file.relPath;
    const relDir = file.relPath.includes('/')
      ? file.relPath.slice(0, file.relPath.lastIndexOf('/'))
      : '';
    const parentId = relDir
      ? await ensureRelativeSubfolder(token, projectFolderId, relDir, folderCache)
      : projectFolderId;

    params.onProgress?.(`Uploading to Drive (${doneOps}/${totalOps}): ${fileName}`);
    await uploadDriveFile({
      token,
      parentFolderId: parentId,
      name: fileName,
      mimeType: file.mimeType,
      blob: file.blob,
      sha256: file.sha256,
      relPath: file.relPath,
      renderFingerprint: file.renderFingerprint,
    });
  }

  return {
    series: plan.series,
    project: plan.project,
    archiveKey: plan.archiveKey,
    projectFolderId,
    folderUrl: `https://drive.google.com/drive/folders/${projectFolderId}`,
    createdCount: plan.toCreate.length,
    updatedCount: plan.toUpdate.length,
    skippedCount: plan.unchangedCount,
    syncedAt: Date.now(),
  };
}

export async function listDriveArchives(token: string): Promise<DriveArchiveSummary[]> {
  const rootFolder = await findChildFolder(token, 'root', ROOT_STUDIO_FOLDER_NAME);
  if (!rootFolder) return [];

  const summaries: DriveArchiveSummary[] = [];
  const seriesFolders = await listDriveChildren(
    token,
    rootFolder.id,
    `mimeType = '${FOLDER_MIME}'`
  );

  for (const seriesFolder of seriesFolders) {
    const projectFolders = await listDriveChildren(
      token,
      seriesFolder.id,
      `mimeType = '${FOLDER_MIME}'`
    );
    for (const projFolder of projectFolders) {
      try {
        const topFiles = await listDriveChildren(
          token,
          projFolder.id,
          `name = 'project_manifest.json'`
        );
        const manifestFile = topFiles[0];
        if (!manifestFile) continue;

        const manifest = JSON.parse(await downloadDriveText(token, manifestFile.id));
        const projMeta = manifest.project || {};
        const deps = manifest.departments || {};
        const sceneList = Array.isArray(deps.scenes) ? deps.scenes : [];
        const charList = Array.isArray(deps.lookdev?.characters) ? deps.lookdev.characters : [];
        const activeLocale: StoryLanguage =
          projMeta.activeAudioLocale === 'en' || projMeta.activeAudioLocale === 'zh'
            ? projMeta.activeAudioLocale
            : projMeta.language === 'zh'
              ? 'zh'
              : 'en';
        const availableLocales = Object.keys(deps.audio?.locales || {}).filter(
          (k): k is StoryLanguage => k === 'en' || k === 'zh'
        );
        if (!availableLocales.includes(activeLocale)) availableLocales.push(activeLocale);

        summaries.push({
          series: seriesFolder.name,
          project: projFolder.name,
          archiveKey: `${seriesFolder.name}/${projFolder.name}`,
          folderId: projFolder.id,
          folderUrl:
            projFolder.webViewLink || `https://drive.google.com/drive/folders/${projFolder.id}`,
          title: projMeta.title || projFolder.name,
          nativeTitle: projMeta.nativeTitle || projMeta.title || projFolder.name,
          subtitle: projMeta.subtitle || '',
          language: projMeta.language === 'zh' ? 'zh' : 'en',
          activeAudioLocale: activeLocale,
          availableLocales,
          sceneCount: sceneList.length,
          keyframesReady: sceneList.filter((s: { keyframePath?: string }) => Boolean(s.keyframePath))
            .length,
          videosReady: sceneList.filter((s: { videoClipPath?: string }) => Boolean(s.videoClipPath))
            .length,
          voicesReady: sceneList.filter(
            (s: { voiceoverPaths?: Record<string, string> }) =>
              Boolean(s.voiceoverPaths && Object.keys(s.voiceoverPaths).length > 0)
          ).length,
          characterCount: charList.length,
          characterSheetsReady: charList.filter(
            (c: { referenceSheetPath?: string }) => Boolean(c.referenceSheetPath)
          ).length,
          locked: Boolean(manifest.archiveRef?.locked),
          updatedAt:
            manifest.archiveRef?.lastSyncedAt ||
            projMeta.updatedAt ||
            (projFolder.modifiedTime ? Date.parse(projFolder.modifiedTime) : Date.now()),
        });
      } catch {
        // Skip unreadable project folder
      }
    }
  }

  return summaries.sort((a, b) => b.updatedAt - a.updatedAt);
}

export async function loadProjectFromDrive(params: {
  token: string;
  archive: Pick<DriveArchiveSummary, 'series' | 'project' | 'folderId'>;
  onProgress?: (text: string) => void;
}): Promise<StoryProject> {
  const { token, archive, onProgress } = params;
  onProgress?.(`Indexing Google Drive folder ${archive.series}/${archive.project}...`);
  const { filesByRelPath } = await indexDriveFolderTree(token, archive.folderId);

  const manifestFile = filesByRelPath.get('project_manifest.json');
  if (!manifestFile) {
    throw new Error('project_manifest.json was not found inside this Google Drive archive.');
  }

  const manifest = JSON.parse(await downloadDriveText(token, manifestFile.id));
  const projMeta = manifest.project || {};
  const deps = manifest.departments || {};

  const readTextIfPresent = async (relPath?: string): Promise<string | null> => {
    if (!relPath) return null;
    const f = filesByRelPath.get(relPath);
    if (!f) return null;
    return downloadDriveText(token, f.id);
  };

  const readMediaDataUrl = async (
    relPath: string | undefined,
    fallbackBase: string,
    exts: string[],
    fallbackMime: string
  ): Promise<string | undefined> => {
    let f = relPath ? filesByRelPath.get(relPath) : undefined;
    if (!f) {
      for (const ext of exts) {
        const candidate = filesByRelPath.get(`${fallbackBase}${ext}`);
        if (candidate) {
          f = candidate;
          break;
        }
      }
    }
    if (!f) return undefined;
    const blob = await downloadDriveBlob(token, f.id);
    const mime = EXT_TO_MIME[getExt(f.name)] || fallbackMime;
    return blobToDataUrl(blob, mime);
  };

  onProgress?.('Loading manuscript & style bible...');
  const sourceText =
    (await readTextIfPresent(deps.story?.manuscriptPath || '01_story/manuscript.txt'))?.trim() || '';
  const pronunciationGuide =
    (
      await readTextIfPresent(
        deps.story?.pronunciationGuidePath || '01_story/pronunciation_guide.txt'
      )
    )?.trim() || '';

  let groundingSources;
  let groundingTrace;
  const groundingRaw = await readTextIfPresent('01_story/grounding_trace.json');
  if (groundingRaw) {
    try {
      const parsed = JSON.parse(groundingRaw);
      groundingSources = parsed.sources;
      groundingTrace = parsed.trace || undefined;
    } catch {
      // Ignore
    }
  }

  let styleProfile: StyleProfile = {
    paperTexture: 'rich-acrylic',
    edgeStyle: 'hand-torn-deckle',
    backdropStyle: 'storybook-mixed',
    characterBible: '',
    palette: [],
    styleNotes: '',
  };
  const styleRaw = await readTextIfPresent(
    deps.lookdev?.styleBiblePath || '02_lookdev/style_bible.json'
  );
  if (styleRaw) {
    try {
      styleProfile = JSON.parse(styleRaw);
    } catch {
      // Ignore
    }
  }

  onProgress?.('Loading lookdev & character sheets...');
  const coverImage =
    (await readMediaDataUrl(
      deps.lookdev?.coverPath,
      '02_lookdev/cover',
      ['.jpg', '.png', '.webp'],
      'image/jpeg'
    )) || '';
  const referenceSheetImage = await readMediaDataUrl(
    deps.lookdev?.masterReferenceSheetPath,
    '02_lookdev/master_reference_sheet',
    ['.png', '.jpg', '.webp'],
    'image/png'
  );

  const characters: CharacterProfile[] = [];
  for (const cMeta of deps.lookdev?.characters || []) {
    const chFolder = cMeta.folder || `02_lookdev/characters/${sanitizeArchiveSegment(cMeta.id, 'character')}`;
    let chData: Record<string, unknown> = {};
    const chJsonRaw = await readTextIfPresent(`${chFolder}/character.json`);
    if (chJsonRaw) {
      try {
        chData = JSON.parse(chJsonRaw);
      } catch {
        // Ignore
      }
    }
    const sheetUrl = await readMediaDataUrl(
      cMeta.referenceSheetPath || (chData.referenceSheetPath as string | undefined),
      `${chFolder}/reference_sheet`,
      ['.png', '.jpg', '.webp'],
      'image/png'
    );
    characters.push({
      id: String(chData.id || cMeta.id),
      name: String(chData.name || cMeta.name),
      role: String(chData.role || cMeta.role || 'Story character'),
      description: String(chData.description || ''),
      referenceSheetImage: sheetUrl,
      referenceSheetStatus: sheetUrl ? 'ready' : 'idle',
    });
  }

  const activeLocale: StoryLanguage =
    projMeta.activeAudioLocale === 'en' || projMeta.activeAudioLocale === 'zh'
      ? projMeta.activeAudioLocale
      : projMeta.language === 'zh'
        ? 'zh'
        : 'en';

  // Load locale master tracks & timing maps
  const audioLocales: Partial<Record<StoryLanguage, LocaleAudioBundle>> = {};
  const manifestLocaleKeys = Object.keys(deps.audio?.locales || {}).filter(
    (k): k is StoryLanguage => k === 'en' || k === 'zh'
  );
  if (!manifestLocaleKeys.includes(activeLocale)) manifestLocaleKeys.push(activeLocale);

  for (const loc of manifestLocaleKeys) {
    const locMeta = deps.audio?.locales?.[loc];
    const masterTracks: Record<string, string> = {};
    for (const [trackId, relPath] of Object.entries(
      (locMeta?.masterTrackPaths || {}) as Record<string, string>
    )) {
      const dataUrl = await readMediaDataUrl(relPath, relPath.replace(/\.[^.]+$/, ''), ['.wav', '.mp3'], 'audio/wav');
      if (dataUrl) masterTracks[trackId] = dataUrl;
    }

    let locGuide = loc === activeLocale ? pronunciationGuide : '';
    const scriptRaw = await readTextIfPresent(locMeta?.scriptPath || `01_story/scripts/${loc}.json`);
    if (scriptRaw) {
      try {
        const parsed = JSON.parse(scriptRaw);
        if (typeof parsed.pronunciationGuide === 'string') {
          locGuide = parsed.pronunciationGuide;
        }
      } catch {
        // Ignore
      }
    }

    audioLocales[loc] = {
      language: loc,
      voiceName: locMeta?.voiceName || projMeta.voiceName || (loc === 'en' ? 'Zephyr' : 'Kore'),
      pronunciationGuide: locGuide,
      masterNarrationTracks: Object.keys(masterTracks).length > 0 ? masterTracks : undefined,
      scenes: {},
      updatedAt: projMeta.updatedAt || Date.now(),
    };
  }

  // Load scenes
  const scenes: StoryScene[] = [];
  const manifestScenes = Array.isArray(deps.scenes) ? deps.scenes : [];
  for (let i = 0; i < manifestScenes.length; i++) {
    const sMeta = manifestScenes[i];
    onProgress?.(`Downloading scene ${i + 1}/${manifestScenes.length} from Drive...`);
    const folder = sMeta.folder;
    let sceneData: Record<string, any> = {};
    const sceneJsonRaw = await readTextIfPresent(`${folder}/scene.json`);
    if (sceneJsonRaw) {
      try {
        sceneData = JSON.parse(sceneJsonRaw);
      } catch {
        // Ignore
      }
    }

    const keyframeImage = await readMediaDataUrl(
      sMeta.keyframePath || sceneData.keyframePath,
      `${folder}/keyframe`,
      ['.png', '.jpg', '.webp'],
      'image/png'
    );
    const videoClipUrl = await readMediaDataUrl(
      sMeta.videoClipPath || sceneData.videoClipPath,
      `${folder}/clip`,
      ['.mp4', '.webm'],
      'video/mp4'
    );

    const sceneId = String(sceneData.id || sMeta.id || `scene-${i + 1}`);
    const perLocaleVo: Partial<Record<StoryLanguage, string>> = {};
    for (const loc of manifestLocaleKeys) {
      const voRel = sMeta.voiceoverPaths?.[loc] || sceneData.voiceoverPaths?.[loc];
      const voUrl = await readMediaDataUrl(voRel, `${folder}/vo_${loc}`, ['.wav', '.mp3'], 'audio/wav');
      if (voUrl) perLocaleVo[loc] = voUrl;

      const locSceneData = sceneData.locales?.[loc];
      const bundle = audioLocales[loc];
      if (bundle) {
        const entry: LocaleSceneAudio = {
          narrationText:
            locSceneData?.narrationText ??
            (loc === activeLocale ? sceneData.narrationText || '' : sceneData.translationText || ''),
          translationText:
            locSceneData?.translationText ??
            (loc === activeLocale ? sceneData.translationText || '' : sceneData.narrationText || ''),
          narrationAudio: voUrl,
          narrationDurationSec:
            locSceneData?.narrationDurationSec ??
            (loc === activeLocale ? sceneData.narrationDurationSec : undefined),
          recordedNarrationText: locSceneData?.recordedNarrationText,
          recordedPronunciationGuide: locSceneData?.recordedPronunciationGuide,
          oneTakeTrackId: locSceneData?.oneTakeTrackId,
          oneTakeStartSec: locSceneData?.oneTakeStartSec,
          oneTakeEndSec: locSceneData?.oneTakeEndSec,
          pauseAfterSec: locSceneData?.pauseAfterSec,
          pronunciationNotes: locSceneData?.pronunciationNotes,
        };
        bundle.scenes[sceneId] = entry;
      }
    }

    const activeLocScene = audioLocales[activeLocale]?.scenes?.[sceneId];
    const activeVoUrl = perLocaleVo[activeLocale];

    scenes.push({
      id: sceneId,
      index: i + 1,
      title: String(sceneData.title || sMeta.title || `Scene ${i + 1}`),
      narrationText: activeLocScene?.narrationText ?? String(sceneData.narrationText || ''),
      translationText: activeLocScene?.translationText ?? String(sceneData.translationText || ''),
      visualPrompt: String(sceneData.visualPrompt || ''),
      motionPrompt: String(sceneData.motionPrompt || ''),
      backgroundTone:
        sceneData.backgroundTone === 'moonlit-indigo' || sceneData.backgroundTone === 'warm-dusk'
          ? sceneData.backgroundTone
          : 'daylight-paper',
      musicMood:
        sceneData.musicMood === 'somber-tense' || sceneData.musicMood === 'joyful-finale'
          ? sceneData.musicMood
          : 'heroic-warm',
      characterIds: Array.isArray(sceneData.characterIds) ? sceneData.characterIds : undefined,
      referenceMode: sceneData.referenceMode || 'auto',
      lastResolvedReferenceMode: sceneData.lastResolvedReferenceMode,
      durationSec: Number(sceneData.durationSec || sMeta.durationSec || 6),
      keyframeImage,
      keyframeStatus: keyframeImage ? 'ready' : 'idle',
      videoClipUrl,
      videoDurationSec: sceneData.videoDurationSec ?? sMeta.videoDurationSec,
      videoRenderedNarrationText: sceneData.videoRenderedNarrationText,
      videoInteractionId: sceneData.videoInteractionId,
      videoStatus: videoClipUrl ? 'ready' : 'idle',
      motionMode:
        sceneData.motionMode === 'cutout-2d'
          ? 'cutout-2d'
          : videoClipUrl
            ? 'ai-video'
            : 'cutout-2d',
      narrationAudio: activeVoUrl,
      narrationDurationSec: activeLocScene?.narrationDurationSec ?? sceneData.narrationDurationSec,
      recordedNarrationText:
        activeLocScene?.recordedNarrationText ?? sceneData.recordedNarrationText,
      recordedPronunciationGuide:
        activeLocScene?.recordedPronunciationGuide ?? sceneData.recordedPronunciationGuide,
      oneTakeTrackId: activeLocScene?.oneTakeTrackId ?? sceneData.oneTakeTrackId,
      oneTakeStartSec: activeLocScene?.oneTakeStartSec ?? sceneData.oneTakeStartSec,
      oneTakeEndSec: activeLocScene?.oneTakeEndSec ?? sceneData.oneTakeEndSec,
      pauseAfterSec: activeLocScene?.pauseAfterSec ?? sceneData.pauseAfterSec,
      pronunciationNotes: activeLocScene?.pronunciationNotes ?? sceneData.pronunciationNotes,
      narrationStatus: activeVoUrl ? 'ready' : 'idle',
    });
  }

  // Load music cues
  onProgress?.('Downloading acoustic music cues...');
  let musicPrompt = projMeta.musicPrompt || '';
  let musicVolume = typeof projMeta.musicVolume === 'number' ? projMeta.musicVolume : 0.25;
  const musicCues: Partial<Record<SceneMusicMood, MoodCueTrack>> = {};
  let rawCues: Record<string, { prompt?: string; path?: string }> = {};
  const cuesRaw = await readTextIfPresent('04_audio/music/cues.json');
  if (cuesRaw) {
    try {
      const parsed = JSON.parse(cuesRaw);
      if (parsed.musicPrompt) musicPrompt = parsed.musicPrompt;
      if (typeof parsed.musicVolume === 'number') musicVolume = parsed.musicVolume;
      if (parsed.cues) rawCues = parsed.cues;
    } catch {
      // Ignore
    }
  }
  for (const mood of ['heroic-warm', 'somber-tense', 'joyful-finale'] as SceneMusicMood[]) {
    const cueUrl = await readMediaDataUrl(
      deps.audio?.musicCuePaths?.[mood] || rawCues[mood]?.path,
      `04_audio/music/${mood}`,
      ['.mp3', '.wav', '.ogg'],
      'audio/mpeg'
    );
    if (rawCues[mood]?.prompt || cueUrl) {
      musicCues[mood] = {
        prompt: rawCues[mood]?.prompt || musicPrompt,
        audio: cueUrl,
        status: cueUrl ? 'ready' : 'idle',
      };
    }
  }

  const musicAudio =
    (await readMediaDataUrl(
      deps.audio?.musicMasterPath,
      '04_audio/music/master',
      ['.mp3', '.wav', '.ogg'],
      'audio/mpeg'
    )) || musicCues['heroic-warm']?.audio;

  const activeBundle = audioLocales[activeLocale];

  return {
    id: projMeta.id || `drive-${archive.series}-${archive.project}`,
    slug: projMeta.slug || archive.project,
    title: projMeta.title || archive.project,
    nativeTitle: projMeta.nativeTitle || projMeta.title || archive.project,
    subtitle: projMeta.subtitle || `${archive.series} / ${archive.project}`,
    language: activeLocale,
    activeAudioLocale: activeLocale,
    audioLocales,
    archiveRef: {
      series: archive.series,
      project: archive.project,
      autoSave: false,
      locked: Boolean(manifest.archiveRef?.locked),
      lastSyncedAt: manifest.archiveRef?.lastSyncedAt || Date.now(),
    },
    castLocked: Boolean(projMeta.castLocked),
    castSourceArchive: projMeta.castSourceArchive,
    isPilot: Boolean(projMeta.isPilot),
    coverImage,
    sourceText,
    useSearchGrounding: Boolean(projMeta.useSearchGrounding),
    groundingSources,
    groundingTrace,
    voiceName: activeBundle?.voiceName || projMeta.voiceName || 'Kore',
    pronunciationGuide: activeBundle?.pronunciationGuide ?? pronunciationGuide,
    masterNarrationTracks: activeBundle?.masterNarrationTracks,
    imageQuality: projMeta.imageQuality === 'standard' ? 'standard' : 'high',
    videoClipDuration: projMeta.videoClipDuration || 'auto',
    styleProfile,
    characters: characters.length > 0 ? characters : undefined,
    referenceSheetImage,
    referenceSheetStatus: referenceSheetImage ? 'ready' : 'idle',
    musicPrompt,
    musicAudio,
    musicStatus: musicAudio ? 'ready' : 'idle',
    musicCues: Object.keys(musicCues).length > 0 ? musicCues : undefined,
    musicVolume,
    captionMode: projMeta.captionMode || 'bilingual',
    scenes,
    updatedAt: projMeta.updatedAt || Date.now(),
  };
}

export async function listDriveHistory(
  token: string,
  projectFolderId: string
): Promise<DriveHistoryTake[]> {
  const takes: DriveHistoryTake[] = [];

  const walk = async (folderId: string, prefix: string) => {
    const children = await listDriveChildren(token, folderId);
    for (const child of children) {
      if (child.mimeType !== FOLDER_MIME) continue;
      if (child.name === HISTORY_DIR_NAME) {
        const histFiles = await listDriveChildren(token, child.id);
        for (const hf of histFiles) {
          if (hf.mimeType === FOLDER_MIME) continue;
          const m = hf.name.match(HISTORY_FILE_REGEX);
          if (!m) continue;
          const version = m[1];
          const originalName = m[4];
          const ext = getExt(originalName);
          takes.push({
            fileId: hf.id,
            parentFolderId: folderId,
            historyRelPath: prefix
              ? `${prefix}/${HISTORY_DIR_NAME}/${hf.name}`
              : `${HISTORY_DIR_NAME}/${hf.name}`,
            activeRelPath: prefix ? `${prefix}/${originalName}` : originalName,
            version,
            fileName: originalName,
            department: prefix || 'root',
            sizeBytes: Number(hf.size || 0),
            savedAt: hf.modifiedTime ? Date.parse(hf.modifiedTime) : Date.now(),
            webViewLink: hf.webViewLink || `https://drive.google.com/file/d/${hf.id}/view`,
            mediaKind: classifyMediaKind(ext),
          });
        }
      } else {
        const nextPrefix = prefix ? `${prefix}/${child.name}` : child.name;
        await walk(child.id, nextPrefix);
      }
    }
  };

  await walk(projectFolderId, '');
  takes.sort((a, b) => b.savedAt - a.savedAt || b.version.localeCompare(a.version));
  return takes;
}

/**
 * Reversibly restores a historical take in Google Drive.
 * MUST ONLY be invoked after explicit user confirmation.
 */
export async function restoreDriveTake(params: {
  token: string;
  take: DriveHistoryTake;
}): Promise<void> {
  const { token, take } = params;
  const folderCache = new Map<string, string>();
  const siblings = await listDriveChildren(
    token,
    take.parentFolderId,
    `name = '${escapeDriveQuery(take.fileName)}'`
  );
  const activeFile = siblings.find((f) => f.mimeType !== FOLDER_MIME);

  const histBlob = await downloadDriveBlob(token, take.fileId);
  const histSha = await sha256Blob(histBlob);
  const mimeType = EXT_TO_MIME[getExt(take.fileName)] || histBlob.type || 'application/octet-stream';

  if (activeFile) {
    await archiveDriveFileToHistory(token, activeFile, take.parentFolderId, folderCache);
    await uploadDriveFile({
      token,
      fileId: activeFile.id,
      name: take.fileName,
      mimeType,
      blob: histBlob,
      sha256: histSha,
      relPath: take.activeRelPath,
    });
  } else {
    await uploadDriveFile({
      token,
      parentFolderId: take.parentFolderId,
      name: take.fileName,
      mimeType,
      blob: histBlob,
      sha256: histSha,
      relPath: take.activeRelPath,
    });
  }
}

/**
 * Updates archiveRef.locked inside Google Drive's project_manifest.json.
 * MUST ONLY be invoked after explicit user confirmation.
 */
export async function setDriveArchiveLock(params: {
  token: string;
  projectFolderId: string;
  locked: boolean;
}): Promise<void> {
  const { token, projectFolderId, locked } = params;
  const topFiles = await listDriveChildren(
    token,
    projectFolderId,
    `name = 'project_manifest.json'`
  );
  const manifestFile = topFiles[0];
  if (!manifestFile) {
    throw new Error('project_manifest.json not found in Google Drive folder.');
  }
  const manifest = JSON.parse(await downloadDriveText(token, manifestFile.id));
  manifest.archiveRef = {
    ...(manifest.archiveRef || {}),
    locked: Boolean(locked),
    autoSave: false,
  };
  const nextJson = JSON.stringify(manifest, null, 2) + '\n';
  const blob = new Blob([nextJson], { type: 'application/json; charset=utf-8' });
  const sha256 = await sha256Blob(blob);
  await uploadDriveFile({
    token,
    fileId: manifestFile.id,
    name: 'project_manifest.json',
    mimeType: 'application/json',
    blob,
    sha256,
    relPath: 'project_manifest.json',
  });
}
