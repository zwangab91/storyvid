// The questions a paid step asks before it starts (overrides/cloudAutoProduce.ts): Auto Produce's estimate and budget,
// the .mp4 render, stopping a run, and the film's fix budget. Each is a small modal mounted on its own (no change to
// Paperwing's screens), answered with a promise.
import { useState, type ReactNode } from 'react';
import { createRoot } from 'react-dom/client';
import { AlertTriangle, CloudUpload, Film, Square, X } from 'lucide-react';
import { money, type RunEstimate } from './cloudService';

function open<T>(render: (done: (v: T) => void) => ReactNode, none: T): Promise<T> {
  return new Promise((resolve) => {
    const host = document.createElement('div');
    document.body.appendChild(host);
    const root = createRoot(host);
    let settled = false;
    const done = (v: T) => {
      if (settled) return;
      settled = true;
      root.unmount();
      host.remove();
      resolve(v);
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        window.removeEventListener('keydown', onKey);
        done(none);
      }
    };
    window.addEventListener('keydown', onKey);
    root.render(<Frame onClose={() => done(none)}>{render((v) => {
      window.removeEventListener('keydown', onKey);
      done(v);
    })}</Frame>);
  });
}

function Frame({ children, onClose }: { children: ReactNode; onClose: () => void }) {
  return (
    <div className="fixed inset-0 z-[80] flex items-center justify-center bg-[#18181B]/40 px-4 py-8" onMouseDown={onClose}>
      <div
        className="relative w-full max-w-lg rounded-2xl border border-[#E4E1DA] bg-white p-6 shadow-xl text-[#18181B]"
        onMouseDown={(e) => e.stopPropagation()}
        role="dialog"
        aria-modal="true"
      >
        <button
          type="button"
          onClick={onClose}
          aria-label="Close"
          className="absolute right-4 top-4 rounded-md p-1 text-[#57534E] hover:bg-[#F2F0EB] cursor-pointer"
        >
          <X className="h-4 w-4" />
        </button>
        {children}
      </div>
    </div>
  );
}

const PRIMARY =
  'inline-flex items-center gap-2 rounded-lg bg-[#D63A2A] px-4 py-2 text-sm font-medium text-white hover:bg-[#B92E20] ' +
  'whitespace-nowrap cursor-pointer disabled:opacity-55 disabled:cursor-not-allowed';
const SECONDARY =
  'inline-flex items-center gap-2 rounded-lg border border-[#E4E1DA] bg-white px-4 py-2 text-sm font-medium ' +
  'text-[#18181B] hover:bg-[#F2F0EB] whitespace-nowrap cursor-pointer';

function Row({ label, value, strong }: { label: string; value: string; strong?: boolean }) {
  return (
    <div className={`flex items-baseline justify-between gap-4 text-sm ${strong ? 'font-semibold' : ''}`}>
      <span className={strong ? 'text-[#18181B]' : 'text-[#57534E]'}>{label}</span>
      <span className="font-mono tabular-nums">{value}</span>
    </div>
  );
}

// ---------------------------------------------------------------- Auto Produce
export interface ProduceChoice {
  budget: number;
  review: boolean;
  parallel: number;
}

function what(est: RunEstimate): string[] {
  const e = est.estimate;
  const out: string[] = [];
  if (e.storyboard) out.push('a new storyboard from the manuscript (the Director, with Google Search)');
  if (e.images) out.push(`${e.images} picture${e.images === 1 ? '' : 's'} (character sheets and keyframes)`);
  if (e.video_seconds) out.push(`about ${e.video_seconds} s of clips`);
  if (e.cues) out.push(`${e.cues} music cue${e.cues === 1 ? '' : 's'}`);
  return out;
}

