// Wraps upstream src/utils/projectStorage.ts. Projects come from Google Cloud (pilotStories.ts loads them through the
// site's API), so the copy the browser keeps in IndexedDB is neither read nor written. Instead every change Paperwing
// hands to saveProjectToDb is kept in the film's working draft in Google Cloud (POST /api/ui/save,
// paperwing/webapp/paperwing_ui.py): a moment after the last change, one write at a time, each naming the draft it
// replaces so two windows cannot overwrite each other. A version is made only by the Drive panel's Sync
// (cloudArchive.ts) or the versions page's Save Version (saveVersion, POST /api/ui/commit), with an optional name;
// Discard drops the draft. A pilot with no film yet (the caterpillar as
// Paperwing ships it) becomes a film on its first change: version 1 is the pilot, the change its draft (the screens
// then show it as that film: onStorageChange). Rendered films still use IndexedDB as upstream does.
//
// What is kept is what the person changed, never a screen's passing state: a Generate's "generating" or "error" status
// and its message (generation is off on the hosted site, so every Generate fails) and a film rendered in the browser
// (exportedRenders) are shown but not saved (forSaving), so they make no draft. A change the studio could not keep is
// not dropped: the screens say so, it is sent again with the next change (or Try again), and leaving the page warns.
// A saved version, an experiment or a viewer's visit is read-only: changes to it are refused (blockReadOnlyEdit).
//
// Paperwing's Drive panel over Google Cloud (cloudArchive.ts: "Unsynced edits", Sync) and the banner and versions page
// (VersionsPage.tsx) show the state kept here.
import { useSyncExternalStore } from 'react';
import type { StoryProject } from '../upstream/src/types/studio';

export * from '../upstream/src/utils/projectStorage';

export interface StoryvidStorage {
  where: 'bucket' | 'branch' | 'template';
  key: string | null;
  area?: string;
  film?: string;
  version: number; // the version on screen (for a draft: the version it started from)
  latest: number;
  base?: number;
  canSave: boolean; // may change it (its draft, or its latest version, whose first change starts the draft)
  canEdit?: boolean; // signed in with the studio password: may save versions, continue from one, promote
  readOnly: boolean;
  draft?: boolean; // what is on screen is the film's draft: changes not saved as a version yet
  draftGen?: string; // the draft's generation, which the next write replaces ("0": there is none)
  hasDraft?: boolean; // a saved version on screen while the film has a draft
  // a run of the film is making it (cloudAutoProduce.ts): what is on screen is the run's progress so far, read-only,
  // until the version it saves opens; runShown says which of its checkpoints is on screen
  running?: boolean;
  runShown?: string;
  stale?: boolean; // the draft started from an older version than the latest
  restoredFrom?: number;
  projectId?: string;
  saved?: string;
  by?: string;
  what?: string;
  verdict?: string;
  label?: string;
  usd?: number;
  historyUrl?: string;
  console?: string; // the story's folder in Google Cloud Console (hosted.py console_url)
  syncedBy?: string; // who saved the version whose time the panel shows (archiveRef.lastSyncedAt)
  archiveRef?: StoryProject['archiveRef'] | null; // the film's own archiveRef, which a save puts back
  // rendered films, the story's own MP4 first; an MP4's small copy for the Library card (paperwing/previews.py)
  films?: { name: string; url: string; bytes?: number; preview?: FilmPreview }[];
}

export interface FilmStoryboard {
  url: string; // one sheet of frames, `cols` to a row, a frame every `step` seconds
  w: number;
  h: number;
  cols: number;
  step: number;
  count: number;
}

export interface FilmPreview {
  url: string; // 360p, a keyframe every second
  storyboard?: FilmStoryboard;
}

export type StoryvidProject = StoryProject & { storyvidStorage?: StoryvidStorage; storyvidFolder?: string | null };

export interface SaveState {
  // idle: nothing waiting; pending: a change waits a moment; saving: it is being kept in the draft; committing: Save
  // Version is making the version
  status: 'idle' | 'pending' | 'saving' | 'committing' | 'error' | 'conflict' | 'readonly';
  key: string | null;
  version: number; // the version the work is on
  latest?: number;
  draft: boolean; // changes kept in the draft, not a version yet
  draftGen: string;
  stale?: boolean;
  saved?: string;
  what?: string;
  label?: string;
  error?: string;
  visit?: boolean; // a saved version, an experiment or the latest while a draft exists: looked at, not edited
}

