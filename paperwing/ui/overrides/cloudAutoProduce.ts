// Replaces upstream src/utils/autoPipelineRunner.ts's runAutoEndToEndPipeline (plugin.ts OVERRIDES); its types and
// helpers stay upstream's. Paperwing runs Auto Produce in the browser, one Gemini call at a time through its own
// server. Here it is a run of the film on Cloud Run (paperwing/job.py: the same pipeline as python -m paperwing make),
// which spends at most the budget given in RunDialog and saves the film's next version at its end. The page follows
// it: each step's progress from the run's checkpoint in the bucket (the film as the run has it so far), the log's last
// line, and at the end the new version is opened. While it goes, every screen (the rail, the storyboard, the cast,
// keyframes, clips) shows the film as the run has it so far, read-only, as Paperwing's own Auto Produce fills them in
// as it works (showProgress). Leaving the page leaves the run going; opening the film again follows it again (App.tsx,
// attachCloudRun). The Screening Room's .mp4 render is a run too (renderOnCloudRun).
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
import { adoptProject, ensureFilm, getSaveState, isReadOnly, saveVersion, type StoryvidProject } from './projectStorage';
import { askAutoProduce, askRender, askStop, tell } from './RunDialog';
import { loadVersion } from './VersionsPage';

export * from '../upstream/src/utils/autoPipelineRunner';

const POLL_MS = 5000;

// ---------------------------------------------------------------- the screens' stories (App.tsx)
type Replace = (id: string, fn: (cur: StoryProject) => StoryProject) => void;
let replaceOnScreen: Replace | null = null;

/** App.tsx: how a story on screen is replaced whole (setProjects, past the read-only guard: a run's progress is
 *  read-only, and each new checkpoint, then the version the run saved, takes its place). */
export function setProjectReplacer(fn: Replace | null) {
  replaceOnScreen = fn;
}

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
  home?: StoryvidProject; // the film as it was on screen before the run's progress took its place
  shown?: boolean; // the run's progress has been on screen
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

/** The film as this run has it, from its checkpoint: null while the checkpoint is still the film the run started
 *  from, i.e. a Rebuild From Scratch whose new storyboard has not landed (the run records when it did: autoProduce's
 *  storyboardAt; Google's clock and the job's may be a little apart). */
function madeByThisRun(f: Followed, mode: AutoPipelineMode): StoryProject | null {
  const p = f.status?.progress?.project;
  if (!p || !Array.isArray(p.scenes)) return null;
  if ((f.run.mode ?? mode) !== 'fresh-rebuild') return p;
  const at = (p as StoryProject & { autoProduce?: { storyboardAt?: number } }).autoProduce?.storyboardAt;
  const t0 = (f.run.created ?? f.run.started ?? 0) * 1000;
  return typeof at === 'number' && at >= t0 - 120_000 ? p : null;
}

/** Every screen shows the film as the run has it so far, read-only (a visit: projectStorage.ts isVisit, and the
 *  banner says why), as Paperwing's Auto Produce fills the screens in as it works; before the run has made anything,
 *  the film as it was, read-only. Each new checkpoint takes the place of the last. */
function showProgress(f: Followed, mode: AutoPipelineMode, project: StoryProject) {
  if (!replaceOnScreen || f.kind !== 'produce' || f.run.status === 'completed') return;
  const mine = madeByThisRun(f, mode);
  const marker = mine ? `run:${f.run.execution}:${f.status?.progress?.saved ?? ''}` : `run:${f.run.execution}:film`;
  replaceOnScreen(f.projectId, (cur) => {
    const s = (cur as StoryvidProject).storyvidStorage;
    if (s?.running && s.runShown === marker) return cur;
    if (!s?.running) f.home = cur as StoryvidProject;
    const home = f.home ?? (project as StoryvidProject);
    const hs = home.storyvidStorage;
    if (!hs) return cur;
    const next = {
      ...(mine ?? home),
      id: cur.id,
      storyvidFolder: home.storyvidFolder,
      archiveRef: home.archiveRef,
      storyvidStorage: { ...hs, readOnly: true, canSave: false, draft: false, hasDraft: false, running: true, runShown: marker },
    } as StoryvidProject;
    adoptProject(next);
    f.shown = true;
    return next;
  });
}

/** The steps as the run has them so far: done by what its checkpoint holds, the first one not done running, with how
 *  much the run has spent and its log's last line. */
function progressState(f: Followed, mode: AutoPipelineMode, project: StoryProject): AutoPipelineRunState {
  const st = f.status;
  const checkpoint = madeByThisRun(f, mode);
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
      showProgress(f, o.mode, o.project);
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
    if (f.shown) void putBack(f, o);
    emit();
    return null;
  }

  const conclusion = f.run.conclusion;
  const latest = f.status?.latest ?? f.fromVersion;
  let project = o.project;
  if (latest > f.fromVersion || f.shown) {
    // the version the run saved; or, after a run that saved none, the film as it is (its progress was on screen)
    try {
      const loaded = await loadVersion(f.key, null, f.projectId);
      put(f, o, loaded);
      project = loaded;
      if (latest > f.fromVersion) f.version = latest;
    } catch (e) {
      f.error =
        latest > f.fromVersion
          ? `The run saved version ${latest}, but it could not be opened here (${message(e)}): reload the page.`
          : `The film could not be opened again here (${message(e)}): reload the page.`;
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

/** Put a loaded version on screen in place of the run's progress (read-only, so past the guard), or as an update. */
function put(f: Followed, o: FollowOptions, loaded: StoryProject) {
  if (replaceOnScreen && f.shown) replaceOnScreen(f.projectId, () => loaded);
  else o.updateProject(() => loaded);
}

/** No longer following (the page left the film): the film as it is goes back on screen. */
async function putBack(f: Followed, o: FollowOptions) {
  try {
    put(f, o, await loadVersion(f.key, null, f.projectId));
  } catch {
    if (f.home) {
      const home = f.home;
      adoptProject(home);
      put(f, o, home);
    }
  }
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
