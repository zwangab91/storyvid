// One scene, the same at every stage: its words, then its keyframe, then the takes of its clip, with the review:
// approve a take, or mark it for a retake with notes pinned to points of the clip.
import { ChevronLeft, ChevronRight, Columns2, MapPin, Pencil, RotateCcw, ThumbsUp, Trash2 } from 'lucide-react';
import { useEffect, useMemo, useRef, useState } from 'react';
import { go } from './App';
import { ApiError, api, money, when, type Kind, type Review, type Take } from './api';
import type { FilmCtx } from './FilmPage';
import FrameStrip from './FrameStrip';
import { CLIP_USD_PER_SEC, IMAGE_USD, sceneStatus } from './status';
import { Button, Label, Notice, StatusChip, cx } from './ui';

const FIELD: Record<Kind, 'keyframeImage' | 'videoClipUrl'> = { keyframe: 'keyframeImage', clip: 'videoClipUrl' };

function pct(at: number) {
  return `${Math.round(at * 100)} %`;
}

export default function ScenePanel({ ctx, index }: { ctx: FilmCtx; index: number }) {
  const { film } = ctx;
  const d = film.derived.scenes.find((x) => x.index === index) ?? film.derived.scenes[0];
  if (!d) return <Notice>This film has no scenes yet. Write the story in Story &amp; cast, then Make pictures.</Notice>;
  return <Panel key={d.id} ctx={ctx} sceneId={d.id} />;
}

function Panel({ ctx, sceneId }: { ctx: FilmCtx; sceneId: string }) {
  const { film, takes, canEdit } = ctx;
  const all = film.derived.scenes;
  const pos = all.findIndex((x) => x.id === sceneId);
  const d = all[pos];
  const scene = film.project.scenes.find((s) => s.id === sceneId)!;
  const { status, kind, why } = sceneStatus(film, d);
  const media = film.media;
  const cur = film.review?.current[sceneId] ?? { keyframe: null, clip: null };
  const kfUrl = scene.keyframeImage ? media[scene.keyframeImage] : undefined;
  const chars = (film.project.characters ?? []).filter((c) => (scene.characterIds ?? []).includes(c.id));
  const clipPrice = d.clip.target * CLIP_USD_PER_SEC;

  return (
    <section aria-label={`Scene ${d.index}`} className="min-w-0 lg:sticky lg:top-4 lg:self-start">
      <div className="rounded-2xl border border-[#E4E1DA] bg-white">
        <header className="flex flex-wrap items-start justify-between gap-3 border-b border-[#E4E1DA] px-5 py-4">
          <div className="min-w-0">
            <Label>
              Scene {d.index} of {all.length} · {Math.round(d.effective)} s
            </Label>
            <h2 className="mt-0.5 font-display text-2xl font-semibold leading-tight">{scene.title}</h2>
          </div>
          <div className="flex items-center gap-2">
            <StatusChip status={status} />
            <div className="flex">
              <button
                className="rounded-l-lg border border-[#E4E1DA] p-1.5 hover:bg-[#F2F0EB] disabled:opacity-40"
                disabled={pos === 0}
                onClick={() => go({ film: film.key, tab: 'scenes', scene: all[pos - 1].index })}
                aria-label="Previous scene"
              >
                <ChevronLeft className="h-4 w-4" />
              </button>
              <button
                className="-ml-px rounded-r-lg border border-[#E4E1DA] p-1.5 hover:bg-[#F2F0EB] disabled:opacity-40"
                disabled={pos === all.length - 1}
                onClick={() => go({ film: film.key, tab: 'scenes', scene: all[pos + 1].index })}
                aria-label="Next scene"
              >
                <ChevronRight className="h-4 w-4" />
              </button>
            </div>
          </div>
        </header>

        <div className="flex flex-col gap-6 px-5 py-5">
          {(status === 'outdated' || status === 'failed') && why.length > 0 && (
            <Notice tone={status === 'failed' ? 'error' : 'warn'}>
              <strong>{status === 'failed' ? 'Gemini refused it: ' : 'Out of date: '}</strong>
              {why.join('; ')}. {status === 'failed' ? 'Run again to try once more.' : 'The next Run makes it again.'}
            </Notice>
          )}

          <Words ctx={ctx} sceneId={sceneId} />

          {(kind === 'clip' || (takes?.scenes[sceneId]?.clip ?? []).length > 0) && (
            <TakeReview
              ctx={ctx}
              sceneId={sceneId}
              kind="clip"
              current={cur.clip}
              list={takes?.scenes[sceneId]?.clip ?? []}
              currentUrl={scene.videoClipUrl ? media[scene.videoClipUrl] : undefined}
              keyframeUrl={kfUrl}
              price={clipPrice}
            />
          )}

          <TakeReview
            ctx={ctx}
            sceneId={sceneId}
            kind="keyframe"
            current={cur.keyframe}
            list={takes?.scenes[sceneId]?.keyframe ?? []}
            currentUrl={kfUrl}
            price={IMAGE_USD + (kind === 'clip' ? clipPrice : 0)}
            collapsed={kind === 'clip'}
          />

          {chars.length > 0 && (
            <div>
              <Label className="mb-2">Cast in this scene (the model sheets)</Label>
              <div className="flex flex-wrap gap-3">
                {chars.map((c) => (
                  <figure key={c.id} className="m-0 w-36">
                    <div className="paper-matte aspect-[4/3] overflow-hidden rounded-lg border border-[#E4E1DA]">
                      {c.referenceSheetImage && media[c.referenceSheetImage] && (
                        <img src={media[c.referenceSheetImage]} alt={`${c.name}'s sheet`} className="h-full w-full object-cover" />
                      )}
                    </div>
                    <figcaption className="mt-1 text-xs font-semibold">{c.name}</figcaption>
                  </figure>
                ))}
              </div>
            </div>
          )}

          <Details ctx={ctx} sceneId={sceneId} />
          {!canEdit && (
            <p className="text-sm text-[#57534E]">
              <button className="font-semibold text-[#18181B] underline" onClick={ctx.onSignIn}>
                Sign in
              </button>{' '}
              to approve takes, mark retakes and edit.
            </p>
          )}
        </div>
      </div>
    </section>
  );
}

