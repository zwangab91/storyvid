// The versions page: between the Library (Paperwing's gallery) and a story's pipeline, and behind the Google Cloud
// panel's Versions button. A film's versions are the ones someone meant to keep: Save Version in the panel, a pipeline
// run's end, a promotion (docs/STORAGE.md). Changes not saved yet are the film's draft (projectStorage.ts), shown at the
// top. The page lists them newest first and opens one:
//   Continue editing /    the film's draft, or its latest version, to keep working on.
//   Open latest version
//   a saved version       opens read-only; the banner over the pipeline (VersionBanner) offers "Continue from this
//                         version", which starts a draft from it (POST /api/ui/continue); Save Version then makes it
//                         the newest.
//   experiments           runs that tried a change, started from this film: open read-only, or Promote one into the
//                         film (POST /api/projects/exp~<name>/promote), after asking.
//
// App.tsx is patched in plugin.ts to render this page and the banner, and to call useStoryvidNav.
import { ArrowLeft, ArrowRight, ExternalLink, Film, FlaskConical, Loader2, PencilLine, RotateCcw, Save, Trash2 } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import type { StageId, StoryProject } from '../upstream/src/types/studio';
import { hashKey, setHashKey, VERSIONS_EVENT } from './nav';
import {
  adoptProject,
  continueFrom,
  discardDraft,
  saveVersion,
  settle,
  useSaveState,
  type StoryvidProject,
} from './projectStorage';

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

interface DraftRow {
  base: number;
  saved?: string;
  what?: string;
  session?: string;
  restoredFrom?: number | string;
  stale?: boolean;
}

interface VersionsAnswer {
  key: string;
  area: string;
  film: string;
  latest: number;
  versions: VersionRow[];
  experiments: Experiment[];
  draft: DraftRow | null;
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
  if (r.restoredFrom && !r.what) return `continued from ${r.restoredFrom}`;
  if (!r.label) return r.what || '';
  return [who(r.by), r.what].filter(Boolean).join(': ');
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
  onReplace: (project: StoryProject) => void; // a new copy of the story, staying on this page
}

