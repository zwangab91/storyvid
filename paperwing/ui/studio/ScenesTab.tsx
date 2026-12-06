// The scene board (one row per scene, one set of statuses) and the scene panel beside it.
import { useMemo, useState } from 'react';
import { go } from './App';
import type { FilmCtx } from './FilmPage';
import ScenePanel from './ScenePanel';
import { sceneStatus, type SceneStatus } from './status';
import { StatusChip, cx } from './ui';

type Filter = 'all' | 'yours' | 'retake' | 'outdated';

export default function ScenesTab({ ctx }: { ctx: FilmCtx }) {
  const { film, route } = ctx;
  const [filter, setFilter] = useState<Filter>('all');
  const rows = useMemo(
    () =>
      film.derived.scenes.map((d) => {
        const scene = film.project.scenes.find((s) => s.id === d.id)!;
        return { d, scene, ...sceneStatus(film, d) };
      }),
    [film],
  );
  const count = (f: (s: SceneStatus) => boolean) => rows.filter((r) => f(r.status)).length;
  const yours = count((s) => s === 'waiting');
  const retakes = count((s) => s === 'retake');
  const outdated = count((s) => s === 'outdated' || s === 'failed' || s === 'missing');
  const shown = rows.filter(
    (r) =>
      filter === 'all' ||
      (filter === 'yours' && r.status === 'waiting') ||
      (filter === 'retake' && r.status === 'retake') ||
      (filter === 'outdated' && ['outdated', 'failed', 'missing'].includes(r.status)),
  );
  const firstYours = rows.find((r) => r.status === 'waiting') ?? rows[0];
  const selected = route.scene ?? firstYours?.d.index ?? 1;
  const media = film.media;

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-[minmax(340px,5fr)_7fr]">
      <section aria-label="Scene board" className="min-w-0">
        <div className="mb-3 flex flex-wrap gap-1.5">
          {(
            [
              ['all', `All ${rows.length}`],
              ['yours', `Waiting for you ${yours}`],
              ['retake', `Retake ${retakes}`],
              ['outdated', `Needs work ${outdated}`],
            ] as [Filter, string][]
          ).map(([f, label]) => (
            <button
              key={f}
              onClick={() => setFilter(f)}
              aria-pressed={filter === f}
              className={cx(
                'rounded-full border px-3 py-1 text-xs font-semibold',
                filter === f ? 'border-[#18181B] bg-[#18181B] text-white' : 'border-[#E4E1DA] bg-white text-[#57534E] hover:border-[#18181B]',
              )}
            >
              {label}
            </button>
          ))}
        </div>
        <ol className="flex flex-col gap-2">
          {shown.map(({ d, scene, status }) => {
            const active = d.index === selected;
            const kf = scene.keyframeImage ? media[scene.keyframeImage] : undefined;
            return (
              <li key={d.id}>
                <button
                  onClick={() => go({ film: film.key, tab: 'scenes', scene: d.index })}
                  aria-current={active ? 'true' : undefined}
                  className={cx(
                    'flex w-full items-center gap-3 rounded-xl border bg-white p-2 text-left transition-colors',
                    active ? 'border-[#18181B] ring-1 ring-[#18181B]' : 'border-[#E4E1DA] hover:border-[#A8A29E]',
                  )}
                >
                  <span className="w-6 shrink-0 text-center font-mono text-xs text-[#57534E]">{d.index}</span>
                  <span className="paper-matte relative aspect-video w-24 shrink-0 overflow-hidden rounded-md border border-[#E4E1DA]">
                    {kf && <img src={kf} alt="" loading="lazy" className="h-full w-full object-cover" />}
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-sm font-semibold">{scene.title}</span>
                    <span className="mt-0.5 line-clamp-1 block text-xs text-[#57534E]">{scene.narrationText}</span>
                    <span className="mt-1.5 flex items-center gap-2">
                      <StatusChip status={status} small />
                      <Parts d={d} />
                    </span>
                  </span>
                </button>
              </li>
            );
          })}
          {shown.length === 0 && <li className="py-6 text-sm text-[#57534E]">No scenes here.</li>}
        </ol>
      </section>
      <ScenePanel ctx={ctx} index={selected} />
    </div>
  );
}

/** Words, keyframe and clip of a scene at a glance: made and current, out of date, or not made. */
function Parts({ d }: { d: FilmCtx['film']['derived']['scenes'][number] }) {
  const mark = (state: string, err?: string | null) =>
    err ? '✗' : state === 'fresh' ? '●' : state === 'missing' ? '○' : '◐';
  const color = (state: string, err?: string | null) =>
    err ? '#B92E20' : state === 'fresh' ? '#2B7A4B' : state === 'missing' ? '#A8A29E' : '#9C8340';
  const items: [string, string, string | null | undefined][] = [
    ['words', d.voice.state, d.voice.error],
    ['keyframe', d.keyframe.state, d.keyframe.error],
    ['clip', d.clip.state, d.clip.error],
  ];
  return (
    <span className="flex items-center gap-2 font-mono text-[10px] text-[#57534E]">
      {items.map(([label, state, err]) => (
        <span key={label} title={`${label}: ${err ? 'failed' : state}`} className="inline-flex items-center gap-0.5">
          <span style={{ color: color(state, err) }}>{mark(state, err)}</span>
          {label}
        </span>
      ))}
    </span>
  );
}
