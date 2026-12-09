// Replaces upstream src/utils/autoPipelineRunner.ts's runAutoEndToEndPipeline (plugin.ts OVERRIDES); its types and
// helpers stay upstream's. Paperwing runs Auto Produce in the browser, one Gemini call at a time through its own
// server. Here it is a run of the film on Cloud Run (paperwing/job.py: the same pipeline as python -m paperwing make),
// which spends at most the budget given in RunDialog and saves the film's next version at its end. The page follows
// it: each step's progress from the run's checkpoint in the bucket (the film as the run has it so far), the log's last
// line, and at the end the new version is opened. Leaving the page leaves the run going; opening the film again
// follows it again (App.tsx, attachCloudRun). The Screening Room's .mp4 render is a run too (renderOnCloudRun).
import { useSyncExternalStore } from 'react';
import {
  buildIdleStepsForProject,
  resolveAutoParameters,
  type AutoPipelineMode,
  type AutoPipelineRunState,
  type AutoPipelineStepState,
  type RunAutoPipelineOptions,
} from '../upstream/src/utils/autoPipelineRunner';
import type { StoryProject } from '../upstream/src/types/studio';
import {
  StudioError,
  money,
  runCancel,
  runEstimate,
  runStart,
  runStatus,
  type CloudRunView,
  type RunStatus,
} from './cloudService';
import { ensureFilm, getSaveState, isReadOnly, saveVersion, type StoryvidProject } from './projectStorage';
import { askAutoProduce, askRender, askStop, tell } from './RunDialog';
import { loadVersion } from './VersionsPage';

export * from '../upstream/src/utils/autoPipelineRunner';

const POLL_MS = 5000;

// ---------------------------------------------------------------- the runs this page follows
export interface Followed {
  projectId: string;
  key: string;
  kind: 'produce' | 'export';
  run: CloudRunView;
  fromVersion: number; // the film's latest version when the run started (it saves the next one)
  status?: RunStatus;
  error?: string;
  done?: boolean;
  version?: number; // the version it saved
  wake?: () => void;
}

const followed = new Map<string, Followed>(); // project id ->
const listeners = new Set<() => void>();
let tick = 0;

function emit() {
  tick += 1;
  for (const l of listeners) l();
}

export function useFollowed(projectId: string | undefined): Followed | undefined {
  useSyncExternalStore(
    (l) => {
      listeners.add(l);
      return () => listeners.delete(l);
    },
    () => tick
  );
  return projectId ? followed.get(projectId) : undefined;
}

/** A run this page is following and has not seen end. */
export function cloudFollowing(projectId?: string): boolean {
  for (const f of followed.values()) if (!f.done && (!projectId || f.projectId === projectId)) return true;
  return false;
}

function message(e: unknown): string {
  return e instanceof Error ? e.message : String(e);
}

function sleep(ms: number, signal: AbortSignal, f: Followed): Promise<void> {
  return new Promise((resolve) => {
    const t = setTimeout(done, ms);
    function done() {
      clearTimeout(t);
      signal.removeEventListener('abort', done);
      f.wake = undefined;
      resolve();
    }
    signal.addEventListener('abort', done);
    f.wake = done;
  });
}

function titleOf(p: StoryProject): string {
  return p.nativeTitle && p.nativeTitle !== p.title ? `${p.nativeTitle} (${p.title})` : p.title;
}

function baseState(project: StoryProject, mode: AutoPipelineMode, startedAt: number): AutoPipelineRunState {
  return {
    projectId: project.id,
    projectTitle: titleOf(project),
    mode,
    status: 'running',
    startedAt,
    currentStepId: null,
    steps: buildIdleStepsForProject(project),
    autoParams: resolveAutoParameters(project),
  };
}

function clip(s: string, n = 110): string {
  const one = s.replace(/\s+/g, ' ').trim();
  return one.length > n ? `${one.slice(0, n - 1)}…` : one;
}

function stepsOf(p: StoryProject | null | undefined, fallback: StoryProject): AutoPipelineStepState[] {
  if (p && Array.isArray(p.scenes)) {
    try {
      return buildIdleStepsForProject(p);
    } catch {
      /* a checkpoint the screens' helpers cannot read: show the steps as queued */
    }
  }
  return buildIdleStepsForProject(fallback).map((s) => ({
    ...s,
    status: 'pending' as const,
    detail: 'Queued',
    completedItems: undefined,
    totalItems: undefined,
  }));
}

/** The steps as the run has them so far: done by what its checkpoint holds, the first one not done running, with how
 *  much the run has spent and its log's last line. */