export function VersionsPage({ project, onBack, onOpen, onReplace }: PageProps) {
  const p = project as StoryvidProject;
  const s = p.storyvidStorage;
  const live = useSaveState(p.id);
  const key = live?.key ?? s?.key ?? null;
  const filmKey = key?.startsWith('exp~') ? null : key; // an experiment on screen: its film's versions are not known here
  const [data, setData] = useState<VersionsAnswer | null>(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState<string>('');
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
  }, [filmKey, tick, live?.version, live?.draft]);

  useEffect(() => {
    if (filmKey) setHashKey(filmKey);
  }, [filmKey]);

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
      const onScreen = s && s.key === k && !s.readOnly && !live?.stale;
      if (!k || (version === null && onScreen)) {
        onOpen(project, stage); // what is edited is already on screen, with any change on its way
        return;
      }
      await settle(p.id); // a change still on its way is kept in the draft first
      onOpen(await loadVersion(k, version, p.id), stage);
    });

  // Save Version and Discard act on the film's draft: load it first unless it is what is on screen.
  const withDraft = async () => {
    if (!(s?.key === filmKey && live?.draft && !s?.readOnly)) await loadVersion(filmKey!, null, p.id);
    else await settle(p.id);
  };
  const refresh = async () => {
    onReplace(await loadVersion(filmKey!, null, p.id));
    setTick((t) => t + 1);
  };

  const discard = () =>
    act('discard', async () => {
      const ok = window.confirm(
        `Discard the unsaved changes to ${data?.film}?\n\nThe film stays as its latest saved version, ${data?.latest}.`
      );
      if (!ok) return;
      await withDraft();
      await discardDraft(p.id);
      await refresh();
    });

  const saveDraft = () =>
    act('save', async () => {
      await withDraft();
      let r = await saveVersion(p.id, '');
      if (r.stale) {
        const yes = window.confirm(
          `These changes started from version ${r.stale.base}, and version ${r.stale.latest} was saved since.\n\n` +
            `Save them anyway? They become the newest version; version ${r.stale.latest} stays in the history.`
        );
        if (!yes) return;
        r = await saveVersion(p.id, '', true);
      }
      if (!r.ok) throw new Error(r.error || 'Not saved.');
      await refresh();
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
              {data?.draft ? 'Continue Editing' : filmKey ? `Open Latest Version${latest ? ` (${latest})` : ''}` : 'Open Pipeline'}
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
              A version is kept when you press Save Version and when a pipeline run finishes. Saved versions open read-only;
              continue from one to keep working on it.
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
                : 'This story is as Paperwing ships it. Your first change keeps it in Google Cloud, as version 1 with your change as its draft.'}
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
            {data.draft && (
              <article className="flex flex-col gap-3 bg-[#FFFBEB] px-5 py-4 sm:flex-row sm:items-center">
                <div className="flex w-14 shrink-0 flex-col items-start">
                  <PencilLine className="h-5 w-5 text-[#B45309]" />
                  <span className="font-mono text-[10px] font-medium uppercase tracking-wide text-[#B45309]">Draft</span>
                </div>
                <div className="min-w-0 flex-1 space-y-1">
                  <div className="flex flex-wrap items-baseline gap-x-3 gap-y-0.5">
                    <h3 className="font-sans text-sm font-semibold text-[#18181B]">Unsaved changes</h3>
                    <span className="text-xs text-[#57534E] tabular-nums">{when(data.draft.saved)}</span>
                  </div>
                  <p className="truncate text-[13px] text-[#57534E]" title={data.draft.what}>
                    {data.draft.what}
                  </p>
                  <p className="font-mono text-[11px] text-[#57534E] tabular-nums">
                    on version {data.draft.base}
                    {data.draft.stale && (
                      <span className="text-[#B45309]"> · version {data.latest} was saved since</span>
                    )}
                    {' · '}kept automatically, not a version until you save it
                  </p>
                </div>
                <div className="flex shrink-0 flex-wrap items-center gap-2">
                  {s?.canEdit && (
                    <>
                      <button type="button" disabled={Boolean(busy)} onClick={() => void discard()} className={LIGHT}>
                        {busy === 'discard' ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Trash2 className="h-3.5 w-3.5" />}
                        Discard
                      </button>
                      <button type="button" disabled={Boolean(busy)} onClick={() => void saveDraft()} className={LIGHT}>
                        {busy === 'save' ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Save className="h-3.5 w-3.5" />}
                        Save Version
                      </button>
                    </>
                  )}
                  <button type="button" disabled={Boolean(busy)} onClick={() => void openVersion(null)} className={DARK}>
                    {busy === 'open-latest' && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                    Continue Editing
                    <ArrowRight className="h-3.5 w-3.5" />
                  </button>
                </div>
              </article>
            )}
            {data.versions.map((r, i) => {
              const isLatest = r.version === data.latest;
              const editable = isLatest && !data.draft;
              return (
                <article
                  key={r.version}
                  className={`flex flex-col gap-3 px-5 py-4 sm:flex-row sm:items-center ${i === 0 && !data.draft ? 'bg-[#FAFAF8]' : ''}`}
                >
                  <div className="flex w-14 shrink-0 flex-col items-start">
                    <span className="font-mono text-lg font-semibold tabular-nums text-[#18181B]">{r.version}</span>
                    {isLatest && <span className="font-mono text-[10px] font-medium uppercase tracking-wide text-[#D63A2A]">Latest</span>}
                  </div>
                  <div className="min-w-0 flex-1 space-y-1">
                    <div className="flex flex-wrap items-baseline gap-x-3 gap-y-0.5">
                      <h3 className="font-sans text-sm font-semibold text-[#18181B]">{r.label || who(r.by) || 'Saved'}</h3>
                      <span className="text-xs text-[#57534E] tabular-nums">{when(r.saved)}</span>
                    </div>
                    <p className="truncate text-[13px] text-[#57534E]" title={r.what}>
                      {detail(r)}
                    </p>
                    <p className="font-mono text-[11px] text-[#57534E] tabular-nums">
                      {r.beats ?? 0} scenes · {r.clips ?? 0}/{r.beats ?? 0} clips · {money(r.usd)} spent so far
                      {r.link && (
                        <>
                          {' · '}
                          <a href={r.link} target="_blank" rel="noreferrer" className="inline-flex items-center gap-0.5 underline hover:text-[#18181B]">
                            run log <ExternalLink className="h-3 w-3" />
                          </a>
                        </>
                      )}
                    </p>
                  </div>
                  <div className="flex shrink-0 items-center gap-2">
                    <button
                      type="button"
                      disabled={Boolean(busy)}
                      onClick={() => void openVersion(editable ? null : r.version)}
                      className={editable ? DARK : LIGHT}
                    >
                      {busy === `open-${editable ? 'latest' : r.version}` && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                      {editable ? 'Open' : 'Open read-only'}
                      <ArrowRight className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </article>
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

/** Over the pipeline when what is on screen is not simply the film to edit: a saved version (read-only), a draft that
 *  a newer version overtook, a draft another window changed, an experiment, or a viewer's visit. */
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
  const conflict = live?.status === 'conflict';
  const stale = !experiment && Boolean(live?.draft ?? s.draft) && Boolean(live?.stale ?? s.stale);
  const older = !experiment && !s.draft && s.version < s.latest;
  const drafted = !experiment && !older && Boolean(s.hasDraft); // the latest saved version, while a draft exists
  const viewer = !experiment && !older && !drafted && s.readOnly;
  if (!experiment && !older && !drafted && !viewer && !conflict && !stale) return null;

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
  const latestNo = live?.latest ?? s.latest;
  const openLatest = () =>
    run('latest', async () => {
      if (experiment) {
        onShowVersions();
        return;
      }
      onReplace(await loadVersion(s.key!, null, p.id));
    });
  const continueOld = () =>
    run('continue', async () => {
      let r = await continueFrom(s.key!, s.version);
      if (r.needsReplace) {
        const yes = window.confirm(
          `This film has unsaved changes (${r.needsReplace}).\n\nContinuing from version ${s.version} replaces them. Continue?`
        );
        if (!yes) return;
        r = await continueFrom(s.key!, s.version, true);
      }
      onReplace(await loadVersion(s.key!, null, p.id));
    });
  const saveAnyway = () =>
    run('save', async () => {
      const yes = window.confirm(
        `Save these changes as the newest version?\n\nThey started from version ${s.base ?? s.version}; version ${latestNo} stays in the history.`
      );
      if (!yes) return;
      const r = await saveVersion(p.id, '', true);
      if (!r.ok) throw new Error(r.error || 'Not saved.');
      onReplace(await loadVersion(s.key!, null, p.id));
    });
  const discard = () =>
    run('discard', async () => {
      const yes = window.confirm(`Discard these unsaved changes? The film stays as version ${latestNo}.`);
      if (!yes) return;
      await discardDraft(p.id);
      onReplace(await loadVersion(s.key!, null, p.id));
    });

  let title: string;
  let text: string;
  if (conflict) {
    title = 'This film changed in another window';
    text = `${live?.error || ''} Your last change here was not kept. Reload to see the film as it is now.`;
  } else if (stale) {
    title = `Version ${latestNo} was saved after these changes started`;
    text = `Your unsaved changes are on version ${live?.version ?? s.base ?? s.version}; version ${latestNo} came since (a run, or another window). Save yours as the newest version, or discard them and open version ${latestNo}.`;
  } else if (experiment) {
    title = `Experiment ${film}, version ${s.version}`;
    text = 'Read-only: an experiment is not changed here. Promote it on the versions page to make it the film’s next version.';
  } else if (older) {
    title = `Version ${s.version} of ${s.latest}`;
    text = 'Read-only: a saved version stays as it was. Continue from it to keep working on it; Save Version then makes it the newest.';
  } else if (drafted) {
    title = `Version ${s.version}, as it was saved`;
    text = 'Read-only: this film has unsaved changes. Continue editing to go back to them.';
  } else {
    title = 'View only';
    text = 'Sign in with the studio password to make changes and save versions in Google Cloud.';
  }

  return (
    <div className="mb-8 flex flex-col gap-3 rounded-xl border border-[#18181B]/20 bg-[#F2F0EB] px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
      <div className="min-w-0 space-y-0.5">
        <p className="font-display text-base font-semibold text-[#18181B]">{title}</p>
        <p className="text-[13px] text-[#57534E]">{text}</p>
        {error && <p className="text-[13px] text-[#D63A2A]">{error}</p>}
      </div>
      <div className="flex shrink-0 flex-wrap items-center gap-2">
        {stale && !conflict && s.canEdit && (
          <>
            <button type="button" disabled={Boolean(busy)} onClick={() => void saveAnyway()} className={DARK}>
              {busy === 'save' ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Save className="h-3.5 w-3.5" />}
              Save mine anyway
            </button>
            <button type="button" disabled={Boolean(busy)} onClick={() => void discard()} className={LIGHT}>
              {busy === 'discard' && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
              Discard mine
            </button>
          </>
        )}
        {older && !conflict && s.canEdit && (
          <button type="button" disabled={Boolean(busy)} onClick={() => void continueOld()} className={DARK}>
            {busy === 'continue' ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <RotateCcw className="h-3.5 w-3.5" />}
            Continue from version {s.version}
          </button>
        )}
        {(older || conflict || experiment || drafted) && (
          <button
            type="button"
            disabled={Boolean(busy)}
            onClick={() => void openLatest()}
            className={drafted || conflict ? DARK : LIGHT}
          >
            {busy === 'latest' && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
            {experiment ? 'Versions' : conflict ? 'Reload' : drafted ? 'Continue editing' : 'Open latest'}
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