function Words({ ctx, sceneId }: { ctx: FilmCtx; sceneId: string }) {
  const { film } = ctx;
  const scene = film.project.scenes.find((s) => s.id === sceneId)!;
  const d = film.derived.scenes.find((s) => s.id === sceneId)!;
  const audio = scene.narrationAudio ? film.media[scene.narrationAudio] : undefined;
  return (
    <div>
      <div className="mb-1.5 flex items-center justify-between gap-2">
        <Label>Words</Label>
        {d.voice.state !== 'fresh' && (
          <span className="font-mono text-[11px] text-[#9C8340]">
            narration {d.voice.state === 'missing' ? 'not recorded yet' : 'to record again'}
          </span>
        )}
      </div>
      <p className="font-display text-lg leading-snug">{scene.narrationText}</p>
      {scene.translationText && <p className="mt-1 text-sm text-[#57534E]">{scene.translationText}</p>}
      {audio && <audio controls preload="none" src={audio} className="mt-2 h-9 w-full" />}
    </div>
  );
}

function TakeReview({
  ctx,
  sceneId,
  kind,
  current,
  list,
  currentUrl,
  keyframeUrl,
  price,
  collapsed,
}: {
  ctx: FilmCtx;
  sceneId: string;
  kind: Kind;
  current: string | null;
  list: Take[];
  currentUrl?: string;
  keyframeUrl?: string;
  price: number;
  collapsed?: boolean;
}) {
  const { film, canEdit } = ctx;
  const [opened, setOpen] = useState(false);
  const open = !collapsed || opened; // collapsed: the keyframe under a clip, until asked for
  const [viewing, setViewing] = useState<string | null>(null); // a take id; null: the one in the film
  const [compare, setCompare] = useState(false);
  const shownId = viewing ?? current;
  const takeNo = (id: string | null) => (id ? list.findIndex((t) => t.id === id) + 1 || null : null);
  const urlOf = (id: string | null) =>
    !id || id === current ? currentUrl : list.find((t) => t.id === id)?.url ?? undefined;
  const reviewOf = (id: string | null): Review | null =>
    id ? film.review?.reviews[`${sceneId}|${kind}|${id}`] ?? null : null;
  const shownUrl = urlOf(shownId);
  const noun = kind === 'clip' ? 'clip' : 'keyframe';

  if (!currentUrl && !list.length) {
    return kind === 'keyframe' ? (
      <div>
        <Label className="mb-1.5">Keyframe</Label>
        <div className="paper-matte flex aspect-video items-center justify-center rounded-xl border border-dashed border-[#D6D3CD] text-sm text-[#57534E]">
          Not drawn yet: Make pictures draws it.
        </div>
      </div>
    ) : null;
  }

  return (
    <div className={cx(collapsed && 'rounded-xl border border-[#E4E1DA]', collapsed && (open ? 'p-4' : 'px-4 py-3'))}>
      <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
        <button
          className={cx('flex items-center gap-2', !collapsed && 'pointer-events-none')}
          onClick={() => collapsed && setOpen(!open)}
          aria-expanded={open}
        >
          <Label className="!text-[#18181B]">
            {kind === 'clip' ? 'Clip' : 'Keyframe'}
            {list.length > 1 ? ` · ${list.length} takes` : ''}
            {!current && list.length > 0 ? ' · none in the film' : ''}
          </Label>
          {collapsed && <span className="text-xs text-[#57534E]">{open ? 'hide' : 'show'}</span>}
        </button>
        {(list.length > 1 || (!current && list.length > 0)) && open && (
          <div className="flex flex-wrap gap-1.5" role="tablist" aria-label={`Takes of the ${noun}`}>
            {list.map((t, i) => {
              const r = reviewOf(t.id);
              const inFilm = t.id === current;
              return (
                <button
                  key={t.id}
                  role="tab"
                  aria-selected={t.id === shownId}
                  onClick={() => setViewing(t.id === current ? null : t.id)}
                  className={cx(
                    'rounded-lg border px-2.5 py-1 text-xs font-semibold',
                    t.id === shownId ? 'border-[#18181B] bg-[#18181B] text-white' : 'border-[#E4E1DA] bg-white hover:border-[#18181B]',
                  )}
                  title={`Take ${i + 1}: made in v${t.version}${t.saved ? ', ' + when(t.saved) : ''}`}
                >
                  Take {i + 1}
                  {inFilm && ' · in the film'}
                  {r?.status === 'approved' && ' ✓'}
                  {r?.status === 'retake' && ' ✗'}
                </button>
              );
            })}
          </div>
        )}
      </div>
      {open && (
        <>
          {compare && shownId !== current && kind === 'clip' && currentUrl ? (
            <SideBySide
              left={{ label: `Take ${takeNo(current) ?? 1} · in the film`, url: currentUrl! }}
              right={{ label: `Take ${takeNo(shownId)}`, url: shownUrl! }}
              keyframeUrl={keyframeUrl}
            />
          ) : (
            <ReviewMedia
              key={`${shownId}`}
              ctx={ctx}
              sceneId={sceneId}
              kind={kind}
              take={shownId}
              url={shownUrl}
              keyframeUrl={keyframeUrl}
              review={reviewOf(shownId)}
              inFilm={shownId === current}
              price={price}
              onUse={async (approve) => {
                try {
                  const f = await api.useTake(film.key, sceneId, kind, shownId!, approve);
                  ctx.setFilm(f);
                  setViewing(null);
                  await ctx.reloadTakes();
                  ctx.flash(`Take ${takeNo(shownId)} is in the film again (version ${f.storage?.version}).`);
                } catch (e) {
                  ctx.flash((e as Error).message, 'error');
                }
              }}
            />
          )}
          {shownId !== current && kind === 'clip' && currentUrl && (
            <div className="mt-2">
              <Button kind="ghost" onClick={() => setCompare(!compare)}>
                <Columns2 className="h-4 w-4" /> {compare ? 'Back to this take' : 'Side by side with the take in the film'}
              </Button>
            </div>
          )}
          {!canEdit && null}
        </>
      )}
    </div>
  );
}

