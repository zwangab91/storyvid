// What Paperwing's paid buttons reach on this site (Milestone 2, docs/ARCHITECTURE.md):
//   - every Generate (/api/pipeline/<step>: a storyboard, a cast list, a sheet, a keyframe, a clip, a voice, a cue) goes
//     to the studio's Gemini service on Cloud Run (paperwing/service.py) with a ticket for the film on screen, which the
//     site gives to the studio password only (paperwing/webapp/runs.py). The service keeps what it makes in the film's
//     files and answers with links, which the film's draft then keeps; it spends within the film's fix budget.
//   - Auto Produce and the .mp4 render start a run of the film on Cloud Run (overrides/cloudAutoProduce.ts,
//     overrides/RunDialog.tsx), which saves the film's next version when it ends.
// apiClient.ts's postJson sends through pipelineFetch (plugin.ts); App.tsx tells this module which story is on screen.
import { useSyncExternalStore } from 'react';
import type { StoryProject } from '../upstream/src/types/studio';
import { ensureFilm, isReadOnly, type StoryvidProject } from './projectStorage';

// ---------------------------------------------------------------- the site's API
export class StudioError extends Error {
  status: number;
  body: Record<string, unknown>;
  constructor(status: number, body: Record<string, unknown>) {
    super(String(body.error || `The studio answered ${status}.`));
    this.status = status;
    this.body = body;
  }
}

