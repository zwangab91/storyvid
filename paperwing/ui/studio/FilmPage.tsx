// A film: the header (which line, which version, saved, spend, Golden Master, Run), the stage track, and four tabs.
import { ArrowLeft, ExternalLink, FlaskConical, Loader2, Play, Star } from 'lucide-react';
import { lazy, Suspense, useCallback, useEffect, useRef, useState } from 'react';
import { go, href, type Route, type Tab } from './App';
import { ApiError, api, money, when, type Auth, type FilmPayload, type Job, type Library, type Takes } from './api';
import RunDialog from './RunDialog';
import ScenesTab from './ScenesTab';
import { stageTrack, type Step } from './status';
import VersionsTab from './VersionsTab';
import { Button, Notice, Spinner, StageTrack, cx } from './ui';

const ScreeningTab = lazy(() => import('./ScreeningTab'));
const StoryTab = lazy(() => import('./StoryTab'));

export interface FilmCtx {
  film: FilmPayload;
  setFilm: (f: FilmPayload) => void;
  reload: () => Promise<void>;
  takes: Takes | null;
  reloadTakes: () => Promise<void>;
  canEdit: boolean;
  lib: Library;
  route: Route;
  onSignIn: () => void;
  openRun: (kind?: 'pictures' | 'clips' | 'all') => void;
  onLibraryChanged: () => void;
  flash: (msg: string, tone?: 'ok' | 'error') => void;
}

const TAB_LABEL: Record<Tab, string> = {
  scenes: 'Scenes',
  screening: 'Screening',
  story: 'Story & cast',
  versions: 'Versions',
};