export const SESSION = Math.random().toString(36).slice(2, 10) + Date.now().toString(36).slice(-4);
const DELAY = 1500;

const states = new Map<string, SaveState>();
const listeners = new Set<() => void>();
const lastSent = new Map<string, string>(); // project id -> the project as last kept (or as loaded), for no-op checks
const kept = new Map<string, StoryvidProject>(); // project id -> that project (forSaving takes statuses from it)
const pending = new Map<string, StoryvidProject>();
const failed = new Map<string, StoryvidProject>(); // a change the studio did not keep: sent again with the next one
const timers = new Map<string, ReturnType<typeof setTimeout>>();
const running = new Set<string>();
// The film's own state while a visit (an older version, an experiment) is on screen under the same Library id: put
// back when the screens go back to the film (restoreHome), so its draft goes on where it was.
const homes = new Map<string, { state: SaveState; sent?: string; kept?: StoryvidProject; pending?: StoryvidProject }>();

let tick = 0;

function emit() {
  tick += 1;
  for (const l of listeners) l();
}

/** Re-render on any project's save state (App.tsx: the Google Cloud panel's "Unsynced edits" and status line). */
export function useSaveStates(): number {
  return useSyncExternalStore(
    (l) => {
      listeners.add(l);
      return () => listeners.delete(l);
    },
    () => tick
  );
}

function set(id: string, patch: Partial<SaveState>) {
  const prev = states.get(id) ?? { status: 'idle', key: null, version: 0, draft: false, draftGen: '0' };
  states.set(id, { ...prev, ...patch });
  emit();
}

// archiveRef is left out: here it is the Google Cloud panel's destination box (paperwing_ui.py dress), which the server
// never saves (the film's own archiveRef goes back), so editing the box or a Sync's timestamp is not a change to keep.
function fingerprint(p: StoryvidProject): string {
  const { updatedAt: _u, storyvidStorage: _s, storyvidFolder: _f, archiveRef: _a, ...rest } = p as StoryvidProject & {
    updatedAt?: number;
  };
  return JSON.stringify(rest);
}

type Rec = Record<string, unknown>;
const PASSING = new Set(['generating', 'error']);

// A Generate's passing status ("generating", "error") and its message are the screen's, not the film's: what is saved
// keeps the status and message the thing had when last kept (a thing new since: idle, no message).
function keepStatus(next: Rec, base: Rec | undefined, status: string, error: string): Rec {
  if (!PASSING.has(next[status] as string)) return next;
  const out = { ...next };
  out[status] = base ? base[status] : 'idle';
  if (base && base[error] !== undefined) out[error] = base[error];
  else delete out[error];
  return out;
}

function byId(list: unknown): Map<string, Rec> {
  return new Map((Array.isArray(list) ? (list as Rec[]) : []).map((x) => [String(x?.id), x]));
}

/** The project as it is saved: without a Generate's passing status and message (see keepStatus) or a film rendered in
 *  this browser (exportedRenders: the render is not stored, so the film does not record it). `base` is the project as
 *  last kept. */
export function forSaving(p: StoryvidProject, base?: StoryvidProject): StoryvidProject {
  const b = base as unknown as Rec | undefined;
  let out = keepStatus(p as unknown as Rec, b, 'referenceSheetStatus', 'referenceSheetError');
  out = keepStatus(out, b, 'musicStatus', 'musicError');
  if (Array.isArray(p.characters)) {
    const was = byId(base?.characters);
    out = { ...out, characters: p.characters.map((c) => keepStatus(c as unknown as Rec, was.get(c.id), 'referenceSheetStatus', 'referenceSheetError')) };
  }
  if (Array.isArray(p.scenes)) {
    const was = byId(base?.scenes);
    out = {
      ...out,
      scenes: p.scenes.map((s) => {
        const w = was.get(s.id);
        let r = keepStatus(s as unknown as Rec, w, 'keyframeStatus', 'keyframeError');
        r = keepStatus(r, w, 'videoStatus', 'videoError');
        return keepStatus(r, w, 'narrationStatus', 'narrationError');
      }),
    };
  }
  if (p.musicCues && typeof p.musicCues === 'object') {
    const was = (base?.musicCues ?? {}) as Record<string, Rec | undefined>;
    out = {
      ...out,
      musicCues: Object.fromEntries(
        Object.entries(p.musicCues).map(([mood, cue]) => [mood, cue ? keepStatus(cue as unknown as Rec, was[mood], 'status', 'error') : cue])
      ),
    };
  }
  if (base?.exportedRenders === undefined) {
    if ('exportedRenders' in out) {
      out = { ...out };
      delete out.exportedRenders;
    }
  } else out = { ...out, exportedRenders: base.exportedRenders };
  return out as unknown as StoryvidProject;
}

