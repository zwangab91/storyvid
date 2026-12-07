// Replaces upstream src/utils/googleDriveArchive.ts. Paperwing's own Drive panel (PipelineRail.tsx), Drive Library
// (ArchiveBrowserModal.tsx) and Sync flow (App.tsx) are shown as they are; only Google Drive is swapped for the
// studio's Google Cloud Storage bucket, through the site's API (paperwing/webapp/cloud_library.py):
//   planDriveArchiveSync     Sync, first step: what would be written to the destination folder (POST /api/ui/plan).
//   executeDriveArchiveSync  Sync: the film's draft becomes the folder's next version; a new folder name saves a copy
//                            there as a new film (POST /api/ui/sync).
//   listDriveArchives        Browse: every film in the bucket, with its folder in Cloud Console (GET /api/ui/archives).
//   loadProjectFromDrive     Load: the story opens as that film from now on (POST /api/ui/load).
//   listDriveHistory         History: each scene's earlier keyframes and clips (GET /api/ui/takes).
//   restoreDriveTake         Restore: a new version with that take back in its scene (POST /api/ui/restore).
//   setDriveArchiveLock      Lock as Golden Master: Sync and Restore into the film are refused (POST /api/ui/lock).
// The names stay Paperwing's so its screens import this module unchanged. A Drive token is not needed: the studio's
// own sign-in (googleAuth.ts) stands for it.
import { useSyncExternalStore } from 'react';
import type { StoryLanguage, StoryProject } from '../upstream/src/types/studio';
import { adoptProject, applySync, getSaveState, settle, type StoryvidProject } from './projectStorage';

export class DriveAuthExpiredError extends Error {
  constructor(message = 'Your studio session ended. Sign in again.') {
    super(message);
    this.name = 'DriveAuthExpiredError';
  }
}

export interface PlannedDriveFile {
  relPath: string;
  sizeBytes: number;
}

export interface DriveSyncPlan {
  projectId: string;
  key: string;
  target: string;
  archiveKey: string;
  series: string;
  project: string;
  folderDisplayPath: string;
  toCreate: PlannedDriveFile[];
  toUpdate: { file: PlannedDriveFile }[];
  unchangedCount: number;
  totalUploadBytes: number;
  renderNotices: string[];
  isLockedInDrive: boolean;
  existingProjectFolderId: string | null; // here: the folder's Cloud Console link
  folderUrl: string | null;
  copy: boolean;
  create: boolean;
  stale: boolean;
  draft: boolean;
  targetVersion: number; // the destination folder's latest version now (0 for a new folder): Sync makes the next
}

export interface DriveSyncResult {
  syncedAt: number;
  folderUrl: string;
  createdCount: number;
  updatedCount: number;
  series: string;
  project: string;
  version: number;
  loaded?: StoryProject; // the story as the destination folder now holds it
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
  version?: number;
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
  scene?: string;
  kind?: string;
  take?: string;
}

