// The studio as the owner uses it (docs/STUDIO.md): two screens and plain words.
//   Your films: a card per film with one line saying what it needs.
//   A film: the film itself, then each scene with "Looks good" or "Try again", and one button that makes the
//   changes (the film's manifest in GitHub Actions, Paperwing's pipeline unchanged) after showing what it costs.
// Everything else (versions, experiments, Paperwing's screens, prompts) is in the Advanced view (#/advanced).
import { ArrowLeft, Check, ChevronDown, Download, Loader2, RotateCcw } from 'lucide-react';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { ApiError, api, money, type FilmPayload, type Job, type Library, type LibraryFilm, type Plan, type Takes } from './api';
import FrameStrip from './FrameStrip';
import { sceneStatus, type SceneStatus } from './status';
import { Button, Notice, Spinner, cx } from './ui';

// ------------------------------------------------------------------------------------------------ words and colours
const SCENE_WORDS: Record<SceneStatus, { label: string; fg: string; bg: string }> = {
  waiting: { label: 'Not checked yet', fg: '#57534E', bg: '#F2F0EB' },
  approved: { label: 'Looks good', fg: '#1F5F39', bg: '#E6F2EA' },
  retake: { label: 'Will be remade', fg: '#8A4B00', bg: '#FBEBD3' },
  outdated: { label: 'Will be remade', fg: '#8A4B00', bg: '#FBEBD3' },
  missing: { label: 'Not made yet', fg: '#57534E', bg: '#F2F0EB' },
  failed: { label: "Didn't work", fg: '#8E2318', bg: '#FCEDEA' },
};

function Pill({ label, fg, bg }: { label: string; fg: string; bg: string }) {
  return (
    <span className="inline-flex items-center whitespace-nowrap rounded-full px-2.5 py-1 text-xs font-semibold" style={{ color: fg, background: bg }}>
      {label}
    </span>
  );
}

const plural = (n: number, one: string, many = one + 's') => `${n} ${n === 1 ? one : many}`;
const mmss = (s?: number) => (s ? `${Math.floor(s / 60)}:${String(Math.round(s % 60)).padStart(2, '0')}` : '');

/** One line for a film's card: what it needs now. */
export function filmLine(f: LibraryFilm): { text: string; tone: 'busy' | 'todo' | 'ok' | 'quiet' } {
  if (f.error) return { text: "Couldn't load", tone: 'todo' };
  if (f.running) return { text: 'Being made…', tone: 'busy' };
  const r = f.reviews;
  const missing = Math.max(0, (f.beats ?? 0) - (f.clips ?? 0));
  if (r?.retake) return { text: `${plural(r.retake, 'scene')} to remake`, tone: 'todo' };
  if (missing) return { text: `${plural(missing, 'scene')} not made yet`, tone: 'todo' };
  if (r?.waiting) return { text: `${plural(r.waiting, 'scene')} to check`, tone: 'todo' };
  if (f.stages && !f.stages.screening.complete) return { text: 'Changes to finish', tone: 'todo' };
  return { text: 'Ready', tone: 'ok' };
}

const TONE = { busy: '#18181B', todo: '#C26A00', ok: '#2B7A4B', quiet: '#A8A29E' };

// ------------------------------------------------------------------------------------------------------- Your films
export function SimpleLibrary({ lib }: { lib: Library }) {
  const films = lib.films.filter((f) => f.area !== 'experiments');
  return (
    <div className="mx-auto max-w-6xl px-4 pb-10 pt-8 sm:px-8">
      <h1 className="font-display text-4xl font-semibold">Your films</h1>
      <p className="mt-1 text-[15px] text-[#57534E]">Open a film to watch it, check its scenes and download it.</p>
      <div className="mt-6 grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3">
        {films.map((f) => {
          const line = filmLine(f);
          return (
            <a
              key={f.key}
              href={`#/film/${encodeURIComponent(f.key)}`}
              className="group overflow-hidden rounded-2xl border border-[#E4E1DA] bg-white text-[#18181B] no-underline transition-shadow hover:shadow-md"
            >
              <div className="aspect-video bg-[#F2F0EB]">
                {f.coverUrl && <img src={f.coverUrl} alt="" className="h-full w-full object-cover" loading="lazy" />}
              </div>
              <div className="px-5 py-4">
                <h2 className="font-display text-xl font-semibold leading-snug">{f.title}</h2>
                {f.nativeTitle && f.nativeTitle !== f.title && <p className="text-sm text-[#57534E]">{f.nativeTitle}</p>}
                <p className="mt-3 flex items-center gap-2 text-sm font-semibold" style={{ color: TONE[line.tone] }}>
                  {line.tone === 'busy' ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : line.tone === 'ok' ? (
                    <Check className="h-4 w-4" />
                  ) : (
                    <span className="h-2 w-2 rounded-full" style={{ background: TONE[line.tone] }} />
                  )}
                  {line.text}
                  {f.runtime ? <span className="ml-auto font-normal text-[#A8A29E]">{mmss(f.runtime)}</span> : null}
                </p>
              </div>
            </a>
          );
        })}
      </div>
      {!films.length && <Notice>No films yet.</Notice>}
    </div>
  );
}

