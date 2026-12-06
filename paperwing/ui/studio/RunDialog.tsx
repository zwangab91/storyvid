// Run: the one place money is spent. Each choice shows its estimate, what is marked for a retake, and the budget left,
// before one confirm. The run itself is the film's manifest in GitHub Actions (Paperwing's pipeline, unchanged).
import { Clapperboard, Images, Sparkles } from 'lucide-react';
import { useEffect, useState } from 'react';
import { api, money, type FilmPayload, type Job, type Plan } from './api';
import { Button, Label, Modal, Notice, Spinner, cx } from './ui';

type Kind = Plan['kind'];

const CHOICES: { kind: Kind; title: string; icon: typeof Images; what: string }[] = [
  {
    kind: 'pictures',
    title: 'Make pictures',
    icon: Images,
    what: 'Storyboard, narration, cast sheets, keyframes and music: Paperwing stages 01–03, plus the music. Then watch the film with stills before paying for clips.',
  },
  {
    kind: 'clips',
    title: 'Make clips',
    icon: Clapperboard,
    what: 'One clip per scene from its keyframe (Paperwing stage 04), then the film is rendered. Most of the cost.',
  },
  {
    kind: 'all',
    title: 'All the way',
    icon: Sparkles,
    what: "Paperwing's Auto Produce as it is: everything missing or marked, pictures and clips in one go.",
  },
];

export default function RunDialog({
  film,
  initial,
  onClose,
  onStarted,
}: {
  film: FilmPayload;
  initial: Kind;
  onClose: () => void;
  onStarted: (j: Job) => void;
}) {
  const [kind, setKind] = useState<Kind>(initial);
  const [plans, setPlans] = useState<Partial<Record<Kind, Plan>>>({});
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let alive = true;
    for (const c of CHOICES) {
      api
        .plan(film.key, c.kind)
        .then((p) => alive && setPlans((x) => ({ ...x, [c.kind]: p })))
        .catch((e) => alive && setError((e as Error).message));
    }
    return () => {
      alive = false;
    };
  }, [film.key]);

  const plan = plans[kind];
  const est = plan?.estimate?.usd ?? 0;
  const left = plan?.budgetLeft;
  const over = left !== null && left !== undefined && est > left;
  const nothing = plan?.estimate?.items?.[0]?.startsWith('nothing to make');
  const sceneNo = (id: string) => film.derived.scenes.find((s) => s.id === id)?.index ?? '?';

  return (
    <Modal title="Run" onClose={onClose} wide>
      <div className="flex flex-col gap-5">
        <div className="grid grid-cols-1 gap-3 md:grid-cols-3" role="radiogroup" aria-label="What to make">
          {CHOICES.map((c) => {
            const p = plans[c.kind];
            const Icon = c.icon;
            return (
              <button
                key={c.kind}
                role="radio"
                aria-checked={kind === c.kind}
                onClick={() => setKind(c.kind)}
                className={cx(
                  'flex flex-col gap-2 rounded-xl border bg-white p-4 text-left',
                  kind === c.kind ? 'border-[#18181B] ring-1 ring-[#18181B]' : 'border-[#E4E1DA] hover:border-[#A8A29E]',
                )}
              >
                <span className="flex items-center justify-between">
                  <span className="flex items-center gap-2 font-semibold">
                    <Icon className="h-4 w-4" /> {c.title}
                  </span>
                  <span className="font-mono text-sm">{p?.estimate ? `~${money(p.estimate.usd)}` : '…'}</span>
                </span>
                <span className="text-sm leading-snug text-[#57534E]">{c.what}</span>
              </button>
            );
          })}
        </div>

        {error && <Notice tone="error">{error}</Notice>}
        {!plan && !error && <Spinner label="Working out the estimate…" />}
        {plan && (
          <div className="grid grid-cols-1 gap-4 md:grid-cols-[3fr_2fr]">
            <div>
              <Label className="mb-2">This run would make</Label>
              <ul className="flex list-disc flex-col gap-1 pl-5 text-sm">
                {plan.estimate?.items.map((i) => <li key={i}>{i}</li>)}
              </ul>
              {plan.retakes.length > 0 && (
                <p className="mt-3 text-sm">
                  <strong>Retakes marked:</strong>{' '}
                  {plan.retakes.map((r) => `scene ${sceneNo(r.scene)} ${r.kind}`).join(', ')}. They are cleared first, so
                  the run makes new takes; the old ones stay in the film's versions.
                </p>
              )}
              {plan.estimate?.note && <p className="mt-2 text-xs text-[#57534E]">Estimate: {plan.estimate.note}.</p>}
            </div>
            <div className="rounded-xl border border-[#E4E1DA] bg-white p-4">
              <dl className="grid grid-cols-2 gap-y-1.5 font-mono text-sm">
                <dt className="text-[#57534E]">estimate</dt>
                <dd className="text-right font-semibold">~{money(est)}</dd>
                <dt className="text-[#57534E]">spent so far</dt>
                <dd className="text-right">{money(plan.spent)}</dd>
                <dt className="text-[#57534E]">budget</dt>
                <dd className="text-right">{money(plan.budget, 0)}</dd>
                <dt className="text-[#57534E]">left</dt>
                <dd className={cx('text-right', over && 'text-[#B92E20]')}>{money(left)}</dd>
              </dl>
              <p className="mt-3 text-xs leading-relaxed text-[#57534E]">
                The run stops starting paid calls at the budget or after {plan.minutes ?? '?'} min, saves what it made,
                and the next run continues. Runs in GitHub Actions on <code>{plan.manifest.path}</code>.
              </p>
            </div>
          </div>
        )}
        {plan?.activeRun && <Notice tone="warn">A run of this film is already {plan.activeRun.queued ? 'queued' : 'running'}. Wait for it to finish.</Notice>}
        {over && (
          <Notice tone="warn">
            The estimate is more than the budget left; the run stops at the budget and saves what it made. Raise
            <code> budget_usd</code> in the manifest to go further.
          </Notice>
        )}
        <div className="flex flex-wrap items-center justify-end gap-2">
          <Button kind="ghost" onClick={onClose}>
            Cancel
          </Button>
          <Button
            kind="primary"
            busy={busy}
            disabled={!plan || !!plan.activeRun || nothing}
            onClick={async () => {
              setBusy(true);
              setError(null);
              try {
                onStarted(await api.run(film.key, kind));
              } catch (e) {
                setError((e as Error).message);
              } finally {
                setBusy(false);
              }
            }}
          >
            {nothing ? 'Nothing to make' : est === 0 ? 'Start · no paid calls' : `Start · ~${money(est)}`}
          </Button>
        </div>
      </div>
    </Modal>
  );
}
