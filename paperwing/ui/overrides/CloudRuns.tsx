// What the screens show of the film's runs and fixes on Google Cloud (patched into Paperwing's screens in plugin.ts):
//   - CloudRunNote, in Auto Produce: the run on Cloud Run (its budget, what it has spent, its log's last lines and its
//     page in Cloud Console), or how Auto Produce works here when none is going.
//   - CloudRenderNote, in the Screening Room: the .mp4 render running on Cloud Run, then where the film is.
//   - FixBudgetBar, over the pipeline: what this film's Generate buttons have spent of their budget, and changing it.
import { useEffect } from 'react';
import { Cloud, ExternalLink, Loader2, Square, Wallet } from 'lucide-react';
import type { StoryProject } from '../upstream/src/types/studio';
import { money, readFixBudget, setFixBudget, useFixBudget } from './cloudService';
import { stopCloudRun, useFollowed, type Followed } from './cloudAutoProduce';
import type { StoryvidProject } from './projectStorage';
import { askFixCap, tell } from './RunDialog';

const firstSeen = new Map<string, number>(); // execution -> when this page first saw it (seconds)
const RUN_LIMIT_S = 3 * 3600; // the job's task timeout: no run goes on longer

function clock(f: Followed): string {
  const now = Date.now() / 1000;
  if (!firstSeen.has(f.run.execution)) firstSeen.set(f.run.execution, now);
  let t0 = f.run.started ?? f.run.created;
  if (!t0) return '';
  const end = f.run.status === 'completed' ? (f.run.updated ?? now) : now;
  // this computer's clock far from Google's: count from when the page first saw the run
  if (end - t0 > RUN_LIMIT_S + 600) t0 = Math.min(firstSeen.get(f.run.execution) ?? now, end);
  const s = Math.max(0, Math.round(end - t0));
  return `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`;
}

function ended(f: Followed): string {
  const c = f.run.conclusion;
  if (c === 'success') return f.version ? `Finished: version ${f.version} is on screen.` : 'Finished.';
  if (c === 'cancelled') return 'Stopped. What it made is kept in the film\'s files.';
  return `Stopped with an error${f.run.message ? `: ${f.run.message}` : ''}.`;
}

function ConsoleLink({ f }: { f: Followed }) {
  return (
    <a
      href={f.run.url}
      target="_blank"
      rel="noreferrer"
      className="inline-flex items-center gap-1 font-medium text-[#57534E] underline hover:text-[#18181B]"
    >
      Cloud Console <ExternalLink className="h-3 w-3" />
    </a>
  );
}

export function CloudRunNote({ project }: { project: StoryProject }) {
  const f = useFollowed(project.id);
  const s = (project as StoryvidProject).storyvidStorage;
  if (!f || f.kind !== 'produce') {
    return (
      <p className="flex items-start gap-2 text-xs text-[#57534E] leading-relaxed">
        <Cloud className="h-3.5 w-3.5 shrink-0 mt-0.5" />
        <span>
          Auto Produce runs on Google Cloud: you see its estimate and set its budget before it starts, and you can leave
          this page while it works. It saves the film's next version when it ends.
          {s?.readOnly ? ' Signed in with the view password, you can follow runs but not start them.' : ''}
        </span>
      </p>
    );
  }
  const going = f.run.status !== 'completed';
  const p = f.status?.progress;
  const log = (f.status?.log ?? []).filter((l) => l.trim()).slice(-6);
  return (
    <div className="space-y-2 rounded-xl border border-[#E4E1DA] bg-white px-4 py-3 text-xs">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="inline-flex items-center gap-2 font-medium text-[#18181B]">
          {going ? <Loader2 className="h-3.5 w-3.5 animate-spin text-[#D63A2A]" /> : <Cloud className="h-3.5 w-3.5 text-[#57534E]" />}
          {going ? (f.run.status === 'queued' ? 'Starting on Cloud Run' : 'Running on Cloud Run') : 'Run on Cloud Run'}
          <span className="font-mono font-normal text-[#57534E] tabular-nums">{clock(f)}</span>
        </span>
        <span className="flex items-center gap-3 font-mono text-[#57534E] tabular-nums">
          {p ? <span>{money(p.spentUsd)} spent</span> : null}
          {f.run.budget ? <span>budget {money(f.run.budget)}</span> : null}
          {f.run.review === 'on' ? <span>with review</span> : null}
          <ConsoleLink f={f} />
        </span>
      </div>
      {!going && <p className="text-[#57534E]">{ended(f)}</p>}
      {p?.what && going && <p className="text-[#57534E]">Saved so far: {p.what}</p>}
      {f.error && <p className="text-[#B45309]">{f.error}</p>}
      {going && log.length > 0 && (
        <pre className="max-h-32 overflow-auto whitespace-pre-wrap rounded-lg bg-[#FAFAF8] px-3 py-2 font-mono text-[11px] leading-relaxed text-[#57534E]">
          {log.join('\n')}
        </pre>
      )}
    </div>
  );
}

