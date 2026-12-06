// Versions: the Golden Master (what people get), every version of the film with Restore, and experiments with their
// verdicts and Promote. Nothing is ever deleted.
import { Download, FlaskConical, Star } from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { go, href } from './App';
import { api, money, when, type HistoryEntry, type Master } from './api';
import type { FilmCtx } from './FilmPage';
import { Button, Label, Modal, Notice, Spinner, cx } from './ui';

export default function VersionsTab({ ctx }: { ctx: FilmCtx }) {
  const { film, canEdit, lib } = ctx;
  const st = film.storage;
  const [hist, setHist] = useState<HistoryEntry[] | null>(null);
  const [masters, setMasters] = useState<Master[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [publishing, setPublishing] = useState<number | null>(null);
  const [restoring, setRestoring] = useState<number | null>(null);
  const isExp = st?.area === 'experiments';

  const load = useCallback(async () => {
    try {
      const [h, m] = await Promise.all([api.history(film.key), isExp ? Promise.resolve({ masters: [] }) : api.masters(film.key)]);
      setHist([...h.versions].reverse());
      setMasters(m.masters);
    } catch (e) {
      setError((e as Error).message);
    }
  }, [film.key, isExp]);

  useEffect(() => {
    load();
  }, [load, st?.version]);

  if (!st) return <Notice>Versions are kept for films in the bucket.</Notice>;
  const mastered = new Map(masters.map((m) => [m.version, m]));
  const exps = lib.films.filter((f) => f.area === 'experiments' && f.origin === film.key);

  return (
    <div className="grid grid-cols-1 gap-6 xl:grid-cols-[3fr_2fr]">
      <section aria-label="History">
        <h2 className="mb-1 font-display text-2xl font-semibold">History</h2>
        <p className="mb-4 text-sm text-[#57534E]">
          Every run and every edit is a version. Restore makes an earlier one the newest again; nothing is lost.
        </p>
        {error && <Notice tone="error">{error}</Notice>}
        {!hist && !error && <Spinner />}
        {hist && (
          <ol className="flex flex-col divide-y divide-[#E4E1DA] rounded-xl border border-[#E4E1DA] bg-white">
            {hist.map((h) => {
              const m = mastered.get(h.version);
              const latest = h.version === st.version;
              return (
                <li key={h.version} className="flex flex-wrap items-center gap-x-4 gap-y-2 px-4 py-3">
                  <span className="w-10 font-mono text-sm font-semibold">v{h.version}</span>
                  <span className="min-w-0 flex-1">
                    <span className="block text-sm">
                      {h.what || 'saved'}
                      {latest && <span className="ml-2 rounded-full bg-[#F2F0EB] px-2 py-0.5 font-mono text-[11px]">latest</span>}
                      {m && (
                        <span className="ml-2 inline-flex items-center gap-1 rounded-full border border-[#E9D3A6] bg-[#FBF3E2] px-2 py-0.5 text-[11px] font-semibold text-[#6B4500]">
                          <Star className="h-3 w-3 fill-current" /> Golden Master {m.master}
                        </span>
                      )}
                      {h.verdict && <span className="ml-2 font-mono text-[11px] text-[#57534E]">verdict: {h.verdict}</span>}
                    </span>
                    <span className="block font-mono text-[11px] text-[#57534E]">
                      {when(h.saved)} · {h.by ?? '?'} · {h.clips ?? 0}/{h.beats ?? 0} clips · {money(h.usd)} spent
                    </span>
                  </span>
                  {canEdit && (
                    <span className="flex gap-2">
                      {!latest && (
                        <Button kind="secondary" onClick={() => setRestoring(h.version)}>
                          Restore
                        </Button>
                      )}
                      {!isExp && !m && (
                        <Button kind="ghost" onClick={() => setPublishing(h.version)}>
                          <Star className="h-4 w-4" /> Publish
                        </Button>
                      )}
                    </span>
                  )}
                </li>
              );
            })}
          </ol>
        )}
      </section>

      <div className="flex flex-col gap-6">
        {!isExp && (
          <section aria-label="Golden Master" className="rounded-2xl border border-[#E9D3A6] bg-[#FBF3E2] p-5">
            <div className="flex items-center gap-2">
              <Star className="h-5 w-5 fill-[#D99A1E] text-[#D99A1E]" />
              <h2 className="font-display text-2xl font-semibold">Golden Master</h2>
            </div>
            <p className="mt-1 text-sm text-[#5C3B00]">
              The version people get. Publishing keeps a copy of that version's rendered film that later runs cannot
              change.
            </p>
            {film.master ? (
              <div className="mt-4 rounded-xl border border-[#E9D3A6] bg-white p-4">
                <div className="flex flex-wrap items-baseline justify-between gap-2">
                  <strong className="text-lg">v{film.master.version}</strong>
                  <span className="font-mono text-xs text-[#57534E]">
                    published {when(film.master.saved)} · master {film.master.master}
                    {film.master.count && film.master.count > 1 ? ` of ${film.master.count}` : ''}
                  </span>
                </div>
                {film.master.note && <p className="mt-1 text-sm">“{film.master.note}”</p>}
                <div className="mt-3 flex flex-wrap gap-2">
                  {film.master.files?.map((f) => (
                    <a
                      key={f.name}
                      href={f.download}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-[#D6D3CD] px-3 py-1.5 text-sm font-semibold text-[#18181B] no-underline hover:border-[#18181B]"
                    >
                      <Download className="h-4 w-4" /> {f.name.split('.').pop()?.toUpperCase()}
                      {f.bytes ? ` · ${(f.bytes / 1e6).toFixed(0)} MB` : ''}
                    </a>
                  ))}
                </div>
                {film.master.version !== st.version && (
                  <p className="mt-3 text-sm text-[#5C3B00]">
                    The film is at v{st.version} now; people still get v{film.master.version} until you publish again.
                  </p>
                )}
              </div>
            ) : (
              <p className="mt-4 text-sm font-semibold text-[#5C3B00]">Not published yet.</p>
            )}
            {canEdit && (!film.master || film.master.version !== st.version) && (
              <div className="mt-4">
                <Button kind="dark" onClick={() => setPublishing(st.version)}>
                  <Star className="h-4 w-4" /> Publish v{st.version}…
                </Button>
              </div>
            )}
          </section>
        )}

        {isExp ? <ExperimentBox ctx={ctx} /> : (
          <section aria-label="Experiments" className="rounded-2xl border border-[#E4E1DA] bg-white p-5">
            <h2 className="font-display text-2xl font-semibold">Experiments</h2>
            <p className="mt-1 text-sm text-[#57534E]">
              Film-wide tests (a prompt, a setting) run beside the film. Compare, give a verdict, then promote one into
              the film as its next version.
            </p>
            {exps.length === 0 ? (
              <p className="mt-3 text-sm text-[#57534E]">
                None yet. An experiment starts from a run in GitHub Actions with <code>area: experiments</code>.
              </p>
            ) : (
              <ul className="mt-3 flex flex-col gap-2">
                {exps.map((e) => (
                  <li key={e.key}>
                    <a
                      href={href({ film: e.key, tab: 'scenes' })}
                      className="flex items-center justify-between gap-3 rounded-lg border border-[#E4E1DA] px-3 py-2 text-sm text-[#18181B] no-underline hover:border-[#18181B]"
                    >
                      <span className="flex min-w-0 items-center gap-2">
                        <FlaskConical className="h-4 w-4 shrink-0 text-[#9C8340]" />
                        <span className="truncate font-semibold">{e.film}</span>
                      </span>
                      <span className="shrink-0 font-mono text-[11px] text-[#57534E]">
                        {e.verdict ?? 'no verdict'} · v{e.version}
                      </span>
                    </a>
                    {e.note && <p className="mt-1 px-1 text-xs text-[#57534E]">{e.note}</p>}
                  </li>
                ))}
              </ul>
            )}
          </section>
        )}
      </div>

      {publishing !== null && (
        <PublishDialog
          ctx={ctx}
          version={publishing}
          onClose={() => setPublishing(null)}
          onDone={async () => {
            setPublishing(null);
            await ctx.reload();
            await load();
            ctx.onLibraryChanged();
          }}
        />
      )}
      {restoring !== null && (
        <Modal title={`Restore v${restoring}`} onClose={() => setRestoring(null)}>
          <p className="text-sm">
            v{restoring} becomes the newest version (v{st.version + 1}). v{st.version} stays in the history, so you can
            come back to it. The spend ledger is not changed.
          </p>
          <div className="mt-4 flex justify-end gap-2">
            <Button kind="ghost" onClick={() => setRestoring(null)}>
              Cancel
            </Button>
            <Button
              kind="dark"
              onClick={async () => {
                try {
                  const f = await api.restore(film.key, restoring);
                  ctx.setFilm(f);
                  setRestoring(null);
                  await ctx.reloadTakes();
                  ctx.flash(`Restored v${restoring} as v${f.version}.`);
                } catch (e) {
                  ctx.flash((e as Error).message, 'error');
                }
              }}
            >
              Restore as v{st.version + 1}
            </Button>
          </div>
        </Modal>
      )}
    </div>
  );
}

function PublishDialog({ ctx, version, onClose, onDone }: { ctx: FilmCtx; version: number; onClose: () => void; onDone: () => void }) {
  const { film } = ctx;
  const [note, setNote] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const c = film.review?.counts;
  const latest = version === film.storage?.version;
  const unreviewed = latest && c ? c.waiting + c.retake : 0;
  return (
    <Modal title={`Publish v${version} as the Golden Master`} onClose={onClose}>
      <div className="flex flex-col gap-3 text-sm">
        <p>People get this version's rendered film. A copy is kept that later runs cannot change.</p>
        {latest && film.derived.film.state === 'outdated' && (
          <Notice tone="warn">
            The rendered film is older than some of its scenes ({film.derived.film.reasons.slice(0, 2).join('; ')}). It is
            the render that is published; Run renders a new one.
          </Notice>
        )}
        {latest && film.derived.film.state === 'missing' && (
          <Notice tone="error">This version has no rendered film yet. Make clips renders it.</Notice>
        )}
        {unreviewed > 0 && (
          <Notice tone="warn">
            {unreviewed} scene{unreviewed > 1 ? 's are' : ' is'} not approved yet. You can still publish.
          </Notice>
        )}
        <label className="flex flex-col gap-1 font-semibold">
          Note (optional)
          <input
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder="e.g. first YouTube upload"
            className={cx('rounded-lg border border-[#D6D3CD] px-3 py-2 font-normal focus:border-[#18181B] focus:outline-none')}
          />
        </label>
        {error && <Notice tone="error">{error}</Notice>}
        <div className="flex justify-end gap-2">
          <Button kind="ghost" onClick={onClose}>
            Cancel
          </Button>
          <Button
            kind="dark"
            busy={busy}
            onClick={async () => {
              setBusy(true);
              setError(null);
              try {
                await api.publish(film.key, version, note);
                ctx.flash(`v${version} is the Golden Master.`);
                onDone();
              } catch (e) {
                setError((e as Error).message);
              } finally {
                setBusy(false);
              }
            }}
          >
            <Star className="h-4 w-4" /> Publish
          </Button>
        </div>
      </div>
    </Modal>
  );
}

function ExperimentBox({ ctx }: { ctx: FilmCtx }) {
  const { film, canEdit } = ctx;
  const st = film.storage!;
  const [note, setNote] = useState(st.note ?? '');
  const [busy, setBusy] = useState<string | null>(null);
  const [promoting, setPromoting] = useState(false);
  const mark = async (verdict: string | null) => {
    setBusy(verdict ?? 'note');
    try {
      ctx.setFilm(await api.mark(film.key, verdict, note));
      ctx.flash('Saved.');
      ctx.onLibraryChanged();
    } catch (e) {
      ctx.flash((e as Error).message, 'error');
    } finally {
      setBusy(null);
    }
  };
  return (
    <section aria-label="This experiment" className="rounded-2xl border border-[#D9C08C] bg-[#FBF3E2] p-5">
      <div className="flex items-center gap-2">
        <FlaskConical className="h-5 w-5 text-[#9C8340]" />
        <h2 className="font-display text-2xl font-semibold">This experiment</h2>
      </div>
      <p className="mt-1 text-sm text-[#5C3B00]">
        Started from {film.origin ?? 'a film'}
        {st.parent ? ` v${st.parent.version}` : ''}. The film is unchanged until you promote this into it.
      </p>
      <Label className="mb-1.5 mt-4">Verdict</Label>
      <div className="flex flex-wrap gap-2">
        {(['pass', 'unsure', 'fail'] as const).map((v) => (
          <Button key={v} kind={st.verdict === v ? 'dark' : 'secondary'} disabled={!canEdit} busy={busy === v} onClick={() => mark(v)}>
            {v === 'pass' ? 'Passes' : v === 'fail' ? 'Fails' : 'Unsure'}
          </Button>
        ))}
      </div>
      <label className="mt-3 flex flex-col gap-1 text-sm font-semibold">
        What it tries, and what you saw
        <textarea
          rows={3}
          value={note}
          disabled={!canEdit}
          onChange={(e) => setNote(e.target.value)}
          className="rounded-lg border border-[#D9C08C] bg-white px-3 py-2 font-normal focus:border-[#18181B] focus:outline-none"
        />
      </label>
      {canEdit && note !== (st.note ?? '') && (
        <div className="mt-2">
          <Button kind="secondary" busy={busy === 'note'} onClick={() => mark(st.verdict ?? null)}>
            Save note
          </Button>
        </div>
      )}
      {canEdit && film.origin && (
        <div className="mt-5 border-t border-[#E9D3A6] pt-4">
          <Button kind="dark" onClick={() => setPromoting(true)}>
            Promote into {film.origin}…
          </Button>
        </div>
      )}
      {promoting && (
        <Modal title={`Promote into ${film.origin}`} onClose={() => setPromoting(false)}>
          <p className="text-sm">
            This experiment's v{st.version} becomes the next version of {film.origin}. Its files are copied inside the
            bucket; nothing is generated or paid for, and the film's earlier versions stay restorable.
          </p>
          {st.verdict !== 'pass' && (
            <div className="mt-3">
              <Notice tone="warn">Its verdict is {st.verdict ?? 'not given'}, not “passes”.</Notice>
            </div>
          )}
          <div className="mt-4 flex justify-end gap-2">
            <Button kind="ghost" onClick={() => setPromoting(false)}>
              Cancel
            </Button>
            <Button
              kind="dark"
              onClick={async () => {
                try {
                  const r = await api.promote(film.key);
                  ctx.onLibraryChanged();
                  ctx.flash(`Promoted: ${r.key} v${r.version}.`);
                  go({ film: r.key, tab: 'versions' });
                } catch (e) {
                  ctx.flash((e as Error).message, 'error');
                }
              }}
            >
              Promote
            </Button>
          </div>
        </Modal>
      )}
    </section>
  );
}