export default function FilmPage({
  route,
  lib,
  auth,
  onSignIn,
  onLibraryChanged,
}: {
  route: Route;
  lib: Library;
  auth: Auth | null;
  onSignIn: () => void;
  onLibraryChanged: () => void;
}) {
  const key = route.film!;
  const [film, setFilm] = useState<FilmPayload | null>(null);
  const [takes, setTakes] = useState<Takes | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [run, setRun] = useState<null | 'pictures' | 'clips' | 'all'>(null);
  const [job, setJob] = useState<Job | null>(null);
  const [toast, setToast] = useState<{ msg: string; tone: 'ok' | 'error' } | null>(null);
  const toastTimer = useRef<number | undefined>(undefined);

  const reload = useCallback(async () => {
    try {
      const f = await api.film(key);
      setFilm(f);
      setJob(f.job && f.job.status === 'running' ? f.job : null);
      setError(null);
    } catch (e) {
      setError(e instanceof ApiError && e.status === 404 ? 'There is no film by that name.' : (e as Error).message);
    }
  }, [key]);

  const reloadTakes = useCallback(async () => {
    try {
      setTakes(await api.takes(key));
    } catch {
      setTakes(null);
    }
  }, [key]);

  useEffect(() => {
    reload();
    reloadTakes();
  }, [reload, reloadTakes, auth?.role]);

  // a run in progress: follow it, and reload the film when it ends
  useEffect(() => {
    if (!job?.id || job.status !== 'running') return;
    const t = window.setTimeout(async () => {
      try {
        const j = await api.job(job.id!);
        setJob(j);
        if (j.status !== 'running') {
          await reload();
          await reloadTakes();
          onLibraryChanged();
        }
      } catch {
        /* try again next tick */
      }
    }, job.pollMs ?? 10000);
    return () => window.clearTimeout(t);
  }, [job, reload, reloadTakes, onLibraryChanged]);

  const flash = useCallback((msg: string, tone: 'ok' | 'error' = 'ok') => {
    setToast({ msg, tone });
    window.clearTimeout(toastTimer.current);
    toastTimer.current = window.setTimeout(() => setToast(null), 5000);
  }, []);

  if (error) {
    return (
      <div className="mx-auto max-w-[1400px] px-4 py-8 sm:px-8">
        <BackLink />
        <div className="mt-4">
          <Notice tone="error">{error}</Notice>
        </div>
      </div>
    );
  }
  if (!film) {
    return (
      <div className="mx-auto max-w-[1400px] px-4 sm:px-8">
        <Spinner label="Opening the film…" />
      </div>
    );
  }

  const canEdit = !film.readOnly;
  const st = film.storage;
  const isExp = st?.area === 'experiments';
  const steps = stageTrack(film.derived.stages, film.review?.counts, film.master, st?.version, st?.area);
  const spent = film.derived.spend.total_usd;
  const ctx: FilmCtx = {
    film,
    setFilm,
    reload,
    takes,
    reloadTakes,
    canEdit,
    lib,
    route,
    onSignIn,
    openRun: (k) => setRun(k ?? 'all'),
    onLibraryChanged,
    flash,
  };

  const onStep = (s: Step) => {
    if (s.id === 'story') go({ film: key, tab: 'story' });
    else if (s.id === 'stills') go({ film: key, tab: 'screening' });
    else if (s.id === 'publish') go({ film: key, tab: 'versions' });
    else if (s.id === 'pictures') film.canRun ? setRun('pictures') : go({ film: key, tab: 'scenes' });
    else if (s.id === 'clips') film.canRun ? setRun('clips') : go({ film: key, tab: 'scenes' });
    else go({ film: key, tab: 'scenes' });
  };

  return (
    <div className="mx-auto max-w-[1400px] px-4 pb-6 pt-5 sm:px-8">
      <BackLink />
      {/* header: which film and line, which version, saved, spend, Golden Master, Run */}
      <section className="mt-3 overflow-hidden rounded-2xl border border-[#E4E1DA] bg-white">
        <div className="flex flex-wrap items-center justify-between gap-3 px-5 py-4">
          <div className="min-w-0">
            <h1 className="font-display text-3xl font-semibold leading-tight">{film.project.title}</h1>
            {film.project.nativeTitle && film.project.nativeTitle !== film.project.title && (
              <p className="text-sm text-[#57534E]">{film.project.nativeTitle}</p>
            )}
          </div>
          <div className="flex flex-wrap items-center gap-2 text-sm">
            <span
              className={cx(
                'inline-flex items-center gap-1.5 rounded-[10px] border px-3 py-2 font-semibold',
                isExp ? 'border-[#D9C08C] bg-[#FBF3E2] text-[#5C3B00]' : 'border-[#E4E1DA]',
              )}
            >
              {isExp ? (
                <>
                  <FlaskConical className="h-4 w-4" /> Experiment
                </>
              ) : (
                'Film'
              )}
            </span>
            {st && (
              <a
                href={href({ film: key, tab: 'versions' })}
                className="rounded-[10px] border border-[#E4E1DA] px-3 py-2 text-[#18181B] no-underline hover:border-[#18181B]"
                title={`Saved ${when(st.saved)}${st.what ? ': ' + st.what : ''}`}
              >
                v{st.version} · latest
              </a>
            )}
            <span className="font-mono text-xs text-[#1F5F39]" title={st?.saved ? `saved ${when(st.saved)}` : ''}>
              ✓ Saved
            </span>
            <span className="font-mono text-xs text-[#57534E]" title="Spent on this film so far, and its budget">
              {money(spent)}
              {film.budget ? ` of ${money(film.budget, 0)}` : ''}
            </span>
            {!isExp && (
              <a
                href={href({ film: key, tab: 'versions' })}
                className={cx(
                  'inline-flex items-center gap-1.5 rounded-[10px] border px-3 py-2 no-underline',
                  film.master ? 'border-[#E9D3A6] bg-[#FBF3E2] text-[#6B4500]' : 'border-dashed border-[#D6D3CD] text-[#57534E]',
                )}
                title="The version people get"
              >
                <Star className={cx('h-4 w-4', film.master && 'fill-current')} />
                {film.master ? `Golden Master: v${film.master.version}` : 'Not published'}
              </a>
            )}
            {job?.status === 'running' ? (
              <a
                href={job.url}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-2 rounded-[10px] bg-[#18181B] px-3 py-2 font-semibold text-white no-underline"
              >
                <span className="h-2 w-2 animate-pulse rounded-full bg-[#F2B705]" />
                {job.queued ? 'Queued' : 'Running'} <ExternalLink className="h-3.5 w-3.5" />
              </a>
            ) : film.canRun ? (
              <Button kind="primary" onClick={() => setRun('all')}>
                <Play className="h-4 w-4" /> Run…
              </Button>
            ) : auth?.role !== 'edit' ? (
              <Button kind="secondary" onClick={onSignIn}>
                Sign in to edit
              </Button>
            ) : null}
          </div>
        </div>
        {isExp && (
          <div className="flex flex-wrap items-center justify-between gap-2 bg-[#FBF3E2] px-5 py-2.5 text-sm text-[#5C3B00]">
            <span>
              <strong>Experiment “{st?.film}”</strong>
              {film.origin ? ` from ${film.origin}` : ''}
              {st?.parent ? ` v${st.parent.version}` : ''}. The film stays as it is until you promote this.
              {st?.note ? ` What it tries: ${st.note}` : ''}
            </span>
            <a href={href({ film: key, tab: 'versions' })} className="font-semibold text-[#5C3B00]">
              Verdict and promote →
            </a>
          </div>
        )}
        {job && job.status === 'running' && (
          <div className="flex flex-wrap items-center justify-between gap-2 bg-[#18181B] px-5 py-2 text-sm text-white">
            <span className="inline-flex items-center gap-2">
              <Loader2 className="h-4 w-4 animate-spin" /> {job.label}. Edits wait until it finishes; reviews don't.
            </span>
            {job.url && (
              <a className="text-white underline" href={job.url} target="_blank" rel="noreferrer">
                Follow it on GitHub
              </a>
            )}
          </div>
        )}
        {film.job && film.job.status === 'error' && !job && (
          <div className="bg-[#FCEDEA] px-5 py-2.5 text-sm text-[#6E1A11]">
            The last run stopped with an error. Everything it made is saved.{' '}
            {film.job.url && (
              <a className="font-semibold text-[#6E1A11]" href={film.job.url} target="_blank" rel="noreferrer">
                Details
              </a>
            )}
          </div>
        )}
      </section>

      <div className="mt-4">
        <StageTrack steps={steps} onStep={onStep} />
      </div>

      <nav className="mt-5 flex gap-1 border-b border-[#E4E1DA]" aria-label="Film">
        {(Object.keys(TAB_LABEL) as Tab[]).map((t) => (
          <a
            key={t}
            href={href({ film: key, tab: t })}
            aria-current={route.tab === t ? 'page' : undefined}
            className={cx(
              '-mb-px border-b-2 px-4 py-2.5 text-sm font-semibold no-underline',
              route.tab === t ? 'border-[#D63A2A] text-[#18181B]' : 'border-transparent text-[#57534E] hover:text-[#18181B]',
            )}
          >
            {TAB_LABEL[t]}
            {t === 'scenes' && film.review && film.review.counts.waiting + film.review.counts.retake > 0 && (
              <span className="ml-2 rounded-full bg-[#FBF3E2] px-1.5 py-0.5 font-mono text-[11px] text-[#6B4500]">
                {film.review.counts.waiting + film.review.counts.retake}
              </span>
            )}
          </a>
        ))}
      </nav>

      <div className="pt-5">
        {route.tab === 'scenes' && <ScenesTab ctx={ctx} />}
        {route.tab === 'versions' && <VersionsTab ctx={ctx} />}
        <Suspense fallback={<Spinner />}>
          {route.tab === 'screening' && <ScreeningTab ctx={ctx} />}
          {route.tab === 'story' && <StoryTab ctx={ctx} />}
        </Suspense>
      </div>

      {run && film.canRun && (
        <RunDialog
          film={film}
          initial={run}
          onClose={() => setRun(null)}
          onStarted={(j) => {
            setRun(null);
            setJob(j);
            reload();
            flash('Run started in GitHub Actions. This page follows it.');
          }}
        />
      )}
      {toast && (
        <div
          role="status"
          className={cx(
            'fixed bottom-5 left-1/2 z-50 -translate-x-1/2 rounded-xl px-4 py-3 text-sm font-semibold shadow-lg',
            toast.tone === 'ok' ? 'bg-[#18181B] text-white' : 'bg-[#B92E20] text-white',
          )}
        >
          {toast.msg}
        </div>
      )}
    </div>
  );
}

function BackLink() {
  return (
    <a href="#/advanced" className="inline-flex items-center gap-1.5 text-sm text-[#57534E] no-underline hover:text-[#18181B]">
      <ArrowLeft className="h-4 w-4" /> Library
    </a>
  );
}