function ProduceForm({ est, title, done }: { est: RunEstimate; title: string; done: (v: ProduceChoice | null) => void }) {
  const [review, setReview] = useState(true);
  const [overlap, setOverlap] = useState(est.parallel > 1);
  const [budget, setBudget] = useState(String(est.suggestedBudgetUsd));
  const total = Math.round((est.estimate.usd + (review ? est.reviewUsd : 0)) * 100) / 100;
  const n = Number(budget);
  const bad = !Number.isFinite(n) || n <= 0 || n > est.maxBudgetUsd;
  const low = !bad && n < total;
  const items = what(est);
  const rebuild = est.mode === 'fresh-rebuild';
  return (
    <form
      className="space-y-4"
      onSubmit={(e) => {
        e.preventDefault();
        if (!bad) done({ budget: Math.round(n * 100) / 100, review, parallel: overlap ? est.parallel : 1 });
      }}
    >
      <div className="space-y-1 pr-8">
        <div className="font-mono text-[11px] uppercase tracking-[0.14em] text-[#57534E]">Auto Produce on Cloud Run</div>
        <h2 className="text-lg font-semibold leading-snug">{title}</h2>
        <p className="text-xs text-[#57534E] leading-relaxed">
          {rebuild
            ? 'Fresh rebuild: makes the whole film again, from a new storyboard.'
            : 'Smart complete: makes only what is missing or out of date; the rest of the film stays as it is.'}{' '}
          It runs the studio's pipeline on Google Cloud, as Paperwing's Auto Produce does in its own server.
        </p>
      </div>

      <div className="space-y-1.5 rounded-xl border border-[#E4E1DA] bg-[#FAFAF8] px-4 py-3">
        {items.length ? (
          <p className="text-xs text-[#57534E] leading-relaxed">It will make {items.join(', ')}, for {est.estimate.beats} beats.</p>
        ) : (
          <p className="text-xs text-[#57534E] leading-relaxed">
            Everything is made already: the run checks each beat, renders the film and keeps it as a new version.
          </p>
        )}
        <Row label="Estimate (Gemini list prices)" value={money(est.estimate.usd)} />
        {review && <Row label="Automatic review at the end" value={money(est.reviewUsd)} />}
        <Row label="Estimated total" value={money(total)} strong />
        {est.spentUsd > 0 && <Row label="Spent on this film's saved versions so far" value={money(est.spentUsd)} />}
      </div>

      <label className="block space-y-1">
        <span className="text-sm font-medium">Budget for this run</span>
        <div className="flex items-center gap-2">
          <span className="font-mono text-sm text-[#57534E]">$</span>
          <input
            type="number"
            min={0.5}
            max={est.maxBudgetUsd}
            step={0.5}
            value={budget}
            onChange={(e) => setBudget(e.target.value)}
            className="w-28 rounded-lg border border-[#E4E1DA] px-3 py-1.5 font-mono text-sm tabular-nums focus:border-[#18181B] focus:outline-none"
          />
          <span className="text-xs text-[#57534E]">at most {money(est.maxBudgetUsd)}</span>
        </div>
        <span className="block text-xs text-[#57534E] leading-relaxed">
          The run never spends more: at this amount it stops, keeps everything it made and saves it as a version, and
          the next Auto Produce goes on from there without paying twice. The suggested budget leaves room for the
          estimate's error.
        </span>
        {low && (
          <span className="flex items-start gap-1.5 text-xs text-[#B45309]">
            <AlertTriangle className="h-3.5 w-3.5 shrink-0 mt-0.5" />
            Below the estimate: the run will likely stop before the film is finished.
          </span>
        )}
      </label>

      <div className="space-y-2">
        <label className="flex items-start gap-2 text-sm cursor-pointer">
          <input type="checkbox" checked={review} onChange={(e) => setReview(e.target.checked)} className="mt-1" />
          <span>
            Automatic review at the end ({money(est.reviewUsd)})
            <span className="block text-xs text-[#57534E]">
              Scores the film on the studio's evaluation dimensions and flags beats that drifted; it appears on the
              versions page as an automatic check.
            </span>
          </span>
        </label>
        {est.parallel > 1 && (
          <label className="flex items-start gap-2 text-sm cursor-pointer">
            <input type="checkbox" checked={overlap} onChange={(e) => setOverlap(e.target.checked)} className="mt-1" />
            <span>
              Overlap independent steps ({est.parallel} at a time)
              <span className="block text-xs text-[#57534E]">
                Faster, with the same requests; off makes one call at a time, as Paperwing does.
              </span>
            </span>
          </label>
        )}
      </div>

      <p className="text-xs text-[#57534E] leading-relaxed">
        {est.draft ? `Your unsaved changes are saved as version ${est.latest + 1} first: the run works on the film as saved. ` : ''}
        A run takes about 5 to 20 minutes. You can leave this page: it keeps going, and opening the film again follows
        it. While it runs, changes to this film wait until it has saved its version.
      </p>

      <div className="flex justify-end gap-2 pt-1">
        <button type="button" className={SECONDARY} onClick={() => done(null)}>
          Cancel
        </button>
        <button type="submit" className={PRIMARY} disabled={bad}>
          <CloudUpload className="h-4 w-4" />
          Start run{bad ? '' : ` (up to ${money(n)})`}
        </button>
      </div>
    </form>
  );
}

export function askAutoProduce(est: RunEstimate, title: string): Promise<ProduceChoice | null> {
  return open<ProduceChoice | null>((done) => <ProduceForm est={est} title={title} done={done} />, null);
}