// ------------------------------------------------------------------------------------------------------------ a film
export function SimpleFilm({
  filmKey,
  canEditSite,
  onSignIn,
  onChanged,
}: {
  filmKey: string;
  canEditSite: boolean;
  onSignIn: () => void;
  onChanged: () => void;
}) {
  const [film, setFilm] = useState<FilmPayload | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [plan, setPlan] = useState<Plan | null>(null);
  const [job, setJob] = useState<Job | null>(null);
  const [takes, setTakes] = useState<Takes | null>(null);
  const [toast, setToast] = useState<{ msg: string; bad?: boolean } | null>(null);
  const timer = useRef<number | undefined>(undefined);

  const flash = useCallback((msg: string, bad = false) => {
    setToast({ msg, bad });
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => setToast(null), 4500);
  }, []);

  const replan = useCallback(async () => {
    try {
      setPlan(await api.plan(filmKey, 'all'));
    } catch {
      setPlan(null);
    }
  }, [filmKey]);

  const reload = useCallback(async () => {
    try {
      const f = await api.film(filmKey);
      setFilm(f);
      setJob(f.job && f.job.status === 'running' ? f.job : null);
      setError(null);
    } catch (e) {
      setError(e instanceof ApiError && e.status === 404 ? 'There is no film by that name.' : (e as Error).message);
    }
  }, [filmKey]);

  useEffect(() => {
    reload();
    replan();
  }, [reload, replan, canEditSite]);

  // a run in progress: follow it, then show what it made
  useEffect(() => {
    if (!job?.id || job.status !== 'running') return;
    const t = window.setTimeout(async () => {
      try {
        const j = await api.job(job.id!);
        setJob(j);
        if (j.status !== 'running') {
          await reload();
          await replan();
          setTakes(null);
          onChanged();
          flash(j.status === 'done' ? 'Your changes are made.' : 'The run stopped before it finished. Press the button again to continue.', j.status !== 'done');
        }
      } catch {
        /* next tick */
      }
    }, job.pollMs ?? 10000);
    return () => window.clearTimeout(t);
  }, [job, reload, replan, onChanged, flash]);

  const loadTakes = useCallback(async () => {
    if (takes) return takes;
    try {
      const t = await api.takes(filmKey);
      setTakes(t);
      return t;
    } catch {
      return null;
    }
  }, [filmKey, takes]);

  if (error)
    return (
      <Page>
        <Back />
        <div className="mt-4">
          <Notice tone="error">{error}</Notice>
        </div>
      </Page>
    );
  if (!film)
    return (
      <Page>
        <Spinner label="Opening the film…" />
      </Page>
    );

  const canEdit = !film.readOnly;
  const main = film.derived.films.find((f) => f.main && f.format === 'mp4') ?? film.derived.films.find((f) => f.format === 'mp4') ?? film.derived.films[0];
  const filmUrl = main ? film.media[main.file] : undefined;
  const downloadUrl = main ? film.downloads[main.file] ?? filmUrl : undefined;
  const cover = film.project.scenes.find((s) => s.keyframeImage)?.keyframeImage;
  const stale = film.derived.film.state !== 'fresh';

  const act = {
    film,
    canEdit,
    takes,
    loadTakes,
    needSignIn: () => {
      flash('Sign in first.');
      onSignIn();
    },
    afterReview: (f: Partial<FilmPayload>) => {
      setFilm((old) => (old ? { ...old, ...f } : old));
      replan();
      onChanged();
    },
    afterEdit: (f: FilmPayload) => {
      setFilm(f);
      setTakes(null);
      replan();
      onChanged();
    },
    flash,
  };

  return (
    <Page>
      <Back />
      <h1 className="mt-3 font-display text-4xl font-semibold leading-tight">{film.project.title}</h1>
      {film.project.nativeTitle && film.project.nativeTitle !== film.project.title && (
        <p className="text-lg text-[#57534E]">{film.project.nativeTitle}</p>
      )}

      {/* the film */}
      <section className="mt-5">
        {filmUrl ? (
          <video
            src={filmUrl}
            controls
            playsInline
            preload="metadata"
            poster={cover ? film.media[cover] : undefined}
            className="aspect-video w-full rounded-2xl bg-black"
          />
        ) : (
          <div className="flex aspect-video w-full items-center justify-center rounded-2xl border border-dashed border-[#D6D3CD] bg-white text-[#57534E]">
            The film isn't put together yet.
          </div>
        )}
        <div className="mt-3 flex flex-wrap items-center gap-3 text-sm text-[#57534E]">
          {downloadUrl && (
            <a
              href={downloadUrl}
              className="inline-flex items-center gap-2 rounded-[10px] bg-[#18181B] px-4 py-2 font-semibold text-white no-underline hover:bg-black"
            >
              <Download className="h-4 w-4" /> Download the film
            </a>
          )}
          {film.derived.runtime ? <span>{mmss(film.derived.runtime)}</span> : null}
          {filmUrl && stale && <span>This is from before your latest changes.</span>}
        </div>
      </section>

      {/* the scenes */}
      <section className="mt-10">
        <h2 className="font-display text-2xl font-semibold">Scenes</h2>
        <p className="mt-1 text-[15px] text-[#57534E]">
          Watch each scene. Press <b>Looks good</b>, or <b>Try again</b> to have it made again.
        </p>
        <div className="mt-5 flex flex-col gap-4">
          {film.derived.scenes.map((d) => (
            <SceneCard key={d.id} sceneId={d.id} act={act} />
          ))}
        </div>
      </section>

      <ActionBar film={film} plan={plan} job={job} canEdit={canEdit} onSignIn={onSignIn} onStarted={(j) => { setJob(j); onChanged(); }} />

      {toast && (
        <div
          role="status"
          className={cx(
            'fixed bottom-24 left-1/2 z-40 -translate-x-1/2 rounded-xl px-4 py-2.5 text-sm font-semibold text-white shadow-lg',
            toast.bad ? 'bg-[#B92E20]' : 'bg-[#18181B]',
          )}
        >
          {toast.msg}
        </div>
      )}
    </Page>
  );
}