function progressState(f: Followed, mode: AutoPipelineMode, project: StoryProject): AutoPipelineRunState {
  const st = f.status;
  const checkpoint = st?.progress?.project ?? null;
  const steps = stepsOf(checkpoint ?? (mode === 'fresh-rebuild' ? null : project), project);
  const spent = st?.progress ? `${money(st.progress.spentUsd)}${f.run.budget ? ` of ${money(f.run.budget)}` : ''} spent` : '';
  const line = (st?.log ?? []).filter((l) => l.trim()).at(-1);
  const tail = [f.run.status === 'queued' ? 'starting on Cloud Run' : '', spent, line ? clip(line) : '']
    .filter(Boolean)
    .join(' · ');
  let i = steps.findIndex((s) => s.status !== 'completed' && s.status !== 'skipped');
  let detail: string;
  if (i >= 0) detail = steps[i].detail;
  else {
    i = steps.length - 1;
    detail = `Rendering the film${f.run.review ? ' and its automatic review' : ''}`;
  }
  steps[i] = { ...steps[i], status: 'running', detail: tail ? `${detail} — ${tail}` : detail };
  return {
    ...baseState(project, mode, (f.run.created ?? Date.now() / 1000) * 1000),
    currentStepId: steps[i].id,
    steps,
  };
}

interface FollowOptions {
  project: StoryProject;
  mode: AutoPipelineMode;
  signal: AbortSignal;
  updateProject: (updater: (prev: StoryProject) => StoryProject) => void;
  onProgress?: (state: AutoPipelineRunState) => void;
}

/** Follow a run until it ends (or the signal says to stop following it), then open the version it saved. -> the final
 *  Auto Produce state (null for a render, or when no longer followed). */
async function follow(f: Followed, o: FollowOptions): Promise<AutoPipelineRunState | null> {
  followed.set(f.projectId, f);
  emit();
  let misses = 0;
  while (!o.signal.aborted) {
    try {
      const st = await runStatus(f.key, o.signal);
      misses = 0;
      f.status = st;
      f.error = undefined;
      if (st.run && st.run.execution === f.run.execution) f.run = st.run;
      else if (f.run.status !== 'completed') {
        // the film's newest run is another one: ours ended (a run of a film starts only after the last one ended)
        f.run = { ...f.run, status: 'completed', conclusion: f.run.conclusion ?? 'success' };
      }
      emit();
      if (f.run.status === 'completed') break;
      if (o.onProgress) o.onProgress(progressState(f, o.mode, o.project));
    } catch (e) {
      if (o.signal.aborted) break;
      misses += 1;
      f.error = `Could not ask how the run is going (${message(e)}); asking again shortly.`;
      emit();
    }
    await sleep(misses ? Math.min(60000, POLL_MS * 2 ** misses) : POLL_MS, o.signal, f);
  }
  if (o.signal.aborted && f.run.status !== 'completed') {
    f.done = true;
    followed.delete(f.projectId);
    emit();
    return null;
  }

  const conclusion = f.run.conclusion;
  const latest = f.status?.latest ?? f.fromVersion;
  let project = o.project;
  if (latest > f.fromVersion) {
    try {
      const loaded = await loadVersion(f.key, null, f.projectId);
      o.updateProject(() => loaded);
      project = loaded;
      f.version = latest;
    } catch (e) {
      f.error = `The run saved version ${latest}, but it could not be opened here (${message(e)}): reload the page.`;
    }
  }
  f.done = true;
  emit();
  if (!o.onProgress) return null;

  const steps = stepsOf(project, project);
  const finishedAt = (f.run.updated ?? Date.now() / 1000) * 1000;
  const base = { ...baseState(project, o.mode, (f.run.created ?? Date.now() / 1000) * 1000), steps, finishedAt };
  let state: AutoPipelineRunState;
  if (conclusion === 'success') {
    state = { ...base, status: 'completed', hadWarnings: steps.some((s) => s.status !== 'completed' && s.status !== 'skipped') };
  } else if (conclusion === 'cancelled') {
    state = { ...base, status: 'cancelled' };
  } else {
    state = {
      ...base,
      status: 'error',
      summaryError:
        `The run on Cloud Run stopped with an error${f.run.message ? `: ${f.run.message}` : ''}. ` +
        (f.version ? `What it made is in version ${f.version}. ` : 'What it made so far is kept in the film\'s files. ') +
        `Its log: ${f.run.url}`,
    };
  }
  o.onProgress(state);
  return state;
}

// ---------------------------------------------------------------- Auto Produce
let asking = false;

