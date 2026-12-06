// The versions page: between the Library (Paperwing's gallery) and a story's pipeline, and behind the Storage panel's
// Versions button. Every change made on this site is saved as the film's next version (projectStorage.ts), and every
// pipeline run adds versions too (docs/STORAGE.md); this page lists them, newest first, and opens one:
//   Open latest version   the film as it is now, to keep working on.
//   an older version      opens read-only; the banner over the pipeline (VersionBanner) offers "Continue from this
//                         version", which makes it the film's next version (POST /api/projects/<key>/restore).
//   experiments           runs that tried a change, started from this film: open read-only, or Promote one into the
//                         film (POST /api/projects/exp~<name>/promote), after asking.
// Saves from one sitting in the studio (one browser session) are shown together, under the newest of them.
//
// App.tsx is patched in plugin.ts to render this page and the banner, and to call useStoryvidNav.
import {
  ArrowLeft,
  ArrowRight,
  ChevronDown,
  ChevronRight,
  ExternalLink,
  Film,
  FlaskConical,
  Loader2,
  RotateCcw,
} from 'lucide-react';
import { useEffect, useMemo, useRef, useState } from 'react';
import type { StageId, StoryProject } from '../upstream/src/types/studio';
import { hashKey, setHashKey, VERSIONS_EVENT } from './nav';
import { adoptProject, settle, useSaveState, type StoryvidProject } from './projectStorage';

interface VersionRow {
  version: number;
  saved?: string;
  by?: string;
  what?: string;
  usd?: string;
  beats?: number;
  clips?: number;
  label?: string;
  session?: string;
  link?: string;
  verdict?: string;
  note?: string;
  restoredFrom?: string;
}

interface Experiment extends VersionRow {
  key: string;
  film: string;
  versions: number;
}

interface VersionsAnswer {
  key: string;
  area: string;
  film: string;
  latest: number;
  versions: VersionRow[];
  experiments: Experiment[];
}

