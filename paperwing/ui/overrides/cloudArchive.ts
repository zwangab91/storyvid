// Replaces upstream src/utils/googleDriveArchive.ts. Paperwing's own Drive panel (PipelineRail.tsx), Drive Library
// (ArchiveBrowserModal.tsx) and Sync flow (App.tsx) are shown as they are; only Google Drive is swapped for the
// studio's Google Cloud Storage bucket, through the site's API (paperwing/webapp/cloud_library.py):
//   planDriveArchiveSync     Sync, first step: what would be written to the destination folder (POST /api/ui/plan).
//   executeDriveArchiveSync  Sync: the film's draft becomes the folder's next version; a new folder name saves a copy
//                            there as a new film (POST /api/ui/sync).
//   listDriveArchives        Browse: the films of the story on screen, each with its folder in Cloud Console
//                            (GET /api/ui/archives?story=; App.tsx names the story with setBrowseStory).
//   loadProjectFromDrive     Load: the story opens as that film from now on (POST /api/ui/load).
//   listDriveHistory         History: each scene's earlier keyframes and clips (GET /api/ui/takes).
//   restoreDriveTake         Restore: a new version with that take back in its scene (POST /api/ui/restore).
//   setDriveArchiveLock      Lock as Golden Master: Sync and Restore into the film are refused (POST /api/ui/lock).
// The names stay Paperwing's so its screens import this module unchanged. A Drive token is not needed: the studio's
// own sign-in (googleAuth.ts) stands for it. Below them, what the patched panel (plugin.ts) shows: "Unsynced edits",
// a change that was not kept, why Sync is off on a read-only version, and the status line's version and date.
import { useSyncExternalStore } from 'react';
import type { DriveSyncUiState } from '../upstream/src/components/PipelineRail';
import type { StoryLanguage, StoryProject } from '../upstream/src/types/studio';
import {
  adoptProject,
  applySync,
  getSaveState,
  hasUnsavedWork,
  isReadOnly,
  settle,
  type StoryvidProject,
} from './projectStorage';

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
  const readOnly = cloudReadOnlyHint(project); // Sync would save the draft or the latest version, not what is on screen
  if (readOnly) throw new Error(readOnly);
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
// Paperwing's Library lists every project in Drive; here it lists the story on screen: its film, and any copy a Sync
// saved in a new folder. Other stories are in the gallery.
let browseStory: string | null = null;
let browseProject: string | null = null; // the story on screen, by the Library's id: its last change is kept before a Load

export function setBrowseStory(project: StoryProject | null) {
  const s = (project as StoryvidProject | null)?.storyvidStorage;
  browseStory = project ? (s?.projectId ?? project.id) : null; // the film's own id (the gallery may rename a duplicate)
  browseProject = project ? project.id : null;
}

export async function listDriveArchives(_token: string): Promise<DriveArchiveSummary[]> {
  const q = browseStory ? `?story=${encodeURIComponent(browseStory)}` : '';
  const b = await api<{ archives: DriveArchiveSummary[] }>(`/api/ui/archives${q}`);
  return b.archives || [];
}

export async function loadProjectFromDrive(params: {
  token: string;
  archive: DriveArchiveSummary;
  onProgress?: (text: string) => void;
}): Promise<StoryProject> {
  if (browseProject) {
    // a change from the last moment goes to the film it was made on before another film takes the story's place
    params.onProgress?.('Keeping your last changes...');
    const st = await settle(browseProject);
    if (st?.status === 'error')
      throw new Error(`${st.error || 'Your last change was not kept.'} Try again before loading another film.`);
  }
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
/** "Unsynced edits": changes in the film's draft (or on their way to it, or not kept: the studio refused or could not
 *  take the last one), or a destination folder other than the film's own (Sync then saves a copy there). */
export function cloudHasUnsyncedEdits(project: StoryProject): boolean {
  const s = (project as StoryvidProject).storyvidStorage;
  const live = getSaveState(project.id);
  if (live?.status === 'error' || hasUnsavedWork(project.id)) return true;
  if (!s?.key && !live?.key) return false;
  if (live?.draft || live?.status === 'pending' || live?.status === 'saving' || live?.status === 'conflict') return true;
  const film = (live?.key ?? s?.key ?? '').replace(/^exp~/, '');
  const dest = project.archiveRef?.project;
  return Boolean(dest && film && dest !== film && !s?.readOnly);
}

/** The panel's status line (Paperwing's driveSyncState): a change the studio did not keep shows there, in red, in
 *  place of "Synced". */
export function cloudRailState(project: StoryProject, state: DriveSyncUiState | undefined): DriveSyncUiState | undefined {
  const live = getSaveState(project.id);
  if (live?.status === 'error' || live?.status === 'conflict') {
    if (state?.status === 'planning' || state?.status === 'syncing') return state;
    const why = live.error || 'Your last change was not kept.';
    return { ...state, status: 'error', message: live.status === 'conflict' ? why : `Not saved: ${why.replace(/^Not saved:\s*/, '')}` };
  }
  return state;
}

/** Why Sync and the folder editor are off: what is on screen is read-only (a saved version, an experiment, the latest
 *  version while the film has a draft). Sync would save something else (the draft, or the latest version). */
export function cloudReadOnlyHint(project: StoryProject): string | null {
  const s = (project as StoryvidProject).storyvidStorage;
  if (!s || !isReadOnly(project) || !s.canEdit) return null; // a visitor signs in first (the panel offers it)
  if (s.key?.startsWith('exp~')) return 'An experiment is read-only here: promote it on the versions page to change the film.';
  if (s.hasDraft) return 'Read-only: this film has unsaved changes. Continue editing to go back to them and sync.';
  if (!s.draft && s.version < s.latest) return `Read-only: version ${s.version} of ${s.latest}. Continue from this version to change it.`;
  return 'Read-only here.';
}

function whenSaved(ts: number): { short: string; long: string } {
  const d = new Date(ts);
  const now = new Date();
  const time = d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  const day =
    d.toDateString() === now.toDateString()
      ? ''
      : d.toLocaleDateString([], { month: 'short', day: 'numeric', ...(d.getFullYear() === now.getFullYear() ? {} : { year: 'numeric' }) });
  const long = d.toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' });
  return { short: day ? `${day}, ${time}` : time, long };
}

function savedBy(by?: string): string {
  if (!by) return '';
  if (by === 'studio') return ' in the studio';
  if (by.startsWith('Cloud Run') || by.startsWith('GitHub Actions')) return ` by a pipeline run (${by})`; // store.run_context (older runs: GitHub Actions)
  if (by === 'local') return ' by a local run';
  return ` by ${by}`;
}

/** The status line when nothing was synced in this window: Paperwing's "Synced · <time>" is the time the version on
 *  screen (for a draft: the version it started from) was saved, by Sync, Save Version, a pipeline run or a restore,
 *  so it names the version, with the date when it is not today. */
export function cloudSyncedLabel(project: StoryProject, ts?: number): { text: string; title: string } {
  if (!ts) return { text: 'Synced', title: '' };
  const s = (project as StoryvidProject).storyvidStorage;
  const n = s?.where === 'bucket' ? (s.base ?? s.version) : 0;
  const w = whenSaved(ts);
  if (!n) return { text: `Synced · ${w.short}`, title: `Synced ${w.long}` };
  return { text: `Version ${n} · ${w.short}`, title: `Version ${n} of ${s?.film ?? 'this film'}, saved${savedBy(s?.syncedBy)} on ${w.long}` };
}
