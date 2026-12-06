// Wraps upstream src/utils/projectStorage.ts. Projects come from Google Cloud (pilotStories.ts loads them through the
// site's API), so the copy the browser keeps in IndexedDB is neither read nor written. Instead every change Paperwing
// hands to saveProjectToDb is saved to Google Cloud as the film's next version (POST /api/ui/save,
// paperwing/webapp/paperwing_ui.py): a moment after the last change, one save at a time, each on top of the version the
// last one made. A pilot with no film yet (the caterpillar as Paperwing ships it) or a new custom story becomes a film
// on its first real change. Rendered films still use IndexedDB as upstream does.
//
// The Storage panel (StoragePanel.tsx) and the version banner (VersionsPage.tsx) show the state kept here.
import { useSyncExternalStore } from 'react';
import type { StoryProject } from '../upstream/src/types/studio';

export * from '../upstream/src/utils/projectStorage';

export interface StoryvidStorage {
  where: 'bucket' | 'branch' | 'template';
  key: string | null;
  area?: string;
  film?: string;
  version: number;
  latest: number;
  canSave: boolean;
  canEdit?: boolean; // signed in with the studio password: may continue from a version, promote, save
  readOnly: boolean;
  projectId?: string;
  saved?: string;
  by?: string;
  what?: string;
  verdict?: string;
  label?: string;
  usd?: number;
  historyUrl?: string;
  films?: { name: string; url: string }[];
}

export type StoryvidProject = StoryProject & { storyvidStorage?: StoryvidStorage; storyvidFolder?: string | null };

export interface SaveState {
  status: 'idle' | 'pending' | 'saving' | 'saved' | 'error' | 'conflict' | 'readonly';
  key: string | null;
  version: number;
  saved?: string;
  what?: string;
  error?: string;
}

export const SESSION = Math.random().toString(36).slice(2, 10) + Date.now().toString(36).slice(-4);
const DELAY = 1500;

const states = new Map<string, SaveState>();
const listeners = new Set<() => void>();
const lastSent = new Map<string, string>(); // project id -> the project as last saved (or as loaded), for no-op checks
const pending = new Map<string, StoryvidProject>();
const timers = new Map<string, ReturnType<typeof setTimeout>>();
const running = new Set<string>();

function emit() {
  for (const l of listeners) l();
}

function set(id: string, patch: Partial<SaveState>) {
  const prev = states.get(id) ?? { status: 'idle', key: null, version: 0 };
  states.set(id, { ...prev, ...patch });
  emit();
}

function fingerprint(p: StoryvidProject): string {
  const { updatedAt: _u, storyvidStorage: _s, storyvidFolder: _f, ...rest } = p as StoryvidProject & { updatedAt?: number };
  return JSON.stringify(rest);
}

/** The project as it came from Google Cloud: what later changes are compared with, and the version they go on top of. */
export function adoptProject(p: StoryvidProject) {
  const s = p.storyvidStorage;
  lastSent.set(p.id, fingerprint(p));
  pending.delete(p.id);
  const t = timers.get(p.id);
  if (t) clearTimeout(t);
  states.set(p.id, {
    status: s && s.readOnly ? 'readonly' : 'idle',
    key: s?.key ?? null,
    version: s?.version ?? 0,
    saved: s?.saved,
    what: s?.what,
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

async function post(body: unknown): Promise<{ status: number; body: Record<string, unknown> }> {
  const r = await fetch('/api/ui/save', {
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

async function flush(id: string, label?: string) {
  if (running.has(id)) return;
  const p = pending.get(id);
  if (!p && !label) return;
  const project = p ?? null;
  if (!project) return;
  pending.delete(id);
  const st = states.get(id) ?? { status: 'idle', key: project.storyvidStorage?.key ?? null, version: 0 };
  if (st.status === 'readonly' || st.status === 'conflict') return;
  running.add(id);
  set(id, { status: 'saving' });
  const fp = fingerprint(project);
  try {
    const r = await post({ key: st.key, base: st.version, project, session: SESSION, label, force: Boolean(label) });
    if (r.status === 200) {
      lastSent.set(id, fp);
      set(id, {
        status: 'saved',
        key: (r.body.key as string) ?? st.key,
        version: (r.body.version as number) ?? st.version,
        saved: (r.body.saved as string) ?? new Date().toISOString(),
        what: (r.body.what as string) ?? st.what,
        error: undefined,
      });
    } else if (r.status === 409) {
      set(id, { status: 'conflict', error: String(r.body.error || 'Someone saved this film meanwhile; reload.') });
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
    // back to what is saved (or nothing changed at all): nothing to send
    pending.delete(p.id);
    if (st.status === 'pending') set(p.id, { status: st.version ? 'saved' : 'idle' });
    return;
  }
  pending.set(p.id, p);
  if (st.status !== 'conflict') set(p.id, { status: 'pending' });
  schedule(p.id);
}

/** Save now under a name, even if nothing changed (the Storage panel's Save version). */
export async function saveVersionNow(project: StoryProject, label: string): Promise<SaveState | undefined> {
  const id = project.id;
  const t = timers.get(id);
  if (t) clearTimeout(t);
  while (running.has(id)) await new Promise((r) => setTimeout(r, 200));
  pending.set(id, project as StoryvidProject);
  await flush(id, label);
  return states.get(id);
}

/** Wait until this project's changes are saved (or have failed), before another version takes its place on screen. */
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

export function hasUnsavedWork(): boolean {
  return pending.size > 0 || running.size > 0;
}

if (typeof window !== 'undefined') {
  window.addEventListener('beforeunload', (e) => {
    if (!hasUnsavedWork()) return;
    for (const id of [...pending.keys()]) void flush(id);
    e.preventDefault();
    e.returnValue = '';
  });
}