async function api<T>(path: string, body?: unknown): Promise<T> {
  const r = await fetch(path, {
    method: body === undefined ? 'GET' : 'POST',
    credentials: 'same-origin',
    headers: body === undefined ? { Accept: 'application/json' } : { 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  let b: Record<string, unknown> = {};
  try {
    b = await r.json();
  } catch {
    b = { error: `The studio answered ${r.status}.` };
  }
  if (r.status === 401) throw new DriveAuthExpiredError(String(b.error || 'Sign in to the studio again.'));
  if (!r.ok) throw new Error(String(b.error || `The studio answered ${r.status}.`));
  return b as T;
}

// ---------------------------------------------------------------- the version name (Sync's confirm dialog)
let versionName = '';
const nameListeners = new Set<() => void>();

export function setVersionName(name: string) {
  versionName = name;
  for (const l of nameListeners) l();
}

export function useVersionName(): string {
  return useSyncExternalStore(
    (l) => {
      nameListeners.add(l);
      return () => nameListeners.delete(l);
    },
    () => versionName
  );
}

// ---------------------------------------------------------------- Sync
export async function planDriveArchiveSync(params: {
  token: string;
  project: StoryProject;
  series: string;
  projectSlug: string;
  onProgress?: (text: string) => void;
}): Promise<DriveSyncPlan> {
  const { project, projectSlug, onProgress } = params;
  onProgress?.('Keeping your last changes...');
  const st = await settle(project.id);
  if (st?.status === 'error' || st?.status === 'conflict') throw new Error(st.error || 'Your last change was not kept.');
  const key = st?.key ?? (project as StoryvidProject).storyvidStorage?.key ?? null;
  onProgress?.('Comparing with Google Cloud...');
  const plan = await api<Omit<DriveSyncPlan, 'projectId'>>('/api/ui/plan', { key, folder: projectSlug });
  setVersionName('');
  return { ...plan, projectId: project.id };
}

export async function executeDriveArchiveSync(params: {
  token: string;
  plan: DriveSyncPlan;
  onProgress?: (text: string) => void;
}): Promise<DriveSyncResult> {
  const { plan, onProgress } = params;
  const st = await settle(plan.projectId);
  onProgress?.(plan.copy ? `Copying into ${plan.folderDisplayPath}...` : `Saving version ${(st?.latest ?? 0) + 1}...`);
  const b = await api<DriveSyncResult & { draftGen?: string; saved?: string; label?: string; what?: string }>(
    '/api/ui/sync',
    { key: plan.key, folder: plan.project, draftGen: st?.draftGen ?? '0', label: versionName.trim(), force: plan.stale }
  );
  setVersionName('');
  if (b.loaded) adoptProject(b.loaded as StoryvidProject);
  else applySync(plan.projectId, b);
  return b;
}

// ---------------------------------------------------------------- Browse
export async function listDriveArchives(_token: string): Promise<DriveArchiveSummary[]> {
  const b = await api<{ archives: DriveArchiveSummary[] }>('/api/ui/archives');
  return b.archives || [];
}

export async function loadProjectFromDrive(params: {
  token: string;
  archive: DriveArchiveSummary;
  onProgress?: (text: string) => void;
}): Promise<StoryProject> {
  params.onProgress?.(`Opening ${params.archive.archiveKey}...`);
  const b = await api<{ project: StoryvidProject }>('/api/ui/load', { key: params.archive.folderId });
  adoptProject(b.project);
  return b.project;
}

export async function listDriveHistory(_token: string, folderId: string): Promise<DriveHistoryTake[]> {
  const b = await api<{ takes: DriveHistoryTake[] }>(`/api/ui/takes?key=${encodeURIComponent(folderId)}`);
  return b.takes || [];
}

export async function restoreDriveTake(params: { token: string; take: DriveHistoryTake }): Promise<void> {
  const t = params.take;
  await api('/api/ui/restore', { key: t.parentFolderId, scene: t.scene, kind: t.kind, take: t.take });
}

export async function setDriveArchiveLock(params: {
  token: string;
  projectFolderId: string;
  locked: boolean;
}): Promise<void> {
  await api('/api/ui/lock', { key: params.projectFolderId, locked: params.locked });
}

// ---------------------------------------------------------------- the panel's state
/** The panel's status line before anything is synced in this window, as Paperwing shows a story it loaded from Drive:
 *  "Synced · <when its version was saved>" and Open (the film's folder in Cloud Console). After a Sync, Paperwing's own
 *  state (App.tsx) is shown; Open stays on the film the story is now. */
export function cloudSyncState<T extends { status?: string; message?: string; folderUrl?: string; lastSyncedAt?: number }>(
  project: StoryProject,
  state: T | undefined
): T | undefined {
  const s = (project as StoryvidProject).storyvidStorage;
  if (!s?.key || s.readOnly) return state;
  const base = { status: 'synced', lastSyncedAt: project.archiveRef?.lastSyncedAt, folderUrl: s.console } as T;
  if (!state) return base;
  return { ...base, ...state, folderUrl: s.console || state.folderUrl } as T;
}

/** "Unsynced edits": changes in the film's draft (or on their way to it), or a destination folder other than the
 *  film's own (Sync then saves a copy there). */
export function cloudHasUnsyncedEdits(project: StoryProject): boolean {
  const s = (project as StoryvidProject).storyvidStorage;
  const live = getSaveState(project.id);
  if (!s?.key && !live?.key) return false;
  if (live?.draft || live?.status === 'pending' || live?.status === 'saving') return true;
  const film = (live?.key ?? s?.key ?? '').replace(/^exp~/, '');
  const dest = project.archiveRef?.project;
  return Boolean(dest && film && dest !== film && !s?.readOnly);
}