// ---------------------------------------------------------------- the .mp4 render
export function askRender(title: string, draft: boolean): Promise<boolean> {
  return open<boolean>(
    (done) => (
      <div className="space-y-4">
        <div className="space-y-1 pr-8">
          <div className="font-mono text-[11px] uppercase tracking-[0.14em] text-[#57534E]">Render on Cloud Run</div>
          <h2 className="text-lg font-semibold leading-snug">{title}</h2>
        </div>
        <p className="text-sm text-[#57534E] leading-relaxed">
          Renders the film's <span className="font-mono">.mp4</span> and <span className="font-mono">.webm</span> master
          from its clips, voice and music, as the pipeline does at the end of a run, and keeps them with a new version
          of the film. Nothing is generated, so it costs no Gemini credit (only a few cents of Cloud Run time). It takes
          about 3 to 10 minutes; the film then appears above the player with its Download link.
        </p>
        {draft && (
          <p className="text-xs text-[#57534E]">Your unsaved changes are saved as a version first: the film is rendered as saved.</p>
        )}
        <div className="flex justify-end gap-2">
          <button type="button" className={SECONDARY} onClick={() => done(false)}>
            Cancel
          </button>
          <button type="button" className={PRIMARY} onClick={() => done(true)}>
            <Film className="h-4 w-4" />
            Render the film
          </button>
        </div>
      </div>
    ),
    false
  );
}

// ---------------------------------------------------------------- stopping a run
export function askStop(what: string): Promise<boolean> {
  return open<boolean>(
    (done) => (
      <div className="space-y-4">
        <h2 className="pr-8 text-lg font-semibold leading-snug">Stop the run on Cloud Run?</h2>
        <p className="text-sm text-[#57534E] leading-relaxed">
          {what} stops now. Everything it has made so far is kept in the film's files, but no version is made: the
          next {what === 'The render' ? 'render' : 'Auto Produce'} picks up those files without paying for them again.
        </p>
        <div className="flex justify-end gap-2">
          <button type="button" className={SECONDARY} onClick={() => done(false)}>
            Keep it running
          </button>
          <button type="button" className={PRIMARY} onClick={() => done(true)}>
            <Square className="h-4 w-4" />
            Stop the run
          </button>
        </div>
      </div>
    ),
    false
  );
}

// ---------------------------------------------------------------- a message
export function tell(title: string, message: string): Promise<void> {
  return open<void>(
    (done) => (
      <div className="space-y-4">
        <h2 className="pr-8 text-lg font-semibold leading-snug">{title}</h2>
        <p className="text-sm text-[#57534E] leading-relaxed whitespace-pre-line">{message}</p>
        <div className="flex justify-end">
          <button type="button" className={SECONDARY} onClick={() => done()}>
            OK
          </button>
        </div>
      </div>
    ),
    undefined
  );
}

// ---------------------------------------------------------------- the fix budget
function CapForm({ cap, spent, max, done }: { cap: number; spent: number; max: number; done: (v: number | null) => void }) {
  const [value, setValue] = useState(String(cap));
  const n = Number(value);
  const bad = !Number.isFinite(n) || n < 0 || n > max;
  return (
    <form
      className="space-y-4"
      onSubmit={(e) => {
        e.preventDefault();
        if (!bad) done(Math.round(n * 100) / 100);
      }}
    >
      <h2 className="pr-8 text-lg font-semibold leading-snug">Budget for this film's Generate buttons</h2>
      <p className="text-sm text-[#57534E] leading-relaxed">
        Each Generate (a storyboard, a sheet, a keyframe, a clip, a voice or a cue) is paid from this budget, and one
        that would go past it is not made. {money(spent)} spent so far. Auto Produce has a budget of its own, set when it
        starts. $0 turns the Generate buttons off for this film.
      </p>
      <div className="flex items-center gap-2">
        <span className="font-mono text-sm text-[#57534E]">$</span>
        <input
          type="number"
          min={0}
          max={max}
          step={1}
          value={value}
          onChange={(e) => setValue(e.target.value)}
          className="w-28 rounded-lg border border-[#E4E1DA] px-3 py-1.5 font-mono text-sm tabular-nums focus:border-[#18181B] focus:outline-none"
        />
        <span className="text-xs text-[#57534E]">at most {money(max)}</span>
      </div>
      <div className="flex justify-end gap-2">
        <button type="button" className={SECONDARY} onClick={() => done(null)}>
          Cancel
        </button>
        <button type="submit" className={PRIMARY} disabled={bad}>
          Set budget
        </button>
      </div>
    </form>
  );
}

export function askFixCap(cap: number, spent: number, max = 50): Promise<number | null> {
  return open<number | null>((done) => <CapForm cap={cap} spent={spent} max={max} done={done} />, null);
}
