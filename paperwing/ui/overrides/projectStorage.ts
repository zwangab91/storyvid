// Wraps upstream src/utils/projectStorage.ts. Projects come from Google Cloud (pilotStories.ts loads them through the
// site's API), so the copy the browser keeps in IndexedDB is neither read nor written. Instead every change Paperwing
// hands to saveProjectToDb is kept in the film's working draft in Google Cloud (POST /api/ui/save,
// paperwing/webapp/paperwing_ui.py): a moment after the last change, one write at a time, each naming the draft it
// replaces so two windows cannot overwrite each other. A version is made only by the Drive panel's Sync
// (cloudArchive.ts) or the versions page's Save Version (saveVersion, POST /api/ui/commit), with an optional name;
// Discard drops the draft. A pilot with no film yet (the caterpillar as
// Paperwing ships it) becomes a film on its first change: version 1 is the pilot, the change its draft. Rendered films
// still use IndexedDB as upstream does.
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
}

export const SESSION = Math.random().toString(36).slice(2, 10) + Date.now().toString(36).slice(-4);
const DELAY = 1500;

const states = new Map<string, SaveState>();
const listeners = new Set<() => void>();
const lastSent = new Map<string, string>(); // project id -> the project as last kept (or as loaded), for no-op checks
const pending = new Map<string, StoryvidProject>();
const timers = new Map<string, ReturnType<typeof setTimeout>>();
const running = new Set<string>();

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

/** The project as it came from Google Cloud: what later changes are compared with, and where they are kept. */
export function adoptProject(p: StoryvidProject) {
  const s = p.storyvidStorage;
  lastSent.set(p.id, fingerprint(p));
  pending.delete(p.id);
  const t = timers.get(p.id);
  if (t) clearTimeout(t);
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
  });
  emit();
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
    } else if (r.status === 409) {
      set(id, { status: 'conflict', error: String(r.body.error || 'This film changed in another window; reload.') });
    } else {
      set(id, { status: 'error', error: String(r.body.error || `Not saved (${r.status}).`) });
    }
  } catch (e) {
    set(id, { status: 'error', error: `Not saved: ${e instanceof Error ? e.message : String(e)}` });
  } finally {
    running.delete(id);
    if (pending.has(id)) schedule(id);
  }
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
  const p = project as StoryvidProject;
  if (!states.has(p.id)) adoptProject({ ...p, storyvidStorage: p.storyvidStorage }); // a new custom story
  const st = states.get(p.id)!;
  if (st.status === 'readonly') return;
  const fp = fingerprint(p);
  if (lastSent.get(p.id) === fp) {
    // back to what is kept (or nothing changed at all): nothing to send
    pending.delete(p.id);
    if (st.status === 'pending') set(p.id, { status: 'idle' });
    return;
  }
  pending.set(p.id, p);
  if (st.status !== 'conflict' && st.status !== 'committing') set(p.id, { status: 'pending' });
  schedule(p.id);
}

/** Wait until this project's last change is kept (or has failed), before another version takes its place on screen
 *  or the draft is saved as a version. */
export async function settle(id: string): Promise<SaveState | undefined> {
  const t = timers.get(id);
  if (t) {
    clearTimeout(t);
    timers.delete(id);
  }
  while (running.has(id)) await new Promise((r) => setTimeout(r, 150));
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

/** Discard: drop the film's draft (the caller then opens the latest version). */
export async function discardDraft(id: string): Promise<void> {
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

export function hasUnsavedWork(): boolean {
  return pending.size > 0 || running.size > 0;
}

if (typeof window !== 'undefined') {
  window.addEventListener('beforeunload', (e) => {
    if (!hasUnsavedWork()) return; // a draft is in Google Cloud already; only a change still on its way is at risk
    for (const id of [...pending.keys()]) void flush(id);
    e.preventDefault();
    e.returnValue = '';
  });
}
