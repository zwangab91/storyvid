// The Library: a card per film with its stage, what's waiting for you, its cost and its Golden Master; experiments
// sit under the film they started from.
import { FlaskConical, Star } from 'lucide-react';
import { href } from './App';
import { money, when, type Library as LibraryData, type LibraryFilm } from './api';
import { libraryTrack } from './status';
import { Label, StageTrack, StatusChip, cx } from './ui';

export default function Library({ lib }: { lib: LibraryData }) {
  const films = lib.films.filter((f) => f.area !== 'experiments');
  const exps = lib.films.filter((f) => f.area === 'experiments');
  const orphans = exps.filter((e) => !films.some((f) => f.key === e.origin));
  const waiting = films.reduce((n, f) => n + (f.reviews?.waiting ?? 0) + (f.reviews?.retake ?? 0), 0);
  return (
    <div className="mx-auto max-w-[1400px] px-4 pb-6 pt-8 sm:px-8">
      <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
        <div>
          <Label className="text-[#B92E20]">Library</Label>
          <h1 className="mt-1 font-display text-4xl font-semibold">Films</h1>
          <p className="mt-1 max-w-2xl text-[15px] text-[#57534E]">
            Each film runs Paperwing's pipeline. You review the pictures before the clips, approve each scene's take,
            and publish a version as the Golden Master.
          </p>
        </div>
        {waiting > 0 && <StatusChip status="waiting" />}
      </div>
      <div className="grid grid-cols-1 gap-5 md:grid-cols-2 xl:grid-cols-3">
        {films.map((f) => (
          <FilmCard key={f.key} f={f} exps={exps.filter((e) => e.origin === f.key)} />
        ))}
      </div>
      {orphans.length > 0 && (
        <div className="mt-10">
          <h2 className="mb-3 font-display text-2xl font-semibold">Other experiments</h2>
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-3">
            {orphans.map((e) => (
              <ExpRow key={e.key} e={e} />
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

function FilmCard({ f, exps }: { f: LibraryFilm; exps: LibraryFilm[] }) {
  if (f.error) {
    return (
      <div className="rounded-2xl border border-[#F0B9AF] bg-white p-5 text-sm">
        <strong>{f.title}</strong>
        <p className="mt-1 text-[#6E1A11]">Could not be read: {f.error}</p>
      </div>
    );
  }
  const steps = libraryTrack(f);
  const yours = steps.find((s) => s.state === 'yours');
  const r = f.reviews;
  return (
    <article className="flex flex-col overflow-hidden rounded-2xl border border-[#E4E1DA] bg-white">
      <a href={href({ film: f.key, tab: 'scenes' })} className="group block text-[#18181B] no-underline">
        <div className="paper-matte relative aspect-video overflow-hidden border-b border-[#E4E1DA]">
          {f.coverUrl ? (
            <img src={f.coverUrl} alt="" className="h-full w-full object-cover transition-transform group-hover:scale-[1.02]" />
          ) : (
            <div className="flex h-full items-center justify-center text-sm text-[#57534E]">No pictures yet</div>
          )}
          {f.running && (
            <span className="absolute left-3 top-3 inline-flex items-center gap-2 rounded-full bg-[#18181B] px-3 py-1 text-xs font-semibold text-white">
              <span className="h-2 w-2 animate-pulse rounded-full bg-[#F2B705]" /> Running
            </span>
          )}
          {f.master && (
            <span className="absolute right-3 top-3 inline-flex items-center gap-1.5 rounded-full border border-[#E9D3A6] bg-[#FBF3E2] px-2.5 py-1 text-xs font-semibold text-[#6B4500]">
              <Star className="h-3 w-3 fill-current" /> Golden Master v{f.master.version}
            </span>
          )}
        </div>
        <div className="px-5 pt-4">
          <h2 className="font-display text-2xl font-semibold leading-tight">{f.title}</h2>
          {f.nativeTitle && f.nativeTitle !== f.title && <p className="text-sm text-[#57534E]">{f.nativeTitle}</p>}
        </div>
      </a>
      <div className="flex flex-1 flex-col gap-3 px-5 pb-5 pt-3">
        <StageTrack steps={steps} compact />
        <p className="text-sm">
          {yours ? (
            <>
              <span className="font-semibold text-[#6B4500]">Your turn: {yours.label}.</span>{' '}
              <span className="text-[#57534E]">{yours.detail}</span>
            </>
          ) : (
            <span className="text-[#57534E]">
              {steps.filter((s) => s.state === 'done').length === steps.length ? 'Published and up to date.' : steps.find((s) => s.state !== 'done')?.label + ' next.'}
            </span>
          )}
        </p>
        <dl className="grid grid-cols-3 gap-2 font-mono text-[12px]">
          <div>
            <dt className="text-[#57534E]">scenes</dt>
            <dd>
              {f.clips}/{f.beats} clips
            </dd>
          </div>
          <div>
            <dt className="text-[#57534E]">reviews</dt>
            <dd>
              {r ? `${r.approved}/${r.scenes} approved` : '—'}
            </dd>
          </div>
          <div>
            <dt className="text-[#57534E]">spent</dt>
            <dd>
              {money(f.spent)}
              {f.budget ? ` of ${money(f.budget, 0)}` : ''}
            </dd>
          </div>
        </dl>
        <div className="mt-auto flex items-center justify-between font-mono text-[11px] text-[#57534E]">
          <span>
            v{f.version} · saved {when(f.saved)}
          </span>
          <span>{f.runtime ? `${Math.round(f.runtime)} s` : ''}</span>
        </div>
        {exps.length > 0 && (
          <div className="border-t border-[#E4E1DA] pt-3">
            <Label className="mb-1.5">Experiments</Label>
            <ul className="flex flex-col gap-1">
              {exps.map((e) => (
                <li key={e.key}>
                  <ExpRow e={e} inline />
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </article>
  );
}

const VERDICT: Record<string, string> = { pass: 'passed', fail: 'failed', unsure: 'unsure' };

function ExpRow({ e, inline }: { e: LibraryFilm; inline?: boolean }) {
  return (
    <a
      href={href({ film: e.key, tab: 'scenes' })}
      className={cx(
        'flex items-center justify-between gap-3 rounded-lg text-sm text-[#18181B] no-underline hover:bg-[#F2F0EB]',
        inline ? 'px-2 py-1' : 'border border-[#E4E1DA] bg-white px-3 py-2',
      )}
    >
      <span className="flex min-w-0 items-center gap-2">
        <FlaskConical className="h-4 w-4 shrink-0 text-[#9C8340]" />
        <span className="truncate font-medium">{e.film}</span>
      </span>
      <span className="shrink-0 font-mono text-[11px] text-[#57534E]">
        {e.verdict ? VERDICT[e.verdict] ?? e.verdict : 'no verdict'} · v{e.version}
      </span>
    </a>
  );
}