function Page({ children }: { children: React.ReactNode }) {
  return <div className="mx-auto max-w-4xl px-4 pb-40 pt-6 sm:px-8">{children}</div>;
}

function Back() {
  return (
    <a href="#/" className="inline-flex items-center gap-1.5 text-sm text-[#57534E] no-underline hover:text-[#18181B]">
      <ArrowLeft className="h-4 w-4" /> Your films
    </a>
  );
}

// ------------------------------------------------------------------------------------------------------- one scene
type Act = {
  film: FilmPayload;
  canEdit: boolean;
  takes: Takes | null;
  loadTakes: () => Promise<Takes | null>;
  needSignIn: () => void;
  afterReview: (f: Partial<FilmPayload>) => void;
  afterEdit: (f: FilmPayload) => void;
  flash: (msg: string, bad?: boolean) => void;
};

function SceneCard({ sceneId, act }: { sceneId: string; act: Act }) {
  const { film, canEdit } = act;
  const d = film.derived.scenes.find((s) => s.id === sceneId)!;
  const scene = film.project.scenes.find((s) => s.id === sceneId)!;
  const { status } = sceneStatus(film, d);
  const cur = film.review?.current[sceneId] ?? { keyframe: null, clip: null };
  const clipUrl = scene.videoClipUrl ? film.media[scene.videoClipUrl] : undefined;
  const kfUrl = scene.keyframeImage ? film.media[scene.keyframeImage] : undefined;
  const kind = clipUrl ? 'clip' : 'keyframe';
  const take = cur[kind];
  const [busy, setBusy] = useState<string | null>(null);
  const [more, setMore] = useState(false);
  const words = SCENE_WORDS[status];
  const why =
    status === 'outdated'
      ? 'The words or instructions changed, so this scene will be made again.'
      : status === 'failed'
        ? "The moving clip didn't come out last time. It will be tried again."
        : status === 'missing'
          ? "The moving clip isn't made yet. Check the picture now; the clip is made with the button below."
          : null;

  const review = async (kindNow: 'clip' | 'keyframe', value: 'approved' | 'retake' | null, label: string) => {
    if (!canEdit) return act.needSignIn();
    const t = cur[kindNow];
    if (!t) return;
    setBusy(label);
    try {
      const r = await api.review(film.key, { scene: sceneId, kind: kindNow, take: t, status: value, note: '', notes: [] });
      act.afterReview({ review: { current: r.current, reviews: r.reviews, counts: r.counts, retakes: r.retakes } });
    } catch (e) {
      act.flash((e as Error).message, true);
    } finally {
      setBusy(null);
    }
  };
  const mine = take ? film.review?.reviews[`${sceneId}|${kind}|${take}`]?.status ?? null : null;
  const kfRetake = cur.keyframe ? film.review?.reviews[`${sceneId}|keyframe|${cur.keyframe}`]?.status === 'retake' : false;

  return (
    <article className="overflow-hidden rounded-2xl border border-[#E4E1DA] bg-white">
      <div className="grid grid-cols-1 gap-0 md:grid-cols-[3fr_2fr]">
        <div className="bg-black">
          {clipUrl ? (
            <video src={clipUrl} controls playsInline preload="none" poster={kfUrl} className="aspect-video w-full" />
          ) : kfUrl ? (
            <img src={kfUrl} alt="" className="aspect-video w-full object-cover" />
          ) : (
            <div className="flex aspect-video w-full items-center justify-center text-sm text-[#A8A29E]">No picture yet</div>
          )}
        </div>
        <div className="flex flex-col gap-3 p-4">
          <div className="flex items-start justify-between gap-2">
            <span className="font-mono text-xs text-[#A8A29E]">Scene {d.index}</span>
            <Pill {...words} />
          </div>
          <p className="font-display text-lg leading-snug">{scene.narrationText}</p>
          {scene.translationText && <p className="-mt-1 text-sm text-[#57534E]">{scene.translationText}</p>}
          {why && <p className="text-sm text-[#57534E]">{why}</p>}
          {take && status !== 'outdated' && (
            <div className="mt-auto flex flex-wrap gap-2 pt-1">
              <Button
                kind={mine === 'approved' ? 'approve' : 'secondary'}
                busy={busy === 'good'}
                onClick={() => review(kind, mine === 'approved' ? null : 'approved', 'good')}
                title={mine === 'approved' ? 'Press again to undo' : undefined}
              >
                <Check className="h-4 w-4" /> Looks good
              </Button>
              <Button
                kind={mine === 'retake' || kfRetake ? 'dark' : 'secondary'}
                busy={busy === 'again'}
                onClick={() =>
                  kfRetake
                    ? review('keyframe', null, 'again')
                    : review(kind, mine === 'retake' ? null : 'retake', 'again')
                }
                title={mine === 'retake' || kfRetake ? 'Press again to undo' : undefined}
              >
                <RotateCcw className="h-4 w-4" /> {mine === 'retake' || kfRetake ? 'Will try again · undo' : 'Try again'}
              </Button>
            </div>
          )}
        </div>
      </div>
      <button
        onClick={() => setMore(!more)}
        aria-expanded={more}
        className="flex w-full items-center gap-1 border-t border-[#F2F0EB] px-4 py-2 text-left text-xs font-semibold text-[#57534E] hover:bg-[#FAFAF8]"
      >
        <ChevronDown className={cx('h-3.5 w-3.5 transition-transform', more && 'rotate-180')} /> More for this scene
      </button>
      {more && <SceneMore sceneId={sceneId} act={act} onRedraw={() => review('keyframe', 'retake', 'redraw')} />}
    </article>
  );
}

