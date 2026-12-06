// The hosted studio's JSON API (paperwing/webapp/hosted.py), as the studio uses it.
import type { StoryProject } from '../upstream/src/types/studio';

export type Kind = 'keyframe' | 'clip';
export type AssetState = 'missing' | 'redo' | 'outdated' | 'fresh';

export interface Auth {
  role: 'edit' | 'view' | 'none';
  canEdit: boolean;
  canRun: boolean;
  viewRequired: boolean;
  reason: string | null;
  storage: 'bucket' | 'branch';
}

export interface StageCount {
  done: number;
  total: number;
  complete: boolean;
  outdated?: number;
  redo?: number;
  errors?: number;
}

export interface Stages {
  story: StageCount;
  cast: StageCount;
  voice: StageCount;
  keyframes: StageCount;
  clips: StageCount;
  music: StageCount;
  screening: StageCount;
}

export interface Asset {
  state: AssetState;
  reasons: string[];
  error?: string | null;
}

export interface DerivedScene {
  id: string;
  index: number;
  voice: Asset & { measured?: number; estimate?: number };
  keyframe: Asset & { tagged: string[]; pilotArt: boolean };
  clip: Asset & { duration?: number; target: number; lengthOff: boolean };
  mood: string;
  effective: number;
}

export interface Derived {
  scenes: DerivedScene[];
  sheets: Record<string, Asset & { exists: boolean }>;
  cues: Record<string, Asset & { audio?: string; prompt: string; used: boolean; beats: number[] }>;
  usedMoods: string[];
  film: Asset & { file?: string };
  films: { file: string; format: string; bytes: number; main: boolean }[];
  stages: Stages;
  runtime: number;
  spend: { total_usd: number; calls: number; by_purpose: { purpose: string; calls: number; usd: number }[] };
}

export interface Review {
  scene: string;
  kind: Kind;
  take: string;
  status: 'approved' | 'retake' | null;
  note: string;
  notes: { at: number; text: string }[];
  by?: string;
  t?: number | null;
  inherited?: boolean;
}

export interface ReviewState {
  current: Record<string, { keyframe: string | null; clip: string | null }>;
  reviews: Record<string, Review>;
  counts: { waiting: number; retake: number; approved: number; missing?: number; scenes: number };
  retakes: { scene: string; kind: Kind }[];
}

export interface Master {
  master: number;
  version: number;
  saved: string;
  by?: string;
  note?: string;
  title?: string;
  count?: number;
  files?: { name: string; bytes?: number; url: string; download: string }[];
}

export interface Storage {
  area: 'films' | 'experiments';
  film: string;
  version: number;
  saved?: string;
  by?: string;
  what?: string;
  parent?: { area: string; film: string; version: number } | null;
  note?: string | null;
  verdict?: string | null;
}

export interface Job {
  id: string | null;
  key: string;
  label: string;
  status: 'running' | 'done' | 'stopped' | 'error';
  url?: string;
  lines: string[];
  queued?: boolean;
  started: number;
  finished?: number | null;
  pollMs?: number;
}

export interface FilmPayload {
  key: string;
  project: StoryProject & Record<string, any>;
  derived: Derived;
  media: Record<string, string>;
  downloads: Record<string, string>;
  readOnly: boolean;
  canRun: boolean;
  job: Job | null;
  storage?: Storage;
  review?: ReviewState;
  master?: Master | null;
  origin?: string | null;
  auth: Auth;
  budget?: number | null;
  runManifest?: string | null;
  runMode?: string | null;
  knobs: { project: string[]; scene: string[]; character: string[]; cue: string[] };
  notes: string[];
  changed?: number;
}

export interface Take {
  id: string;
  rel: string;
  url: string | null;
  bytes?: number;
  mtime?: number;
  version: number;
  lastVersion: number;
  saved?: string;
  by?: string;
  fields: Record<string, any>;
  shown: Record<string, any>;
}

export interface Takes {
  key: string;
  version: number;
  scenes: Record<string, { keyframe: Take[]; clip: Take[] }>;
}

export interface LibraryFilm {
  key: string;
  title: string;
  nativeTitle?: string;
  language?: string;
  beats: number;
  clips: number;
  coverUrl?: string | null;
  palette?: string[];
  area?: 'films' | 'experiments';
  film?: string;
  version?: number;
  saved?: string;
  verdict?: string | null;
  note?: string | null;
  stages?: Stages;
  spent?: number;
  runtime?: number;
  budget?: number | null;
  reviews?: ReviewState['counts'];
  retakes?: number;
  master?: { master: number; version: number; saved: string } | null;
  origin?: string | null;
  running?: Job | null;
  error?: string;
}

export interface Library {
  films: LibraryFilm[];
  storage: 'bucket' | 'branch';
  auth: Auth;
}