/** What is on screen is a saved version, an experiment, or the latest version while the film has a draft: something
 *  looked at, under the Library's id for the story, not the film to edit (the Library keeps showing the film). */
export function isVisit(p: StoryProject | null | undefined): boolean {
  const s = (p as StoryvidProject | null | undefined)?.storyvidStorage;
  if (!s?.key) return false;
  return s.key.startsWith('exp~') || Boolean(s.running) || Boolean(s.hasDraft) || (!s.draft && s.version < s.latest);
}

/** The project as it came from Google Cloud: what later changes are compared with, and where they are kept. */
export function adoptProject(p: StoryvidProject) {
  const s = p.storyvidStorage;
  const visit = isVisit(p);
  const cur = states.get(p.id);
  const t = timers.get(p.id);
  if (t) clearTimeout(t);
  timers.delete(p.id);
  if (visit && cur && !cur.visit) {
    // the film's own state waits for the screens to come back to it (restoreHome)
    homes.set(p.id, { state: cur, sent: lastSent.get(p.id), kept: kept.get(p.id), pending: pending.get(p.id) ?? failed.get(p.id) });
  } else if (!visit) homes.delete(p.id);
  lastSent.set(p.id, fingerprint(p));
  kept.set(p.id, p);
  pending.delete(p.id);
  failed.delete(p.id);
  states.set(p.id, {
    status: s && s.readOnly ? 'readonly' : 'idle',
    key: s?.key ?? null,
    version: s?.base ?? s?.version ?? 0,
    latest: s?.latest,
    draft: Boolean(s?.draft),
    draftGen: s?.draftGen ?? '0',
    stale: s?.stale,
    saved: s?.saved,
    what: s?.what,
    label: s?.label,
    visit,
  });
  emit();
}

/** Back from a visit to the film itself: its state as it was before the visit (App.tsx puts the film back on screen).
 *  False when there is nothing to put back. */
export function restoreHome(id: string): boolean {
  const h = homes.get(id);
  if (!h) return false;
  homes.delete(id);
  states.set(id, h.state);
  if (h.sent !== undefined) lastSent.set(id, h.sent);
  if (h.kept) kept.set(id, h.kept);
  if (h.pending) {
    pending.set(id, h.pending);
    states.set(id, { ...h.state, status: 'pending' });
    schedule(id);
  }
  emit();
  return true;
}

export function getSaveState(id: string): SaveState | undefined {
  return states.get(id);
}

export function useSaveState(id: string): SaveState | undefined {
  return useSyncExternalStore(
    (l) => {
      listeners.add(l);
      return () => listeners.delete(l);
    },
    () => states.get(id)
  );
}

export async function loadSavedProjects(): Promise<StoryProject[]> {
  return [];
}