function SceneMore({ sceneId, act, onRedraw }: { sceneId: string; act: Act; onRedraw: () => void }) {
  const { film, canEdit } = act;
  const scene = film.project.scenes.find((s) => s.id === sceneId)!;
  const cur = film.review?.current[sceneId] ?? { keyframe: null, clip: null };
  const clipUrl = scene.videoClipUrl ? film.media[scene.videoClipUrl] : undefined;
  const kfUrl = scene.keyframeImage ? film.media[scene.keyframeImage] : undefined;
  const [text, setText] = useState(scene.narrationText ?? '');
  const [motion, setMotion] = useState(scene.motionPrompt ?? '');
  const [saving, setSaving] = useState(false);
  const [takes, setTakes] = useState<Takes | null>(act.takes);

  useEffect(() => {
    let alive = true;
    act.loadTakes().then((t) => alive && setTakes(t));
    return () => {
      alive = false;
    };
  }, [act.loadTakes]); // eslint-disable-line react-hooks/exhaustive-deps

  const clips = takes?.scenes[sceneId]?.clip ?? [];
  const earlier = clips.filter((t) => t.id !== cur.clip && t.url);
  const changed = text !== (scene.narrationText ?? '') || motion !== (scene.motionPrompt ?? '');

  const save = async () => {
    if (!canEdit) return act.needSignIn();
    const changes = [];
    if (text !== (scene.narrationText ?? '')) changes.push({ target: 'scene', id: sceneId, field: 'narrationText', value: text });
    if (motion !== (scene.motionPrompt ?? '')) changes.push({ target: 'scene', id: sceneId, field: 'motionPrompt', value: motion });
    setSaving(true);
    try {
      act.afterEdit(await api.patch(film.key, changes));
      act.flash('Saved. The scene will be made again with the button below.');
    } catch (e) {
      act.flash((e as Error).message, true);
    } finally {
      setSaving(false);
    }
  };

  const use = async (id: string) => {
    if (!canEdit) return act.needSignIn();
    try {
      act.afterEdit(await api.useTake(film.key, sceneId, 'clip', id, true));
      act.flash('That version is back in the film.');
    } catch (e) {
      act.flash((e as Error).message, true);
    }
  };

  return (
    <div className="flex flex-col gap-5 border-t border-[#F2F0EB] bg-[#FAFAF8] p-4">
      {clipUrl && (
        <div>
          <p className="mb-2 text-sm font-semibold">The picture, and the clip at four moments</p>
          <p className="-mt-1 mb-2 text-xs text-[#57534E]">The clip should start on the picture and keep the characters looking the same to the end.</p>
          <FrameStrip url={clipUrl} keyframe={kfUrl} plain />
        </div>
      )}
      <label className="flex flex-col gap-1.5">
        <span className="text-sm font-semibold">The words</span>
        <textarea
          value={text}
          onChange={(e) => setText(e.target.value)}
          rows={2}
          disabled={!canEdit}
          className="rounded-lg border border-[#D6D3CD] bg-white px-3 py-2 text-sm focus:border-[#18181B] focus:outline-none"
        />
      </label>
      {clipUrl && (
        <label className="flex flex-col gap-1.5">
          <span className="text-sm font-semibold">What happens in the clip</span>
          <textarea
            value={motion}
            onChange={(e) => setMotion(e.target.value)}
            rows={3}
            disabled={!canEdit}
            className="rounded-lg border border-[#D6D3CD] bg-white px-3 py-2 text-sm focus:border-[#18181B] focus:outline-none"
          />
        </label>
      )}
      {changed && (
        <div className="flex items-center gap-2">
          <Button kind="dark" busy={saving} onClick={save}>
            Save
          </Button>
          <Button
            kind="ghost"
            onClick={() => {
              setText(scene.narrationText ?? '');
              setMotion(scene.motionPrompt ?? '');
            }}
          >
            Cancel
          </Button>
          <span className="text-xs text-[#57534E]">Changing these makes the scene again.</span>
        </div>
      )}
      {cur.keyframe && (
        <div className="flex flex-wrap items-center gap-3">
          <Button kind="secondary" onClick={onRedraw}>
            Redraw the picture
          </Button>
          <span className="text-xs text-[#57534E]">If the picture itself is wrong (a character looks off). The clip is then made again from the new picture.</span>
        </div>
      )}
      {earlier.length > 0 && (
        <div>
          <p className="mb-2 text-sm font-semibold">Earlier versions of this clip</p>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            {earlier.map((t) => (
              <div key={t.id} className="flex flex-col gap-2">
                <video src={t.url!} controls playsInline preload="metadata" className="aspect-video w-full rounded-lg bg-black" />
                <Button kind="secondary" onClick={() => use(t.id)}>
                  Use this one instead
                </Button>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

// -------------------------------------------------------------------------------------- the one button that spends
function ActionBar({
  film,
  plan,
  job,
  canEdit,
  onSignIn,
  onStarted,
}: {
  film: FilmPayload;
  plan: Plan | null;
  job: Job | null;
  canEdit: boolean;
  onSignIn: () => void;
  onStarted: (j: Job) => void;
}) {
  const [confirm, setConfirm] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const retakes = new Set((film.review?.retakes ?? []).map((r) => r.scene)).size;
  const missing = film.derived.scenes.filter((d) => !film.project.scenes.find((s) => s.id === d.id)?.videoClipUrl).length;
  const est = plan?.estimate;
  const nothing = !est || est.items.length === 0 || est.items[0].startsWith('nothing to make');
  const running = job && job.status === 'running' ? job : plan?.activeRun ?? null;
  const left = plan?.budgetLeft;
  const over = left !== null && left !== undefined && est ? est.usd > left + 0.005 : false;
  const startedAt = running?.started ? Math.max(0, Math.round((Date.now() / 1000 - running.started) / 60)) : null;

  useEffect(() => setConfirm(false), [plan]);

  const what = useMemo(() => {
    const bits: string[] = [];
    if (retakes) bits.push(`remake ${plural(retakes, 'scene')}`);
    if (missing) bits.push(`make ${plural(missing, 'missing scene')}`);
    const outdated = film.derived.scenes.filter((d) => d.clip.state === 'outdated' || d.clip.state === 'redo').length;
    if (outdated && !retakes) bits.push(`redo ${plural(outdated, 'changed scene')}`);
    if (!bits.length) return 'Put the film together again with your changes';
    return (bits.join(', ') + ', then put the film together').replace(/^./, (c) => c.toUpperCase());
  }, [retakes, missing, film]);

  if (running) {
    return (
      <Bar>
        <Loader2 className="h-5 w-5 shrink-0 animate-spin" />
        <div className="min-w-0 flex-1">
          <p className="text-sm font-semibold sm:text-base">Making your changes…</p>
          <p className="text-sm text-white/70">
            {startedAt !== null ? `Started ${startedAt < 1 ? 'just now' : `${startedAt} min ago`}. ` : ''}
            <span className="hidden sm:inline">It keeps going if you close this page.</span>
          </p>
        </div>
        {running.url && (
          <a href={running.url} target="_blank" rel="noreferrer" className="text-sm text-white/70 underline">
            details
          </a>
        )}
      </Bar>
    );
  }
  if (nothing) return null;
  return (
    <Bar>
      <div className="min-w-0 flex-1 basis-48" title={est!.items.join('\n')}>
        <p className="text-sm font-semibold sm:text-base">{what}</p>
        <p className="text-sm text-white/70">
          {est!.usd > 0 ? `About ${money(est!.usd)}` : 'Free'}
          {left !== null && left !== undefined && <span className="hidden sm:inline"> · {money(left)} left in this film's budget</span>}
        </p>
        {over && <p className="text-sm text-[#FFB4A8]">That's more than the budget left. Ask Claude to raise it.</p>}
        {error && <p className="text-sm text-[#FFB4A8]">{error}</p>}
      </div>
      {!canEdit ? (
        <button onClick={onSignIn} className="shrink-0 rounded-[10px] bg-white px-4 py-2.5 font-semibold text-[#18181B]">
          Sign in<span className="hidden sm:inline"> to make it</span>
        </button>
      ) : confirm ? (
        <div className="flex shrink-0 items-center gap-2">
          <button onClick={() => setConfirm(false)} className="rounded-[10px] px-3 py-2.5 text-sm text-white/80 hover:text-white">
            Not now
          </button>
          <button
            disabled={busy}
            onClick={async () => {
              setBusy(true);
              setError(null);
              try {
                onStarted(await api.run(film.key, 'all'));
                setConfirm(false);
              } catch (e) {
                setError((e as Error).message);
              } finally {
                setBusy(false);
              }
            }}
            className="inline-flex items-center gap-2 rounded-[10px] bg-[#D63A2A] px-4 py-2.5 font-semibold text-white hover:bg-[#B92E20] disabled:opacity-60"
          >
            {busy && <Loader2 className="h-4 w-4 animate-spin" />}
            {est!.usd > 0 ? `Yes, spend about ${money(est!.usd)}` : 'Yes, go'}
          </button>
        </div>
      ) : (
        <button
          disabled={over}
          onClick={() => setConfirm(true)}
          className="shrink-0 rounded-[10px] bg-[#D63A2A] px-5 py-2.5 font-semibold text-white hover:bg-[#B92E20] disabled:opacity-50"
        >
          Make it
        </button>
      )}
    </Bar>
  );
}

function Bar({ children }: { children: React.ReactNode }) {
  return (
    <div className="fixed inset-x-0 bottom-0 z-30 px-3 pb-3 sm:px-6 sm:pb-5">
      <div className="mx-auto flex max-w-4xl flex-wrap items-center gap-x-4 gap-y-2 rounded-2xl bg-[#18181B] px-4 py-3 text-white shadow-2xl sm:px-5 sm:py-4">
        {children}
      </div>
    </div>
  );
}