export interface HistoryEntry {
  version: number;
  saved?: string;
  by?: string;
  what?: string;
  usd?: number;
  beats?: number;
  clips?: number;
  parent?: string;
  verdict?: string;
  note?: string;
  restoredFrom?: string;
}

export interface Plan {
  kind: 'pictures' | 'clips' | 'all';
  stages: string[] | null;
  retakes: { scene: string; kind: Kind }[];
  mode: string;
  estimate: { usd: number; items: string[]; note?: string } | null;
  spent: number;
  budget: number | null;
  budgetLeft: number | null;
  minutes?: number;
  clips: [number, number] | null;
  activeRun: Job | null;
  manifest: { path: string; name: string };
  actionsUrl: string;
}

export class ApiError extends Error {
  status: number;
  body: any;
  constructor(status: number, message: string, body: any) {
    super(message);
    this.status = status;
    this.body = body;
  }
}

async function call<T>(method: string, path: string, body?: unknown): Promise<T> {
  const res = await fetch(path, {
    method,
    headers: body !== undefined ? { 'Content-Type': 'application/json' } : undefined,
    body: body !== undefined ? JSON.stringify(body) : undefined,
    credentials: 'same-origin',
  });
  const text = await res.text();
  let data: any = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = null;
  }
  if (!res.ok) {
    throw new ApiError(res.status, (data && data.error) || `The studio answered ${res.status}`, data);
  }
  return data as T;
}

const enc = encodeURIComponent;

export const api = {
  library: () => call<Library>('GET', '/api/library'),
  film: (key: string) => call<FilmPayload>('GET', `/api/projects/${enc(key)}`),
  takes: (key: string) => call<Takes>('GET', `/api/projects/${enc(key)}/takes`),
  history: (key: string) =>
    call<{ key: string; current: number; versions: HistoryEntry[] }>('GET', `/api/projects/${enc(key)}/history`),
  masters: (key: string) => call<{ masters: Master[] }>('GET', `/api/projects/${enc(key)}/masters`),
  job: (id: string) => call<Job>('GET', `/api/jobs/${enc(id)}`),
  login: (password: string) => call<{ ok: boolean; auth: Auth }>('POST', '/api/login', { password }),
  logout: () => call<{ ok: boolean }>('POST', '/api/logout', {}),
  patch: (key: string, changes: { target: string; id?: string; field: string; value: unknown }[]) =>
    call<FilmPayload>('PATCH', `/api/projects/${enc(key)}`, { changes }),
  review: (key: string, r: Omit<Review, 'by' | 't'>) =>
    call<ReviewState & { review: Review }>('POST', `/api/projects/${enc(key)}/review`, r),
  useTake: (key: string, scene: string, kind: Kind, take: string, approve = false) =>
    call<FilmPayload>('POST', `/api/projects/${enc(key)}/take`, { scene, kind, take, approve }),
  publish: (key: string, version: number, note: string) =>
    call<{ published: number; master: Master }>('POST', `/api/projects/${enc(key)}/publish`, { version, note }),
  plan: (key: string, kind: Plan['kind']) => call<Plan>('POST', `/api/projects/${enc(key)}/plan`, { kind }),
  run: (key: string, kind: Plan['kind']) => call<Job>('POST', `/api/projects/${enc(key)}/run`, { kind, studio: true }),
  restore: (key: string, version: number) =>
    call<FilmPayload & { restored: number; version: number }>('POST', `/api/projects/${enc(key)}/restore`, { version }),
  promote: (key: string) =>
    call<{ key: string; version: number; promoted: string }>('POST', `/api/projects/${enc(key)}/promote`, {}),
  mark: (key: string, verdict: string | null, note?: string) =>
    call<FilmPayload>('POST', `/api/projects/${enc(key)}/mark`, { verdict, note }),
};

/** Paperwing's components take a project whose media are URLs: swap every media reference for its link. */
export function withMediaUrls<T>(value: T, media: Record<string, string>): T {
  if (typeof value === 'string') return ((media[value] ?? value) as unknown) as T;
  if (Array.isArray(value)) return (value.map((v) => withMediaUrls(v, media)) as unknown) as T;
  if (value && typeof value === 'object') {
    const out: Record<string, unknown> = {};
    for (const [k, v] of Object.entries(value as Record<string, unknown>)) out[k] = withMediaUrls(v, media);
    return out as T;
  }
  return value;
}

export function money(usd: number | null | undefined, digits = 2): string {
  if (usd === null || usd === undefined || Number.isNaN(usd)) return '—';
  return `$${usd.toFixed(digits)}`;
}

export function when(iso?: string | null): string {
  if (!iso) return '';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString(undefined, { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' });
}