async function call(path: string, body: unknown): Promise<{ status: number; body: Record<string, unknown> }> {
  const r = await fetch(path, {
    method: 'POST',
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  let b: Record<string, unknown> = {};
  try {
    b = await r.json();
  } catch {
    b = { error: `The studio answered ${r.status}.` };
  }
  return { status: r.status, body: b };
}

// The screens follow a story that became a film with its first change (App.tsx merges the patch into the project on
// screen, without saving it): from then on it is that film, in Google Cloud / films / <film>.
type StorageListener = (id: string, patch: Partial<StoryvidProject>) => void;
const storageListeners = new Set<StorageListener>();

export function onStorageChange(l: StorageListener): () => void {
  storageListeners.add(l);
  return () => {
    storageListeners.delete(l);
  };
}

function becameFilm(id: string, project: StoryvidProject, b: Record<string, unknown>) {
  const film = String(b.key);
  const s0 = project.storyvidStorage;
  const version = Number(b.base ?? b.version ?? 1);
  const latest = Number(b.latest ?? version);
  const saved = typeof b.saved === 'string' ? Date.parse(b.saved) : NaN;
  const storage: StoryvidStorage = {
    ...(s0 ?? { films: [] }),
    where: 'bucket',
    key: film,
    area: 'films',
    film,
    version,
    latest,
    base: version,
    draft: Boolean(b.draft),
    draftGen: String(b.draftGen ?? '0'),
    stale: false,
    canSave: true,
    canEdit: true,
    readOnly: false,
    projectId: s0?.projectId ?? project.id,
    syncedBy: 'studio',
    // the film keeps the archiveRef it was saved with: Paperwing's own (a pilot), or the new story's
    archiveRef: s0 && 'archiveRef' in s0 ? s0.archiveRef : (project.archiveRef ?? null),
  };
  const patch: Partial<StoryvidProject> = {
    storyvidFolder: film,
    storyvidStorage: storage,
    archiveRef: { series: 'films', project: film, autoSave: false, lastSyncedAt: Number.isNaN(saved) ? undefined : saved },
  };
  const k = kept.get(id);
  if (k) kept.set(id, { ...k, ...patch });
  for (const l of storageListeners) l(id, patch);
}

async function flush(id: string) {
  if (running.has(id)) return;
  const project = pending.get(id);
  if (!project) return;
  pending.delete(id);
  const st = states.get(id) ?? { status: 'idle', key: project.storyvidStorage?.key ?? null, version: 0, draft: false, draftGen: '0' };
  if (st.status === 'readonly' || st.status === 'conflict') return;
  running.add(id);
  set(id, { status: 'saving' });
  const fp = fingerprint(project);
  try {
    const r = await call('/api/ui/save', { key: st.key, base: st.version, draftGen: st.draftGen, project, session: SESSION });
    if (r.status === 200) {
      lastSent.set(id, fp);
      kept.set(id, project);
      failed.delete(id);
      const b = r.body;
      set(id, {
        status: 'idle',
        key: (b.key as string) ?? st.key,
        version: (b.base as number) ?? st.version,
        latest: (b.latest as number) ?? st.latest,
        draft: Boolean(b.draft),
        draftGen: (b.draftGen as string) ?? st.draftGen,
        stale: Boolean(b.stale),
        saved: (b.saved as string) ?? st.saved,
        what: (b.what as string) ?? st.what,
        error: undefined,
      });
      if (b.created && b.key) becameFilm(id, project, b);
    } else if (r.status === 409) {
      set(id, { status: 'conflict', error: String(r.body.error || 'This film changed in another window; reload.') });
    } else {
      if (!pending.has(id)) failed.set(id, project);
      set(id, { status: 'error', error: String(r.body.error || `Not saved (the studio answered ${r.status}).`) });
    }
  } catch (e) {
    if (!pending.has(id)) failed.set(id, project);
    set(id, { status: 'error', error: `Not saved: ${e instanceof Error ? e.message : String(e)}` });
  } finally {
    running.delete(id);
    if (pending.has(id)) {
      // a change made meanwhile goes next (it carries the one that failed, if one did)
      if (states.get(id)?.status !== 'conflict') set(id, { status: 'pending' });
      schedule(id);
    }
  }
}

/** Try again: send the change the studio did not keep (the banner's button). */
export async function retrySave(id: string): Promise<SaveState | undefined> {
  const p = failed.get(id);
  if (p && !pending.has(id)) pending.set(id, p);
  failed.delete(id);
  if (pending.has(id)) set(id, { status: 'pending' });
  return settle(id);
}

function schedule(id: string) {
  const t = timers.get(id);
  if (t) clearTimeout(t);
  timers.set(
    id,
    setTimeout(() => {
      timers.delete(id);
      void flush(id);
    }, DELAY)
  );
}

export async function saveProjectToDb(project: StoryProject): Promise<void> {
  const p0 = project as StoryvidProject;
  if (!states.has(p0.id)) adoptProject({ ...p0, storyvidStorage: p0.storyvidStorage }); // a new custom story
  const st = states.get(p0.id)!;
  if (st.status === 'readonly') return;
  const p = forSaving(p0, kept.get(p0.id));
  const fp = fingerprint(p);
  if (lastSent.get(p.id) === fp) {
    // back to what is kept (or nothing to keep: a Generate's status, a render in this browser): nothing to send
    pending.delete(p.id);
    failed.delete(p.id);
    if (st.status === 'pending' || st.status === 'error') set(p.id, { status: 'idle', error: undefined });
    return;
  }
  pending.set(p.id, p);
  if (st.status !== 'conflict' && st.status !== 'committing') set(p.id, { status: 'pending' });
  schedule(p.id);
}

/** Wait until this project's last change is kept (or has failed), before another version takes its place on screen
 *  or the draft is saved as a version. A change that failed before is tried once more. */
export async function settle(id: string): Promise<SaveState | undefined> {
  const t = timers.get(id);
  if (t) {
    clearTimeout(t);
    timers.delete(id);
  }
  while (running.has(id)) await new Promise((r) => setTimeout(r, 150));
  const again = failed.get(id);
  if (again && !pending.has(id)) {
    failed.delete(id);
    pending.set(id, again);
  }
  if (pending.has(id)) await flush(id);
  while (running.has(id)) await new Promise((r) => setTimeout(r, 150));
  return states.get(id);
}

export interface CommitResult {
  ok: boolean;
  version?: number;
  stale?: { base: number; latest: number };
  error?: string;
}

/** Save Version: the film's draft becomes its next version, with an optional name. force: on top of a version saved
 *  after the draft started (the server asks first: CommitResult.stale). */
export async function saveVersion(id: string, label: string, force = false): Promise<CommitResult> {
  const st0 = await settle(id);
  if (!st0 || st0.status === 'error' || st0.status === 'conflict' || st0.status === 'readonly')
    return { ok: false, error: st0?.error || 'Nothing to save here.' };
  if (!st0.draft) return { ok: true, version: st0.version };
  running.add(id);
  set(id, { status: 'committing' });
  try {
    const r = await call('/api/ui/commit', { key: st0.key, draftGen: st0.draftGen, label, force });
    const b = r.body;
    if (r.status === 200) {
      set(id, {
        status: 'idle',
        version: b.version as number,
        latest: b.version as number,
        draft: false,
        draftGen: (b.draftGen as string) ?? st0.draftGen,
        stale: false,
        saved: b.saved as string,
        what: b.what as string,
        label: (b.label as string) || undefined,
        error: undefined,
      });
      return { ok: true, version: b.version as number };
    }
    if (r.status === 409 && b.stale) {
      set(id, { status: 'idle', stale: true, latest: b.latest as number });
      return { ok: false, stale: { base: b.base as number, latest: b.latest as number }, error: String(b.error || '') };
    }
    if (r.status === 409 && b.conflict) {
      set(id, { status: 'conflict', error: String(b.error) });
      return { ok: false, error: String(b.error) };
    }
    set(id, { status: 'idle' });
    return { ok: false, error: String(b.error || `Not saved (${r.status}).`) };
  } catch (e) {
    set(id, { status: 'idle' });
    return { ok: false, error: `Not saved: ${e instanceof Error ? e.message : String(e)}` };
  } finally {
    running.delete(id);
    if (pending.has(id)) {
      set(id, { status: 'pending' });
      schedule(id); // a change made meanwhile starts the next draft
    }
  }
}

/** The film this story is kept as, made now if it is not one yet (a pilot as Paperwing ships it, which becomes a film
 *  at its first change): a Generate or a run needs the film its files go into. Waits for the last change to be kept. */
export async function ensureFilm(project: StoryProject): Promise<string> {
  const id = project.id;
  const st = await settle(id);
  if (st?.key) return st.key;
  const own = (project as StoryvidProject).storyvidStorage?.key;
  if (own) return own;
  if (!states.has(id)) adoptProject(project as StoryvidProject);
  if (states.get(id)?.status === 'readonly') throw new Error('This story is read-only here.');
  pending.set(id, forSaving(project as StoryvidProject, kept.get(id)));
  await flush(id);
  const after = states.get(id);
  if (!after?.key) throw new Error(after?.error || 'This story could not be saved as a film, so nothing was made.');
  return after.key;
}

/** After a Sync that did not send the story back (cloudArchive.ts): the draft is now this version. */
export function applySync(id: string, b: { version?: number; draftGen?: string; saved?: string; what?: string; label?: string }) {
  if (!b.version) return;
  set(id, {
    status: 'idle',
    version: b.version,
    latest: b.version,
    draft: false,
    draftGen: b.draftGen ?? states.get(id)?.draftGen ?? '0',
    stale: false,
    saved: b.saved,
    what: b.what,
    label: b.label || undefined,
    error: undefined,
  });
}

/** Discard: drop the film's draft (the caller then opens the latest version). A change still waiting, or one that was
 *  not kept, goes with it. */
export async function discardDraft(id: string): Promise<void> {
  const t = timers.get(id);
  if (t) clearTimeout(t);
  timers.delete(id);
  pending.delete(id);
  failed.delete(id);
  const st = await settle(id);
  if (!st?.key) return;
  const r = await call('/api/ui/discard', { key: st.key, draftGen: st.draftGen });
  if (r.status !== 200) throw new Error(String(r.body.error || `The studio answered ${r.status}.`));
}

/** Continue from version N: start the film's draft from it (the caller then opens the draft). Asks the server to
 *  replace unsaved changes only when `replace` is set; otherwise answers `needsReplace` with what they are. */
export async function continueFrom(key: string, version: number, replace = false): Promise<{ needsReplace?: string }> {
  const r = await call('/api/ui/continue', { key, version, replace, session: SESSION });
  if (r.status === 409 && r.body.draftOpen) return { needsReplace: String(r.body.what || 'unsaved changes') };
  if (r.status !== 200) throw new Error(String(r.body.error || `The studio answered ${r.status}.`));
  return {};
}

/** A change still on its way to the draft, or one the studio did not keep: leaving the page would lose it. */
export function hasUnsavedWork(id?: string): boolean {
  if (id !== undefined) return pending.has(id) || running.has(id) || failed.has(id);
  return pending.size > 0 || running.size > 0 || failed.size > 0;
}

/** Nothing of this project is on its way or waiting to be saved: it may be replaced by a fresh copy. */
export function isQuiet(id: string): boolean {
  const st = states.get(id)?.status;
  return !hasUnsavedWork(id) && (st === undefined || st === 'idle' || st === 'readonly');
}

// ---------------------------------------------------------------- read-only
/** What is on screen may not be changed: a saved version, an experiment, the latest while a draft exists, or any
 *  story for a visitor with the view password. */
export function isReadOnly(p: StoryProject | null | undefined): boolean {
  if (!p) return false;
  const s = (p as StoryvidProject).storyvidStorage;
  return Boolean(s?.readOnly) || states.get(p.id)?.status === 'readonly';
}

let refused = { id: '', at: 0 };

/** App.tsx: a change to a read-only project is not made (so its inputs stay as they are) and the screens say why
 *  (VersionBanner). Switching the Screening Room's audio track (activeAudioLocale) is a way of looking, not a change:
 *  it is shown (and never saved, as nothing on a read-only project is). Called inside React's state updater, so the
 *  screens hear of it just after. */
export function blockReadOnlyEdit(p: StoryProject | null | undefined, next?: StoryProject): boolean {
  if (!p || !isReadOnly(p)) return false;
  if (next && next.activeAudioLocale !== p.activeAudioLocale) return false;
  refused = { id: p.id, at: Date.now() };
  queueMicrotask(emit);
  return true;
}

/** When a change to this project was last refused (0: never). */
export function useRefusedEdit(id: string): number {
  useSaveStates();
  return refused.id === id ? refused.at : 0;
}

if (typeof window !== 'undefined') {
  window.addEventListener('beforeunload', (e) => {
    if (!hasUnsavedWork()) return; // a draft is in Google Cloud already; only a change not kept yet is at risk
    for (const [id, p] of [...failed.entries()]) if (!pending.has(id)) pending.set(id, p);
    for (const id of [...pending.keys()]) void flush(id);
    e.preventDefault();
    e.returnValue = '';
  });
}