function SideBySide({
  left,
  right,
  keyframeUrl,
}: {
  left: { label: string; url: string };
  right: { label: string; url: string };
  keyframeUrl?: string;
}) {
  const a = useRef<HTMLVideoElement>(null);
  const b = useRef<HTMLVideoElement>(null);
  const playBoth = () => {
    for (const v of [a.current, b.current]) {
      if (!v) continue;
      v.currentTime = 0;
      v.play().catch(() => null);
    }
  };
  return (
    <div className="flex flex-col gap-3">
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        {[
          { ...left, ref: a },
          { ...right, ref: b },
        ].map((s) => (
          <div key={s.label} className="min-w-0">
            <div className="mb-1 text-xs font-semibold">{s.label}</div>
            <video ref={s.ref} src={s.url} controls playsInline preload="metadata" poster={keyframeUrl} className="aspect-video w-full rounded-lg bg-black" />
            <div className="mt-2">
              <FrameStrip url={s.url} compact />
            </div>
          </div>
        ))}
      </div>
      <div>
        <Button kind="secondary" onClick={playBoth}>
          Play both from the start
        </Button>
      </div>
    </div>
  );
}

function ReviewMedia({
  ctx,
  sceneId,
  kind,
  take,
  url,
  keyframeUrl,
  review,
  inFilm,
  price,
  onUse,
}: {
  ctx: FilmCtx;
  sceneId: string;
  kind: Kind;
  take: string | null;
  url?: string;
  keyframeUrl?: string;
  review: Review | null;
  inFilm: boolean;
  price: number;
  onUse: (approve: boolean) => Promise<void>;
}) {
  const { film, canEdit } = ctx;
  const video = useRef<HTMLVideoElement>(null);
  const [notes, setNotes] = useState(review?.notes ?? []);
  const [note, setNote] = useState(review?.note ?? '');
  const [pinAt, setPinAt] = useState<number | null>(null);
  const [pinText, setPinText] = useState('');
  const [retaking, setRetaking] = useState(false);
  const [busy, setBusy] = useState<string | null>(null);
  const dirty = useMemo(
    () => note !== (review?.note ?? '') || JSON.stringify(notes) !== JSON.stringify(review?.notes ?? []),
    [note, notes, review],
  );
  useEffect(() => {
    setNotes(review?.notes ?? []);
    setNote(review?.note ?? '');
  }, [review]);

  const send = async (status: Review['status'], label: string) => {
    if (!take) return;
    setBusy(label);
    try {
      const r = await api.review(film.key, { scene: sceneId, kind, take, status, note, notes });
      ctx.setFilm({ ...film, review: { current: r.current, reviews: r.reviews, counts: r.counts, retakes: r.retakes } });
      setRetaking(false);
      ctx.flash(
        status === 'approved'
          ? 'Approved.'
          : status === 'retake'
            ? `Marked for a retake. The next Run makes a new take (about ${money(price)}).`
            : 'Notes saved.',
      );
    } catch (e) {
      ctx.flash(e instanceof ApiError ? e.message : (e as Error).message, 'error');
    } finally {
      setBusy(null);
    }
  };

  const seek = (at: number) => {
    const v = video.current;
    if (v && v.duration) {
      v.currentTime = Math.min(v.duration - 0.05, v.duration * at);
      v.pause();
    }
  };
  const pinHere = () => {
    const v = video.current;
    if (v && v.duration) setPinAt(Math.min(1, v.currentTime / v.duration));
  };

  if (!take) {
    return (
      <div className="paper-matte flex aspect-video items-center justify-center rounded-xl border border-dashed border-[#D6D3CD] px-6 text-center text-sm text-[#57534E]">
        {kind === 'clip'
          ? 'No clip in the film right now: the next Run makes a new take. Earlier takes are in the tabs above.'
          : 'No keyframe in the film right now: the next Run draws a new one.'}
      </div>
    );
  }
  if (!url) return <Notice>This take's file is not available.</Notice>;
  const noun = kind === 'clip' ? 'clip' : 'keyframe';

  return (
    <div className="flex flex-col gap-3">
      {kind === 'clip' ? (
        <>
          <div className="relative">
            <video ref={video} src={url} controls playsInline preload="metadata" poster={keyframeUrl} className="aspect-video w-full rounded-xl bg-black" />
          </div>
          {notes.length > 0 && (
            <div className="relative h-5" aria-label="Notes along the clip">
              <div className="absolute inset-x-0 top-2 h-0.5 rounded bg-[#E4E1DA]" />
              {notes.map((n, i) => (
                <button
                  key={i}
                  onClick={() => seek(n.at)}
                  title={`${pct(n.at)}: ${n.text}`}
                  className="absolute top-0 -translate-x-1/2 text-[#D63A2A]"
                  style={{ left: `${n.at * 100}%` }}
                >
                  <MapPin className="h-4 w-4 fill-current" />
                </button>
              ))}
            </div>
          )}
          <FrameStrip url={url} keyframe={keyframeUrl} notes={notes} onPick={canEdit && take ? (at) => setPinAt(at) : undefined} />
        </>
      ) : (
        <div className="paper-matte overflow-hidden rounded-xl border border-[#E4E1DA]">
          <img src={url} alt="The keyframe" className="aspect-video w-full object-cover" />
        </div>
      )}

      {/* the review of this take */}
      <div className="flex flex-col gap-2">
        {review?.status && (
          <div className="text-sm">
            <StatusChip status={review.status === 'approved' ? 'approved' : 'retake'} small />{' '}
            <span className="text-[#57534E]">{review.t ? `${when(new Date(review.t * 1000).toISOString())}` : ''}</span>
          </div>
        )}
        {notes.length > 0 && (
          <ul className="flex flex-col gap-1">
            {notes.map((n, i) => (
              <li key={i} className="flex items-start gap-2 text-sm">
                <button onClick={() => seek(n.at)} className="shrink-0 rounded-md bg-[#FCEDEA] px-1.5 py-0.5 font-mono text-[11px] font-semibold text-[#8E2318]">
                  {pct(n.at)}
                </button>
                <span className="flex-1">{n.text}</span>
                {canEdit && (
                  <button
                    className="text-[#A8A29E] hover:text-[#B92E20]"
                    aria-label="Remove this note"
                    onClick={() => setNotes(notes.filter((_, j) => j !== i))}
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                )}
              </li>
            ))}
          </ul>
        )}
        {pinAt !== null && (
          <form
            className="flex items-center gap-2"
            onSubmit={(e) => {
              e.preventDefault();
              if (!pinText.trim()) return;
              setNotes([...notes, { at: Math.round(pinAt * 1000) / 1000, text: pinText.trim() }].sort((a, b) => a.at - b.at));
              setPinText('');
              setPinAt(null);
            }}
          >
            <span className="shrink-0 rounded-md bg-[#FCEDEA] px-1.5 py-0.5 font-mono text-[11px] font-semibold text-[#8E2318]">
              {pct(pinAt)}
            </span>
            <input
              autoFocus
              value={pinText}
              onChange={(e) => setPinText(e.target.value)}
              placeholder="What's wrong here? (e.g. the hare's ears grow)"
              className="min-w-0 flex-1 rounded-lg border border-[#D6D3CD] px-2.5 py-1.5 text-sm focus:border-[#18181B] focus:outline-none"
            />
            <Button type="submit" kind="secondary">
              Pin
            </Button>
            <Button kind="ghost" onClick={() => setPinAt(null)}>
              Cancel
            </Button>
          </form>
        )}
        {(retaking || note) && canEdit && (
          <textarea
            value={note}
            onChange={(e) => setNote(e.target.value)}
            rows={2}
            placeholder={`What should the retake fix? (it helps you later; the ${noun}'s prompt is in Details)`}
            className="w-full rounded-lg border border-[#D6D3CD] px-3 py-2 text-sm focus:border-[#18181B] focus:outline-none"
          />
        )}
        {!canEdit && review?.note && <p className="text-sm text-[#57534E]">“{review.note}”</p>}
        {canEdit && take && (
          <div className="flex flex-wrap items-center gap-2">
            {inFilm ? (
              <>
                {review?.status !== 'approved' && (
                  <Button kind="approve" busy={busy === 'approve'} onClick={() => send('approved', 'approve')}>
                    <ThumbsUp className="h-4 w-4" /> Approve
                  </Button>
                )}
                {review?.status !== 'retake' &&
                  (retaking ? (
                    <Button kind="danger" busy={busy === 'retake'} onClick={() => send('retake', 'retake')}>
                      <RotateCcw className="h-4 w-4" /> Mark for retake · ~{money(price)} on the next Run
                    </Button>
                  ) : (
                    <Button kind="danger" onClick={() => setRetaking(true)}>
                      <RotateCcw className="h-4 w-4" /> Retake…
                    </Button>
                  ))}
                {review?.status && (
                  <Button kind="ghost" busy={busy === 'undo'} onClick={() => send(null, 'undo')}>
                    Undo {review.status === 'approved' ? 'approval' : 'retake'}
                  </Button>
                )}
                {kind === 'clip' && (
                  <Button kind="ghost" onClick={pinHere} title="Pause the clip where something is wrong, then pin a note">
                    <MapPin className="h-4 w-4" /> Note at this point
                  </Button>
                )}
              </>
            ) : (
              <>
                <Button kind="approve" onClick={() => onUse(true)}>
                  Approve and use this take
                </Button>
                <Button kind="secondary" onClick={() => onUse(false)}>
                  Use this take
                </Button>
              </>
            )}
            {dirty && (
              <Button kind="dark" busy={busy === 'save'} onClick={() => send(review?.status ?? null, 'save')}>
                Save notes
              </Button>
            )}
          </div>
        )}
        {inFilm && review?.status === 'retake' && (
          <Notice tone="warn">
            Marked for a retake: the next Run makes a new {noun} (about {money(price)}). The film keeps this one until
            then, and every take stays here to go back to.
          </Notice>
        )}
      </div>
    </div>
  );
}