export function CloudRenderNote({ project }: { project: StoryProject }) {
  const f = useFollowed(project.id);
  if (!f || f.kind !== 'export') return null;
  const going = f.run.status !== 'completed';
  const line = (f.status?.log ?? []).filter((l) => l.trim()).at(-1);
  return (
    <div className="flex flex-col gap-2 rounded-xl border border-[#E4E1DA] bg-white px-4 py-2.5 text-xs sm:flex-row sm:items-center sm:justify-between">
      <div className="min-w-0 space-y-0.5">
        <p className="inline-flex items-center gap-2 font-medium text-[#18181B]">
          {going ? <Loader2 className="h-3.5 w-3.5 animate-spin text-[#D63A2A]" /> : <Cloud className="h-3.5 w-3.5 text-[#57534E]" />}
          {going ? 'Rendering the film on Cloud Run' : 'Render on Cloud Run'}
          <span className="font-mono font-normal text-[#57534E] tabular-nums">{clock(f)}</span>
        </p>
        <p className="truncate font-mono text-[11px] text-[#57534E]" title={line}>
          {going ? line || 'Starting…' : ended(f)}
        </p>
        {f.error && <p className="text-[11px] text-[#B45309]">{f.error}</p>}
      </div>
      <div className="flex items-center gap-3 shrink-0">
        <ConsoleLink f={f} />
        {going && (
          <button
            type="button"
            onClick={() => void stopCloudRun(project.id)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-[#D63A2A] bg-white px-3 py-1.5 font-medium text-[#D63A2A] cursor-pointer"
          >
            <Square className="h-3.5 w-3.5" />
            Stop
          </button>
        )}
      </div>
    </div>
  );
}

export function FixBudgetBar({ project }: { project: StoryProject }) {
  const s = (project as StoryvidProject).storyvidStorage;
  const key = s?.key && !s.key.startsWith('exp~') ? s.key : null;
  const editor = Boolean(s?.canEdit);
  const b = useFixBudget(key);
  useEffect(() => {
    if (key && editor) void readFixBudget(key).catch(() => undefined);
  }, [key, editor]);
  if (!key || !editor || !b) return null;
  const off = b.capUsd <= 0;
  const change = async () => {
    const cap = await askFixCap(b.capUsd, b.spentUsd + b.runningUsd);
    if (cap === null) return;
    try {
      await setFixBudget(key, cap);
    } catch (e) {
      await tell('Not changed', e instanceof Error ? e.message : String(e));
    }
  };
  return (
    <div className="flex items-center justify-end gap-2 text-[11px] text-[#57534E]">
      <Wallet className="h-3.5 w-3.5 shrink-0" />
      <span className="font-mono tabular-nums">
        {off
          ? 'Generate buttons off for this film (fix budget $0)'
          : `Generate: ${money(b.spentUsd + b.runningUsd)} of ${money(b.capUsd)} spent · ${money(b.leftUsd)} left`}
      </span>
      <button type="button" onClick={() => void change()} className="font-medium underline hover:text-[#18181B] cursor-pointer">
        Change
      </button>
    </div>
  );
}