async function api<T>(path: string, body?: unknown): Promise<T> {
  const r = await fetch(path, {
    method: body === undefined ? 'GET' : 'POST',
    credentials: 'same-origin',
    headers: body === undefined ? { Accept: 'application/json' } : { Accept: 'application/json', 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  let b: Record<string, unknown> = {};
  try {
    b = await r.json();
  } catch {
    b = {};
  }
  if (!r.ok) throw new Error(String(b.error || `The studio answered ${r.status}.`));
  return b as T;
}

/** One version of a film as Paperwing's screens show it, under the Library's id for the story. */
export async function loadVersion(key: string, version: number | null, id: string): Promise<StoryvidProject> {
  const q = new URLSearchParams({ key });
  if (version) q.set('version', String(version));
  const { project } = await api<{ project: StoryvidProject }>(`/api/ui/project?${q}`);
  project.id = id; // the Library renames a duplicate id; the save puts the film's own back (projectId)
  adoptProject(project);
  return project;
}

function when(iso?: string): string {
  if (!iso) return '';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return '';
  return d.toLocaleString([], { month: 'short', day: 'numeric', year: 'numeric', hour: '2-digit', minute: '2-digit' });
}

function money(usd?: string | number): string {
  const n = Number(usd || 0);
  return n > 0 ? `$${n.toFixed(2)}` : '$0';
}

function who(by?: string): string {
  if (!by) return '';
  if (by === 'studio') return 'Saved in the studio';
  if (by === 'workflow' || by.startsWith('github')) return 'Pipeline run';
  return by.charAt(0).toUpperCase() + by.slice(1);
}

/** Under a version's title: what changed (a named version's title is its name, so who saved it goes first). */
function detail(r: VersionRow): string {
  const what = r.what && !r.what.startsWith('named: ') ? r.what : '';
  if (!r.label) return what;
  return [who(r.by), what].filter(Boolean).join(': ');
}

/** Newest first; consecutive saves of one studio session go together, and a named version heads a group of its own. */
function group(rows: VersionRow[]): VersionRow[][] {
  const out: VersionRow[][] = [];
  for (const r of rows) {
    const g = out[out.length - 1];
    const head = g?.[0];
    if (g && head && r.session && head.session === r.session && !r.label) g.push(r);
    else out.push([r]);
  }
  return out;
}

const VERDICT: Record<string, { text: string; cls: string }> = {
  pass: { text: 'Passed', cls: 'border-[#2B7A4B]/30 bg-[#2B7A4B]/10 text-[#2B7A4B]' },
  fail: { text: 'Failed', cls: 'border-[#D63A2A]/30 bg-[#D63A2A]/10 text-[#D63A2A]' },
  unsure: { text: 'Unsure', cls: 'border-[#57534E]/30 bg-[#F2F0EB] text-[#57534E]' },
};

const DARK =
  'inline-flex items-center gap-1.5 rounded-lg bg-[#18181B] px-3.5 py-1.5 text-xs font-medium text-white transition-colors hover:bg-[#D63A2A] whitespace-nowrap shrink-0 cursor-pointer disabled:opacity-50 disabled:cursor-wait';
const LIGHT =
  'inline-flex items-center gap-1.5 rounded-lg border border-[#E4E1DA] bg-white px-3 py-1.5 text-xs font-medium text-[#18181B] transition-colors hover:bg-[#F2F0EB] whitespace-nowrap shrink-0 cursor-pointer disabled:opacity-50 disabled:cursor-wait';

function progress(p: StoryProject): string {
  const keyframes = p.scenes.filter((s) => Boolean(s.keyframeImage)).length;
  const videos = p.scenes.filter((s) => Boolean(s.videoClipUrl)).length;
  const voices = p.scenes.filter((s) => Boolean(s.narrationAudio)).length;
  const lang = p.language === 'zh' ? '中文' : 'English';
  return `${lang} · ${p.scenes.length} scenes · ${keyframes}/${p.scenes.length} art · ${videos} AI clips · ${voices} voiceovers`;
}

function cover(p: StoryProject): string | undefined {
  return p.coverImage || p.scenes.find((s) => s.keyframeImage)?.keyframeImage || p.referenceSheetImage || undefined;
}

interface PageProps {
  project: StoryProject;
  onBack: () => void;
  onOpen: (project: StoryProject, stage?: StageId) => void;
}

export function VersionsPage({ project, onBack, onOpen }: PageProps) {
  const p = project as StoryvidProject;
  const s = p.storyvidStorage;
  const live = useSaveState(p.id);
  const key = live?.key ?? s?.key ?? null;
  const filmKey = key?.startsWith('exp~') ? null : key; // an experiment on screen: its film's versions are not known here
  const [data, setData] = useState<VersionsAnswer | null>(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState<string>('');
  const [open, setOpen] = useState<Record<number, boolean>>({});
  const [tick, setTick] = useState(0);

  useEffect(() => {
    if (!filmKey) return;
    let gone = false;
    setError('');
    api<VersionsAnswer>(`/api/ui/versions?key=${encodeURIComponent(filmKey)}`)
      .then((d) => !gone && setData(d))
      .catch((e) => !gone && setError(e instanceof Error ? e.message : String(e)));
    return () => {
      gone = true;
    };
  }, [filmKey, tick, live?.version]);

  useEffect(() => {
    if (filmKey) setHashKey(filmKey);
  }, [filmKey]);

  const groups = useMemo(() => group(data?.versions ?? []), [data]);

  const act = async (what: string, fn: () => Promise<void>) => {
    setBusy(what);
    setError('');
    try {
      await fn();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy('');
    }
  };

  const openVersion = (version: number | null, stage?: StageId, fromKey?: string) =>
    act(`open-${fromKey ?? ''}${version ?? 'latest'}`, async () => {
      const k = fromKey ?? filmKey;
      const onScreen = s && s.key === k && !s.readOnly && (live?.version ?? s.version) >= (data?.latest ?? 0);
      if (!k || (version === null && onScreen)) {
        onOpen(project, stage); // the latest is already on screen, with any change not yet saved
        return;
      }
      await settle(p.id); // a change still being saved goes into the version it was made on
      onOpen(await loadVersion(k, version, p.id), stage);
    });

  const promote = (e: Experiment) =>
    act(`promote-${e.key}`, async () => {
      const ok = window.confirm(
        `Make experiment “${e.film}” (version ${e.version}) the next version of ${data?.film}?\n\n` +
          'The film keeps every version it has; this adds one on top.'
      );
      if (!ok) return;
      await settle(p.id);
      await api(`/api/projects/${encodeURIComponent(e.key)}/promote`, {});
      onOpen(await loadVersion(filmKey!, null, p.id));
    });

  const latest = data?.latest ?? s?.latest ?? 0;
  const img = cover(project);

  return (
    <main className="mx-auto max-w-[1440px] px-6 py-10 lg:px-8 lg:py-14">
      <button
        type="button"
        onClick={onBack}
        className="mb-8 inline-flex items-center gap-1.5 text-xs font-medium text-[#57534E] hover:text-[#18181B] cursor-pointer"
      >
        <ArrowLeft className="h-3.5 w-3.5" />
        All stories
      </button>

      {/* Split-screen intro, as the gallery's */}
      <section className="grid grid-cols-1 gap-10 lg:grid-cols-12 lg:items-stretch pb-12 border-b border-[#E4E1DA]">
        <div className="lg:col-span-7 flex flex-col justify-between gap-6">
          <div className="space-y-4">
            <p className="text-xs font-medium tracking-wide text-[#57534E] tabular-nums">{progress(project)}</p>
            <div className="flex items-baseline gap-3 flex-wrap">
              <h1
                className="font-display text-4xl font-semibold tracking-tight text-[#18181B] sm:text-5xl leading-[1.12]"
                style={{ textWrap: 'balance' }}
              >
                {project.nativeTitle}
              </h1>
              {project.nativeTitle !== project.title && <span className="text-lg text-[#57534E]">{project.title}</span>}
            </div>
            <p className="max-w-xl text-[15px] leading-relaxed text-[#57534E] line-clamp-3">{project.sourceText}</p>
            <p className="font-mono text-xs text-[#57534E]">
              Cloud Storage / Paperwing / {filmKey ? `films / ${data?.film ?? filmKey}` : `films / ${s?.film ?? project.slug}`}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-4 pt-2">
            <button
              type="button"
              disabled={Boolean(busy)}
              onClick={() => void openVersion(null)}
              className="inline-flex items-center gap-2 rounded-lg bg-[#D63A2A] px-5 py-2.5 text-sm font-medium text-white transition-colors duration-150 hover:bg-[#B92E20] whitespace-nowrap shrink-0 cursor-pointer disabled:opacity-60 disabled:cursor-wait"
            >
              {busy === 'open-latest' ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
              {filmKey ? `Open Latest Version${latest ? ` (${latest})` : ''}` : 'Open Pipeline'}
              <ArrowRight className="h-4 w-4" />
            </button>
            <button
              type="button"
              disabled={Boolean(busy)}
              onClick={() => void openVersion(null, 'screening')}
              className="inline-flex items-center gap-2 rounded-lg border border-[#E4E1DA] bg-white px-5 py-2.5 text-sm font-medium text-[#18181B] transition-colors duration-150 hover:border-[#18181B]/30 hover:bg-[#F2F0EB] whitespace-nowrap shrink-0 cursor-pointer"
            >
              <Film className="h-4 w-4" />
              Preview
            </button>
          </div>
        </div>

        <div className="lg:col-span-5">
          <div className="h-full overflow-hidden rounded-2xl border border-[#E4E1DA] bg-white">
            {img ? (
              <img
                src={img}
                alt={`${project.title} tissue-paper collage artwork`}
                referrerPolicy="no-referrer"
                className="h-full min-h-[220px] max-h-[360px] w-full object-cover"
              />
            ) : (
              <div className="flex h-full min-h-[220px] items-center justify-center bg-[#F2F0EB] font-display text-lg text-[#57534E]">
                {project.nativeTitle}
              </div>
            )}
          </div>
        </div>
      </section>

      {error && (
        <p className="mt-6 rounded-lg border border-[#D63A2A]/30 bg-[#D63A2A]/5 px-4 py-2.5 text-sm text-[#D63A2A]">{error}</p>
      )}

      {/* Versions */}
      <section className="pt-10">
        <div className="flex flex-col gap-1 pb-6 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <h2 className="font-display text-2xl font-semibold tracking-tight text-[#18181B]">Versions</h2>
            <p className="text-sm text-[#57534E]">
              Every change and every pipeline run is kept as a version. Older versions open read-only; continue from one to
              make it the latest.
            </p>
          </div>
          <span className="font-mono text-xs text-[#57534E] tabular-nums">
            {filmKey ? (data ? `${data.versions.length} version${data.versions.length === 1 ? '' : 's'}` : '') : 'not saved yet'}
          </span>
        </div>

        {!filmKey ? (
          <div className="rounded-2xl border border-dashed border-[#E4E1DA] bg-white px-6 py-10 text-center">
            <p className="font-display text-lg text-[#18181B]">No versions yet</p>
            <p className="mt-1 text-sm text-[#57534E]">
              {key?.startsWith('exp~')
                ? 'An experiment is on screen. Open the story from the Library to see its film’s versions.'
                : 'This story is as Paperwing ships it. Your first change saves version 1 in Google Cloud.'}
            </p>
          </div>
        ) : !data ? (
          <div className="flex items-center gap-2 py-10 text-sm text-[#57534E]">
            {!error && <Loader2 className="h-4 w-4 animate-spin" />}
            {error ? (
              <button type="button" className={LIGHT} onClick={() => setTick((t) => t + 1)}>
                Try again
              </button>
            ) : (
              'Loading versions…'
            )}
          </div>
        ) : (
          <div className="overflow-hidden rounded-2xl border border-[#E4E1DA] bg-white divide-y divide-[#E4E1DA]">
            {groups.map((g, gi) => {
              const head = g[0];
              const isLatest = head.version === data.latest;
              const expanded = open[head.version];
              const span = g.length > 1 ? `v${g[g.length - 1].version}–${head.version}` : '';
              return (
                <div key={head.version}>
                  <article className={`flex flex-col gap-3 px-5 py-4 sm:flex-row sm:items-center ${gi === 0 ? 'bg-[#FAFAF8]' : ''}`}>
                    <div className="flex w-14 shrink-0 flex-col items-start">
                      <span className="font-mono text-lg font-semibold tabular-nums text-[#18181B]">{head.version}</span>
                      {isLatest && <span className="font-mono text-[10px] font-medium uppercase tracking-wide text-[#D63A2A]">Latest</span>}
                    </div>
                    <div className="min-w-0 flex-1 space-y-1">
                      <div className="flex flex-wrap items-baseline gap-x-3 gap-y-0.5">
                        <h3 className="font-sans text-sm font-semibold text-[#18181B]">
                          {head.label || who(head.by) || 'Saved'}
                        </h3>
                        <span className="text-xs text-[#57534E] tabular-nums">{when(head.saved)}</span>
                      </div>
                      <p className="truncate text-[13px] text-[#57534E]" title={head.what}>
                        {head.restoredFrom ? `continued from ${head.restoredFrom}` : detail(head)}
                      </p>
                      <p className="font-mono text-[11px] text-[#57534E] tabular-nums">
                        {head.beats ?? 0} scenes · {head.clips ?? 0}/{head.beats ?? 0} clips · {money(head.usd)} spent so far
                        {head.link && (
                          <>
                            {' · '}
                            <a href={head.link} target="_blank" rel="noreferrer" className="inline-flex items-center gap-0.5 underline hover:text-[#18181B]">
                              run log <ExternalLink className="h-3 w-3" />
                            </a>
                          </>
                        )}
                      </p>
                      {g.length > 1 && (
                        <button
                          type="button"
                          onClick={() => setOpen((o) => ({ ...o, [head.version]: !expanded }))}
                          className="inline-flex items-center gap-1 text-[11px] font-medium text-[#57534E] hover:text-[#18181B] cursor-pointer"
                        >
                          {expanded ? <ChevronDown className="h-3 w-3" /> : <ChevronRight className="h-3 w-3" />}
                          {g.length} saves in this sitting ({span})
                        </button>
                      )}
                    </div>
                    <div className="flex shrink-0 items-center gap-2">
                      <button
                        type="button"
                        disabled={Boolean(busy)}
                        onClick={() => void openVersion(isLatest ? null : head.version)}
                        className={isLatest ? DARK : LIGHT}
                      >
                        {busy === `open-${isLatest ? 'latest' : head.version}` && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                        {isLatest ? 'Open' : 'Open read-only'}
                        <ArrowRight className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </article>
                  {expanded && (
                    <ul className="border-t border-dashed border-[#E4E1DA] bg-[#FAFAF8] px-5 py-2">
                      {g.slice(1).map((r) => (
                        <li key={r.version} className="flex items-center gap-3 py-1.5">
                          <span className="w-14 shrink-0 font-mono text-xs tabular-nums text-[#57534E]">{r.version}</span>
                          <span className="w-36 shrink-0 text-xs tabular-nums text-[#57534E]">{when(r.saved)}</span>
                          <span className="min-w-0 flex-1 truncate text-xs text-[#18181B]" title={r.what}>
                            {r.what}
                          </span>
                          <button
                            type="button"
                            disabled={Boolean(busy)}
                            onClick={() => void openVersion(r.version)}
                            className="text-[11px] font-medium text-[#57534E] underline hover:text-[#18181B] cursor-pointer"
                          >
                            Open read-only
                          </button>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </section>

      {/* Experiments started from this film */}
      {data && data.experiments.length > 0 && (
        <section className="mt-14 pt-10 border-t border-[#E4E1DA]">
          <div className="flex flex-col gap-1 pb-6 sm:flex-row sm:items-end sm:justify-between">
            <div>
              <h2 className="font-display text-2xl font-semibold tracking-tight text-[#18181B]">Experiments</h2>
              <p className="text-sm text-[#57534E]">
                Runs that tried a change to prompts, settings or code, started from this film. Promote one to make it the
                film’s next version.
              </p>
            </div>
            <span className="font-mono text-xs text-[#57534E] tabular-nums">{data.experiments.length} tried</span>
          </div>
          <div className="grid grid-cols-1 gap-6 md:grid-cols-2 lg:grid-cols-3">
            {data.experiments.map((e) => {
              const v = e.verdict ? VERDICT[e.verdict] : undefined;
              return (
                <article key={e.key} className="flex flex-col justify-between rounded-2xl border border-[#E4E1DA] bg-white p-5 space-y-4">
                  <div className="space-y-1.5">
                    <div className="flex items-center justify-between gap-3">
                      <span className="inline-flex items-center gap-1.5 font-mono text-xs text-[#57534E]">
                        <FlaskConical className="h-3.5 w-3.5" />
                        {e.versions} version{e.versions === 1 ? '' : 's'}
                      </span>
                      {v ? (
                        <span className={`rounded-full border px-2 py-0.5 text-[11px] font-medium ${v.cls}`}>{v.text}</span>
                      ) : (
                        <span className="text-[11px] text-[#57534E]">No verdict yet</span>
                      )}
                    </div>
                    <h3 className="font-display text-lg font-semibold text-[#18181B] break-all">{e.film}</h3>
                    {e.note && <p className="text-sm text-[#18181B] line-clamp-3">{e.note}</p>}
                    <p className="text-xs text-[#57534E] line-clamp-2" title={e.what}>
                      {when(e.saved)} · {e.what}
                    </p>
                    <p className="font-mono text-[11px] text-[#57534E] tabular-nums">
                      {e.clips ?? 0}/{e.beats ?? 0} clips · {money(e.usd)} spent
                    </p>
                  </div>
                  <div className="flex items-center justify-end gap-2 pt-2 border-t border-[#E4E1DA]">
                    <button type="button" disabled={Boolean(busy)} onClick={() => void openVersion(null, undefined, e.key)} className={LIGHT}>
                      {busy === `open-${e.key}latest` && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                      Open read-only
                    </button>
                    <button
                      type="button"
                      disabled={Boolean(busy) || !s?.canEdit}
                      title={s?.canEdit ? undefined : 'Sign in with the studio password to promote'}
                      onClick={() => void promote(e)}
                      className={DARK}
                    >
                      {busy === `promote-${e.key}` && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                      Promote
                    </button>
                  </div>
                </article>
              );
            })}
          </div>
        </section>
      )}
    </main>
  );
}

interface BannerProps {
  project: StoryProject;
  onReplace: (project: StoryProject) => void;
  onShowVersions: () => void;
}

/** Over the pipeline when what is on screen cannot be saved: an older version, an experiment, or a viewer's visit. */
export function VersionBanner({ project, onReplace, onShowVersions }: BannerProps) {
  const p = project as StoryvidProject;
  const s = p.storyvidStorage;
  const live = useSaveState(p.id);
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');
  const [password, setPassword] = useState('');
  const [signing, setSigning] = useState(false);
  if (!s) return null;

  const experiment = Boolean(s.key?.startsWith('exp~'));
  const older = !experiment && s.version < s.latest;
  const viewer = !experiment && !older && s.readOnly;
  const conflict = live?.status === 'conflict';
  if (!experiment && !older && !viewer && !conflict) return null;

  const run = async (what: string, fn: () => Promise<void>) => {
    setBusy(what);
    setError('');
    try {
      await fn();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy('');
    }
  };

  const film = s.key ? s.key.replace(/^exp~/, '') : '';
  const openLatest = () =>
    run('latest', async () => {
      if (experiment) {
        onShowVersions();
        return;
      }
      onReplace(await loadVersion(s.key!, null, p.id));
    });
  const continueFrom = () =>
    run('continue', async () => {
      await api(`/api/projects/${encodeURIComponent(s.key!)}/restore`, { version: s.version });
      onReplace(await loadVersion(s.key!, null, p.id));
    });

  let title: string;
  let text: string;
  if (conflict) {
    title = 'This film changed elsewhere';
    text = `${live?.error || 'Someone saved a newer version meanwhile.'} Your latest changes here were not saved. Open the latest version to keep working.`;
  } else if (experiment) {
    title = `Experiment ${film}, version ${s.version}`;
    text = 'Read-only: an experiment is not changed here. Promote it on the versions page to make it the film’s next version.';
  } else if (older) {
    title = `Version ${s.version} of ${s.latest}`;
    text = 'Read-only: changes made here are not saved. Continue from this version to make it the latest and keep working on it.';
  } else {
    title = 'View only';
    text = 'Sign in with the studio password to make changes; they are saved to Google Cloud as new versions.';
  }

  return (
    <div className="mb-8 flex flex-col gap-3 rounded-xl border border-[#18181B]/20 bg-[#F2F0EB] px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
      <div className="min-w-0 space-y-0.5">
        <p className="font-display text-base font-semibold text-[#18181B]">{title}</p>
        <p className="text-[13px] text-[#57534E]">{text}</p>
        {error && <p className="text-[13px] text-[#D63A2A]">{error}</p>}
      </div>
      <div className="flex shrink-0 flex-wrap items-center gap-2">
        {older && s.canEdit && (
          <button type="button" disabled={Boolean(busy)} onClick={() => void continueFrom()} className={DARK}>
            {busy === 'continue' ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <RotateCcw className="h-3.5 w-3.5" />}
            Continue from version {s.version}
          </button>
        )}
        {(older || conflict || experiment) && (
          <button type="button" disabled={Boolean(busy)} onClick={() => void openLatest()} className={LIGHT}>
            {busy === 'latest' && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
            {experiment ? 'Versions' : 'Open latest'}
          </button>
        )}
        {viewer &&
          (signing ? (
            <form
              className="flex items-center gap-2"
              onSubmit={(e) => {
                e.preventDefault();
                void run('signin', async () => {
                  await api('/api/login', { password });
                  window.location.reload();
                });
              }}
            >
              <input
                type="password"
                autoComplete="current-password"
                placeholder="Studio password"
                value={password}
                autoFocus
                onChange={(e) => setPassword(e.target.value)}
                className="w-44 rounded-lg border border-[#E4E1DA] bg-white px-2.5 py-1.5 text-xs focus:border-[#18181B] focus:outline-none"
              />
              <button type="submit" disabled={Boolean(busy) || !password} className={DARK}>
                {busy === 'signin' && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                Sign in
              </button>
            </form>
          ) : (
            <button type="button" onClick={() => setSigning(true)} className={DARK}>
              Sign in to edit
            </button>
          ))}
      </div>
    </div>
  );
}

/** Opens the versions page from the Storage panel's button (an event, nav.ts) and from the address (#versions=<key>). */
export function useStoryvidNav(projects: StoryProject[], show: (projectId: string) => void) {
  const showRef = useRef(show);
  showRef.current = show;
  useEffect(() => {
    const onEvent = (e: Event) => showRef.current((e as CustomEvent<string>).detail);
    window.addEventListener(VERSIONS_EVENT, onEvent);
    return () => window.removeEventListener(VERSIONS_EVENT, onEvent);
  }, []);
  const first = useRef(true);
  useEffect(() => {
    if (!first.current) return;
    first.current = false;
    const k = hashKey();
    if (!k) return;
    const hit = (projects as StoryvidProject[]).find((x) => x.storyvidStorage?.key === k || x.id === k);
    if (hit) showRef.current(hit.id);
    else setHashKey(null);
  }, [projects]);
}

export { setHashKey };