const EDITABLE: { field: string; label: string; hint: string; rows: number }[] = [
  { field: 'narrationText', label: 'Narration', hint: 'Changing the words records the narration again and re-renders the clip on the next Run.', rows: 3 },
  { field: 'translationText', label: 'Translation (captions)', hint: 'Captions only: free.', rows: 2 },
  { field: 'visualPrompt', label: 'Keyframe prompt', hint: 'Takes effect when the keyframe is retaken.', rows: 5 },
  { field: 'motionPrompt', label: 'Motion prompt', hint: 'Takes effect when the clip is retaken.', rows: 4 },
];

function Details({ ctx, sceneId }: { ctx: FilmCtx; sceneId: string }) {
  const { film, canEdit } = ctx;
  const scene = film.project.scenes.find((s) => s.id === sceneId)! as unknown as Record<string, any>;
  const d = film.derived.scenes.find((s) => s.id === sceneId)!;
  const [open, setOpen] = useState(false);
  const [draft, setDraft] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const changed = Object.entries(draft).filter(([k, v]) => v !== (scene[k] ?? ''));
  const save = async () => {
    setBusy(true);
    try {
      const f = await api.patch(
        film.key,
        changed.map(([field, value]) => ({ target: 'scene', id: sceneId, field, value })),
      );
      ctx.setFilm(f);
      setDraft({});
      ctx.flash(`Saved as version ${f.storage?.version}.`);
    } catch (e) {
      ctx.flash((e as Error).message, 'error');
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="rounded-xl border border-[#E4E1DA]">
      <button className="flex w-full items-center justify-between px-4 py-3 text-left" onClick={() => setOpen(!open)} aria-expanded={open}>
        <span className="flex items-center gap-2 text-sm font-semibold">
          <Pencil className="h-4 w-4" /> Details: words and prompts
        </span>
        <span className="font-mono text-[11px] text-[#57534E]">
          clip target {d.clip.target} s{d.clip.duration ? ` · made ${d.clip.duration} s` : ''}
        </span>
      </button>
      {open && (
        <div className="flex flex-col gap-4 border-t border-[#E4E1DA] px-4 py-4">
          {EDITABLE.map((e) => (
            <label key={e.field} className="flex flex-col gap-1">
              <span className="text-sm font-semibold">{e.label}</span>
              {canEdit ? (
                <textarea
                  rows={e.rows}
                  value={draft[e.field] ?? scene[e.field] ?? ''}
                  onChange={(ev) => setDraft({ ...draft, [e.field]: ev.target.value })}
                  className="w-full rounded-lg border border-[#D6D3CD] px-3 py-2 text-sm leading-relaxed focus:border-[#18181B] focus:outline-none"
                />
              ) : (
                <p className="whitespace-pre-wrap text-sm text-[#57534E]">{scene[e.field] || '—'}</p>
              )}
              <span className="text-xs text-[#57534E]">{e.hint}</span>
            </label>
          ))}
          {canEdit && (
            <div className="flex items-center gap-2">
              <Button kind="dark" disabled={!changed.length} busy={busy} onClick={save}>
                Save {changed.length ? `${changed.length} change${changed.length > 1 ? 's' : ''}` : ''}
              </Button>
              {changed.length > 0 && (
                <Button kind="ghost" onClick={() => setDraft({})}>
                  Discard
                </Button>
              )}
              <span className="text-xs text-[#57534E]">Free. Every save is a new version you can restore.</span>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