export async function api<T>(path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  const r = await fetch(path, {
    method: body === undefined ? 'GET' : 'POST',
    credentials: 'same-origin',
    headers: body === undefined ? { Accept: 'application/json' } : { Accept: 'application/json', 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
    signal,
  });
  let b: Record<string, unknown> = {};
  try {
    b = await r.json();
  } catch {
    b = {};
  }
  if (!r.ok) throw new StudioError(r.status, b);
  return b as T;
}

// ---------------------------------------------------------------- the story on screen
let onScreen: StoryProject | null = null;

/** App.tsx: the story whose pipeline is on screen (a Generate's files go into its film). */
export function setActiveStory(p: StoryProject | null) {
  onScreen = p;
}

// ---------------------------------------------------------------- the fix budget
export interface FixBudget {
  capUsd: number;
  spentUsd: number;
  runningUsd: number;
  leftUsd: number;
  fixes: number;
  capSet?: string;
  capBy?: string;
}

const budgets = new Map<string, FixBudget>();
const budgetListeners = new Set<() => void>();
let budgetTick = 0;

function setBudget(key: string, b: FixBudget | undefined) {
  if (!b) return;
  budgets.set(key, b);
  budgetTick += 1;
  for (const l of budgetListeners) l();
}

export function useFixBudget(key: string | null | undefined): FixBudget | undefined {
  useSyncExternalStore(
    (l) => {
      budgetListeners.add(l);
      return () => budgetListeners.delete(l);
    },
    () => budgetTick
  );
  return key ? budgets.get(key) : undefined;
}

export async function readFixBudget(key: string): Promise<FixBudget> {
  const b = await api<{ budget: FixBudget }>('/api/ui/fix-budget', { key });
  setBudget(key, b.budget);
  return b.budget;
}

export async function setFixBudget(key: string, capUsd: number): Promise<FixBudget> {
  const b = await api<{ budget: FixBudget }>('/api/ui/fix-budget', { key, capUsd });
  setBudget(key, b.budget);
  return b.budget;
}

// ---------------------------------------------------------------- tickets and the Gemini service
interface Ticket {
  key: string;
  token: string;
  expires: number; // epoch seconds
  url: string;
  budget: FixBudget;
}

const tickets = new Map<string, Promise<Ticket>>();

function ticketFor(key: string, fresh = false): Promise<Ticket> {
  const have = tickets.get(key);
  if (have && !fresh) {
    return have.then((t) => (t.expires - Date.now() / 1000 > 120 ? t : ticketFor(key, true)), () => ticketFor(key, true));
  }
  const got = api<Ticket>('/api/ui/ticket', { key }).then((t) => {
    setBudget(key, t.budget);
    return t;
  });
  tickets.set(key, got);
  got.catch(() => {
    if (tickets.get(key) === got) tickets.delete(key);
  });
  return got;
}

function refused(status: number, error: string): Response {
  return new Response(JSON.stringify({ error }), { status, headers: { 'Content-Type': 'application/json' } });
}

/** apiClient.ts's fetch: a Generate goes to the Gemini service with the film's ticket; anything else as Paperwing sends
 *  it. A refusal comes back as Paperwing's server answers one ({error}), so the screens show it where they show
 *  Paperwing's own. */
export async function pipelineFetch(url: string, init: RequestInit): Promise<Response> {
  if (!url.startsWith('/api/pipeline/')) return fetch(url, init);
  const story = onScreen;
  if (!story) return refused(400, 'Open a story first.');
  if ((story as StoryvidProject).storyvidStorage?.running)
    return refused(409, 'Auto Produce is making this film on Cloud Run: generate when the run ends, or stop the run.');
  if (isReadOnly(story))
    return refused(
      403,
      'What is on screen is read-only (a saved version, an experiment, or the view password): open the film\'s latest ' +
        'version, or Continue from this version, to generate.'
    );
  let key: string;
  let t: Ticket;
  try {
    key = await ensureFilm(story);
    t = await ticketFor(key);
  } catch (e) {
    const status = e instanceof StudioError ? e.status : 400;
    return refused(status, e instanceof Error ? e.message : String(e));
  }
  const send = (tk: Ticket) =>
    fetch(tk.url + url, {
      ...init,
      mode: 'cors',
      credentials: 'omit',
      headers: { ...(init.headers as Record<string, string>), Authorization: `Bearer ${tk.token}` },
    });
  let r: Response;
  try {
    r = await send(t);
    if (r.status === 401) {
      // the ticket ran out (or the service's keys moved): nothing was spent; once more with a new one
      t = await ticketFor(key, true);
      r = await send(t);
    }
  } catch (e) {
    if (e instanceof DOMException && e.name === 'AbortError') throw e;
    return refused(
      502,
      `The studio's Gemini service did not answer (${e instanceof Error ? e.message : String(e)}). If it was making ` +
        'something, it may still finish and keep it in the film\'s files; its cost counts in the fix budget.'
    );
  }
  void readFixBudget(key).catch(() => undefined);
  return r;
}

// ---------------------------------------------------------------- runs of the film on Cloud Run
export interface RunPrice {
  estimate: { beats: number; storyboard: boolean; video_seconds: number; images: number; cues: number; usd: number };
  reviewUsd: number;
  totalUsd: number;
  suggestedBudgetUsd: number;
}

// A Film length the dialog offers when the run makes a new storyboard: "story", as many beats as the story text needs;
// null, Paperwing's 5 to 8 (paperwing/webapp/runs.py LENGTHS)
export interface RunLength extends RunPrice {
  beats: 'story' | null;
  minutes: number;
}

export interface RunEstimate extends RunPrice {
  key: string;
  film: string;
  mode: string;
  lengths?: RunLength[];
  maxBudgetUsd: number;
  draft: boolean;
  spentUsd: number;
  parallel: number;
  latest: number;
}

export interface CloudRunView {
  id: string;
  execution: string;
  status: 'queued' | 'in_progress' | 'completed';
  conclusion: 'success' | 'failure' | 'cancelled' | null;
  message?: string | null;
  url: string;
  created?: number;
  started?: number;
  updated?: number;
  title: string;
  budget?: string | null;
  mode?: string | null;
  exportOnly?: boolean;
  review?: string | null;
}

export interface RunStatus {
  key: string;
  latest: number;
  run: CloudRunView | null;
  active: boolean;
  // what the run has made so far (its checkpoint): the film as the run has it, with links; what this run has spent
  // (spentUsd) and the film's total since it was first made (filmSpentUsd)
  progress?: { saved?: string; what?: string; base?: number; project?: StoryProject | null; spentUsd: number; filmSpentUsd?: number };
  log?: string[];
}

export const runEstimate = (key: string, mode: string) =>
  api<RunEstimate>('/api/ui/run/estimate', { key, mode, review: true });

export const runStart = (body: Record<string, unknown>) =>
  api<{ key: string; run: CloudRunView; savedVersion: number | null }>('/api/ui/run/start', body);

export const runStatus = (key: string, signal?: AbortSignal) =>
  api<RunStatus>(`/api/ui/run?key=${encodeURIComponent(key)}`, undefined, signal);

export const runCancel = (key: string, execution: string) =>
  api<{ run: CloudRunView }>('/api/ui/run/cancel', { key, execution });

export function money(usd: number | string | undefined | null): string {
  const n = Number(usd || 0);
  return `$${n.toFixed(2)}`;
}