export async function runAutoEndToEndPipeline({
  initialProject,
  mode,
  signal,
  updateProject,
  onProgress,
}: RunAutoPipelineOptions): Promise<AutoPipelineRunState> {
  const project = initialProject;
  const now = Date.now();
  const fail = (summaryError: string): AutoPipelineRunState => {
    const s: AutoPipelineRunState = { ...baseState(project, mode, now), status: 'error', finishedAt: Date.now(), summaryError };
    onProgress(s);
    return s;
  };
  const quiet: AutoPipelineRunState = { ...baseState(project, mode, now), status: 'cancelled', finishedAt: now };
  if (asking || cloudFollowing(project.id)) return quiet;
  if (isReadOnly(project))
    return fail(
      'What is on screen is read-only (a saved version, an experiment, or the view password). Open the film\'s latest ' +
        'version, or Continue from this version, to produce it.'
    );
  asking = true;
  let key: string;
  let fromVersion: number;
  let started: Awaited<ReturnType<typeof runStart>>;
  try {
    key = await ensureFilm(project);
    const est = await runEstimate(key, mode);
    const choice = await askAutoProduce(est, titleOf(project));
    if (!choice || signal.aborted) return quiet;
    fromVersion = est.latest;
    const draft = getSaveState(project.id)?.draft;
    if (draft) {
      const saved = await saveVersion(project.id, 'before Auto Produce');
      if (!saved.ok)
        return fail(
          saved.stale
            ? `A newer version (${saved.stale.latest}) was saved after your changes started: save them as a version ` +
                'from the banner above (or discard them) first.'
            : `Your changes could not be saved as a version first, so the run did not start: ${saved.error || ''}`
        );
      fromVersion = saved.version ?? fromVersion;
    }
    started = await runStart({
      key,
      kind: 'produce',
      mode,
      budget: choice.budget,
      review: choice.review,
      parallel: choice.parallel,
      beats: choice.beats,
    });
    if (started.savedVersion) fromVersion = started.savedVersion;
  } catch (e) {
    asking = false;
    if (e instanceof StudioError && e.status === 409 && e.body.job) {
      // a run of this film is going already (started elsewhere): follow it
      const a = await attachCloudRun({ project, signal, updateProject, onProgress });
      if (a) return a;
    }
    return fail(message(e));
  } finally {
    asking = false;
  }
  const f: Followed = { projectId: project.id, key, kind: 'produce', run: started.run, fromVersion };
  const startedState = progressState(f, mode, project);
  onProgress(startedState);
  return (await follow(f, { project, mode, signal, updateProject, onProgress })) ?? quiet;
}

/** App.tsx: when a film is opened (or the page loads), follow its run if one is going. */
export async function attachCloudRun(o: Omit<FollowOptions, 'mode'>): Promise<AutoPipelineRunState | null> {
  const p = o.project as StoryvidProject;
  const key = p.storyvidStorage?.key;
  if (!key || key.startsWith('exp~') || cloudFollowing()) return null;
  let st: RunStatus;
  try {
    st = await runStatus(key, o.signal);
  } catch {
    return null;
  }
  if (!st.active || !st.run || o.signal.aborted || cloudFollowing()) return null;
  const f: Followed = { projectId: p.id, key, kind: st.run.exportOnly ? 'export' : 'produce', run: st.run, fromVersion: st.latest, status: st };
  if (f.kind === 'export') return follow(f, { ...o, mode: 'smart-complete', onProgress: undefined });
  const mode: AutoPipelineMode = st.run.mode === 'fresh-rebuild' ? 'fresh-rebuild' : 'smart-complete';
  o.onProgress?.(progressState(f, mode, o.project));
  return follow(f, { ...o, mode });
}

/** App.tsx's Stop: stop the run on Cloud Run (asked first). */
export async function stopCloudRun(projectId?: string) {
  const f = projectId ? followed.get(projectId) : [...followed.values()].find((x) => !x.done);
  if (!f || f.done) return;
  if (!(await askStop(f.kind === 'export' ? 'The render' : 'The run'))) return;
  try {
    const r = await runCancel(f.key, f.run.execution);
    f.run = r.run;
    emit();
    f.wake?.();
  } catch (e) {
    f.error = `Not stopped: ${message(e)}`;
    emit();
  }
}

// ---------------------------------------------------------------- the .mp4 render
export async function renderOnCloudRun(
  project: StoryProject,
  updateProject: (updater: (prev: StoryProject) => StoryProject) => void
): Promise<void> {
  if (asking || cloudFollowing(project.id)) return;
  if (isReadOnly(project)) {
    await tell(
      'Read-only',
      'What is on screen is a saved version, an experiment, or the view password: the film is rendered from its ' +
        'latest version. Open that version to render it.'
    );
    return;
  }
  asking = true;
  let key: string;
  let started: Awaited<ReturnType<typeof runStart>>;
  let fromVersion: number;
  try {
    key = await ensureFilm(project);
    fromVersion = (await runStatus(key)).latest;
    const draft = Boolean(getSaveState(project.id)?.draft);
    if (!(await askRender(titleOf(project), draft))) return;
    if (draft) {
      const saved = await saveVersion(project.id, 'before rendering');
      if (!saved.ok) {
        await tell('Not rendered', saved.stale ? 'A newer version was saved after your changes started: save them as a version from the banner first.' : `Your changes could not be saved as a version first: ${saved.error || ''}`);
        return;
      }
      fromVersion = saved.version ?? fromVersion;
    }
    started = await runStart({ key, kind: 'export' });
    if (started.savedVersion) fromVersion = started.savedVersion;
  } catch (e) {
    asking = false;
    await tell('Not rendered', message(e));
    return;
  } finally {
    asking = false;
  }
  const f: Followed = { projectId: project.id, key, kind: 'export', run: started.run, fromVersion };
  await follow(f, { project, mode: 'smart-complete', signal: new AbortController().signal, updateProject });
}
