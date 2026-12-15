// The versions page: between the Library (Paperwing's gallery) and a story's pipeline. A film's versions are the ones
// someone meant to keep: the Drive panel's Sync (cloudArchive.ts) or Save Version here, a pipeline run's end, a
// restore, a promotion (docs/STORAGE.md). Changes not saved yet are the film's draft (projectStorage.ts).
//
// The page draws the story as a tree, newest first (layout() below):
//   the film's line      its versions on one rail: the film has one current state, its latest version.
//   the draft            unsaved changes, on top, joined (dashed) to the version they started from.
//   experiments          runs that tried a change, each branching off the version it started from, and off another
//                        experiment when it started from one (a /goal session's explorations, side by side). An
//                        experiment is one row (its newest version); Show its versions draws each of its versions as a
//                        row of its own down its line, newest first.
//   chips                "promoted from experiment X" on a version an experiment became, "promoted as version N" on
//                        the experiment, "from version N" on a version whose content started from an older one
//                        (Continue from, or saved over a newer version). Each jumps to the row it names.
// Rows open what they show:
//   Continue editing /    the film's draft, or its latest version, to keep working on.
//   Open latest version
//   a saved version       opens read-only; the banner over the pipeline (VersionBanner) offers "Continue from this
//                         version", which starts a draft from it (POST /api/ui/continue); Save Version then makes it
//                         the newest.
//   an experiment         its newest version, or any of its versions from its row, opens read-only; Promote makes
//                         its newest version the film's next version (POST
//                         /api/projects/exp~<name>/promote), after asking. A promotion replaces the film with what the
//                         experiment made (there is no merge): the question says which saved versions it does not have.
//                         Once the film has what it holds (`promoted`), the row says Promoted: the server refuses a copy.
//
// App.tsx is patched in plugin.ts to render this page and the banner, and to call useStoryvidNav.
import {
  ArrowLeft,
  ArrowRight,
  Check,
  ChevronDown,
  ChevronRight,
  ExternalLink,
  FlaskConical,
  GitBranch,
  GitMerge,
  Loader2,
  PencilLine,
  RotateCcw,
  Save,
  ScanEye,
  Trash2,
} from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { FilmThumb, filmMedia, storyCover } from './FilmThumb';
import type { StageId, StoryProject } from '../upstream/src/types/studio';
import { hashKey, setHashKey } from './nav';
import {
  adoptProject,
  continueFrom,
  discardDraft,
  retrySave,
  saveVersion,
  settle,
  useRefusedEdit,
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
  verdictBy?: string; // who recorded the verdict: the owner's account, or "Claude, dispatched by ..."
  // an experiment's verdict stays on its later versions: those carry no verdict of their own, only the version it was
  // given on (and an experiment whose newest version is newer says which version its verdict judged)
  verdictOn?: number;
  note?: string;
  check?: string; // the automatic review's summary (paperwing/review.py), when the version has one for its clips
  scores?: string; // its 1-5 score per evaluation dimension: "identity=4,correctness=2,..."
  judge?: string; // the film judge's eight 1-5 scores, "identity=4,coherence=3,..."; the long-film bar is 4 on all eight
  restoredFrom?: string | number; // its content started from this older version (Continue from)
  basedOn?: string | number; // its changes were made on this version, though a newer one had been saved
  parent?: string; // where it came from: films/<id>@N (the one before) or experiments/<id>@N (a promotion)
}

interface Ref {
  area?: string | null;
  film?: string | null;
  version?: number | string | null;
}

interface Experiment extends VersionRow {
  key: string;
  film: string;
  versions: number;
  from?: Ref; // the version it started from: of this film, or of another experiment of this film
  promotedAs?: { version: number; from: number | string }[]; // film versions it became
  promoted?: number | null; // the film version that already is its latest: nothing new to promote
  history?: VersionRow[]; // each of its versions, newest first: a row each on its line while it is unfolded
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
  if (by === 'workflow' || by.startsWith('GitHub Actions') || by.startsWith('Cloud Run')) return 'Pipeline run';
  return by.charAt(0).toUpperCase() + by.slice(1);
}

/** A version's content started from an older version than the one before it: Continue from, or changes saved over a
 *  newer version. */
function origin(r: VersionRow): number | null {
  const o = Number(r.restoredFrom ?? r.basedOn ?? 0);
  return o > 0 && o < r.version - 1 ? o : null;
}

/** An experiment's version a film version was promoted from (its parent, experiments/<id>@N). */
function promotedFrom(r: VersionRow): { film: string; version: number } | null {
  const m = /^experiments\/([^@]+)@(\d+)$/.exec(r.parent || '');
  return m ? { film: m[1], version: Number(m[2]) } : null;
}

/** Under a version's title: what changed (a named version's title is its name, so who saved it goes first). The
 *  "from version N" or "promoted from experiments/X@N" the studio writes in front is shown as a chip instead. */
function detail(r: VersionRow): string {
  const what = (r.what || '')
    .replace(/^(from|on) version \d+[;:]\s*/, '')
    .replace(/^promoted from experiments\/[^@\s]+@\d+[;:]?\s*/, '');
  const o = Number(r.restoredFrom ?? 0);
  if (!what && o) return `Version ${o} as it was`;
  if (!r.label) return what;
  return [who(r.by), what].filter(Boolean).join(': ');
}

// ------------------------------------------------------------------ the tree
// Rows newest first: the draft, then each version followed by the experiments that started from it (each followed by
// the experiments that started from it). Each row has a dot on a lane (the film's line is lane 0; an experiment sits
// one lane right of what it started from) and the segments of the lines that cross it. A line joins a row to the row
// it came from, down the upper row's lane, and turns into the lower row's dot with an elbow.
type Node =
  | { kind: 'draft'; id: string; d: DraftRow }
  | { kind: 'version'; id: string; r: VersionRow }
  | { kind: 'exp'; id: string; e: Experiment }
  | { kind: 'step'; id: string; e: Experiment; r: VersionRow; newest: boolean }; // one version of an unfolded experiment

type Seg =
  | { kind: 'through' | 'top' | 'bottom'; lane: number; dashed?: boolean }
  | { kind: 'elbow'; from: number; to: number; dashed?: boolean };

interface Layout {
  nodes: Node[];
  dots: number[];
  segs: Seg[][];
  lanes: number;
}

const versionId = (n: number | string) => `version-${n}`;
const expId = (film: string) => `experiment-${film}`;
const stepId = (film: string, n: number | string) => `experiment-${film}-version-${n}`;

/** `unfolded`: the experiments whose versions are drawn as rows of their own, newest first, down the experiment's
 *  lane under its row (an experiment started from one of them branches off that row). */
function layout(data: VersionsAnswer, unfolded: Set<string>): Layout {
  const nodes: Node[] = [];
  const dots: number[] = [];
  const edges: { from: number; to: number; lane: number; dashed?: boolean }[] = [];
  const byFilm = new Map(data.experiments.map((e) => [e.film, e]));
  const numbers = new Set(data.versions.map((v) => v.version));
  const oldest = data.versions.length ? data.versions[data.versions.length - 1].version : 0;
  const kids = new Map<string, Experiment[]>();
  for (const e of data.experiments) {
    const f = e.from || {};
    const k =
      f.area === 'experiments' && f.film && f.film !== e.film && byFilm.has(f.film)
        ? `e:${f.film}`
        : `v:${numbers.has(Number(f.version)) ? Number(f.version) : oldest}`;
    kids.set(k, [...(kids.get(k) ?? []), e]);
  }

  if (data.draft) {
    nodes.push({ kind: 'draft', id: 'draft', d: data.draft });
    dots.push(0);
  }
  const attach = (parent: number, list: Experiment[], seen: Set<string>) => {
    for (const e of list) {
      if (seen.has(e.film)) continue;
      const i = nodes.length;
      nodes.push({ kind: 'exp', id: expId(e.film), e });
      dots.push(dots[parent] + 1);
      edges.push({ from: parent, to: i, lane: dots[parent] });
      const inner = new Set([...seen, e.film]);
      const sub = kids.get(`e:${e.film}`) ?? [];
      const steps = unfolded.has(e.film) ? e.history ?? [] : [];
      const at = (c: Experiment) => steps.findIndex((h) => Number(h.version) === Number(c.from?.version));
      attach(i, sub.filter((c) => at(c) < 0), inner); // folded, or started from a version not listed
      let above = i;
      steps.forEach((r, j) => {
        const k = nodes.length;
        nodes.push({ kind: 'step', id: stepId(e.film, r.version), e, r, newest: j === 0 });
        dots.push(dots[i]);
        edges.push({ from: above, to: k, lane: dots[i] });
        above = k;
        attach(k, sub.filter((c) => at(c) === j), inner);
      });
    }
  };
  const branch = (parent: number, k: string, seen: Set<string>) => attach(parent, kids.get(k) ?? [], seen);
  let prev = -1;
  for (const r of data.versions) {
    const i = nodes.length;
    nodes.push({ kind: 'version', id: versionId(r.version), r });
    dots.push(0);
    if (prev >= 0) edges.push({ from: prev, to: i, lane: 0 });
    prev = i;
    branch(i, `v:${r.version}`, new Set());
  }

  if (data.draft) {
    // joined to the version it started from; past newer versions, on a lane right of everything it passes
    let b = nodes.findIndex((n) => n.kind === 'version' && n.r.version === Number(data.draft!.base));
    if (b < 0) b = nodes.findIndex((n) => n.kind === 'version');
    if (b > 1) dots[0] = 1 + Math.max(0, ...dots.slice(1, b));
    if (b > 0) edges.push({ from: 0, to: b, lane: dots[0], dashed: true });
  }

  const segs: Seg[][] = nodes.map(() => []);
  for (const { from: i, to: j, lane, dashed } of edges) {
    segs[i].push({ kind: 'bottom', lane, dashed });
    for (let k = i + 1; k < j; k++) segs[k].push({ kind: 'through', lane, dashed });
    segs[j].push(dots[j] === lane ? { kind: 'top', lane, dashed } : { kind: 'elbow', from: lane, to: dots[j], dashed });
  }
  return { nodes, dots, segs, lanes: Math.max(0, ...dots) + 1 };
}

const LANE = 22; // px between lanes
const DOT_Y = 30; // px from a row's top to its dot, level with the row's first line
const laneX = (lane: number) => 18 + lane * LANE;

type DotKind = 'latest' | 'version' | 'draft' | 'step' | { verdict?: string };

function Rail({ segs, lane, dot }: { segs: Seg[]; lane: number; dot: DotKind }) {
  const line = (s: Seg) => ({
    stroke: s.dashed ? '#D97706' : '#A8A29E',
    strokeWidth: s.kind !== 'elbow' && 'lane' in s && s.lane === 0 && !s.dashed ? 2 : 1.5,
    strokeDasharray: s.dashed ? '4 3' : undefined,
    fill: 'none',
  });
  const cx = laneX(lane);
  return (
    <svg className="absolute inset-0 h-full w-full overflow-visible" aria-hidden="true">
      {segs.map((s, i) => {
        if (s.kind === 'elbow') {
          const a = laneX(s.from);
          const d = laneX(s.to);
          const dir = d > a ? 1 : -1;
          return (
            <path key={i} d={`M ${a} 0 L ${a} ${DOT_Y - 10} Q ${a} ${DOT_Y} ${a + dir * 10} ${DOT_Y} L ${d} ${DOT_Y}`} {...line(s)} />
          );
        }
        const x = laneX(s.lane);
        const [y1, y2] = s.kind === 'through' ? ['0', '100%'] : s.kind === 'top' ? ['0', String(DOT_Y)] : [String(DOT_Y), '100%'];
        return <line key={i} x1={x} x2={x} y1={y1} y2={y2} {...line(s)} />;
      })}
      {dot === 'latest' ? (
        <circle cx={cx} cy={DOT_Y} r={6.5} fill="#D63A2A" stroke="#fff" strokeWidth={2.5} />
      ) : dot === 'version' ? (
        <circle cx={cx} cy={DOT_Y} r={5.5} fill="#18181B" stroke="#fff" strokeWidth={2.5} />
      ) : dot === 'draft' ? (
        <circle cx={cx} cy={DOT_Y} r={6} fill="#FFFBEB" stroke="#D97706" strokeWidth={2} strokeDasharray="3 2" />
      ) : dot === 'step' ? (
        <circle cx={cx} cy={DOT_Y} r={4} fill="#57534E" stroke="#fff" strokeWidth={2} />
      ) : (
        <circle
          cx={cx}
          cy={DOT_Y}
          r={5}
          fill="#fff"
          stroke={dot.verdict === 'pass' ? '#2B7A4B' : dot.verdict === 'fail' ? '#D63A2A' : '#57534E'}
          strokeWidth={2}
        />
      )}
    </svg>
  );
}

/** The film version an experiment's line starts from (through the experiments it started from). */
function rootVersion(e: Experiment, all: Experiment[]): number | null {
  const seen = new Set<string>();
  let cur: Experiment | undefined = e;
  while (cur && !seen.has(cur.film)) {
    seen.add(cur.film);
    const f: Ref = cur.from || {};
    if (f.area === 'films') return Number(f.version) || null;
    cur = all.find((x) => x.film === f.film);
  }
  return null;
}

function Chip({ icon, text, title, onClick }: { icon: 'branch' | 'merge'; text: string; title: string; onClick: () => void }) {
  const Icon = icon === 'merge' ? GitMerge : GitBranch;
  return (
    <button
      type="button"
      onClick={onClick}
      title={title}
      className="inline-flex max-w-full items-center gap-1 rounded-full border border-[#E4E1DA] bg-white px-2 py-0.5 font-mono text-[11px] text-[#57534E] hover:border-[#18181B]/30 hover:text-[#18181B] cursor-pointer"
    >
      <Icon className="h-3 w-3 shrink-0" />
      <span className="truncate">{text}</span>
    </button>
  );
}

/** Who recorded a verdict, for its badge: "Claude" for one Claude recorded, else the account's name. */
function verdictWho(by?: string): string {
  if (!by) return '';
  if (/^claude\b/i.test(by)) return 'Claude';
  return by.replace(/ via GitHub Actions$/, '');
}

/** The automatic review's summary under a version: free frame checks and, when asked for, a Gemini judge. It is not a
 *  verdict: the owner (or Claude, marked as such) records those. */
function CheckLine({ text, scores }: { text?: string; scores?: string }) {
  if (!text && !scores) return null;
  const chips = (scores || '')
    .split(',')
    .map((x) => x.split('='))
    .filter(([k, v]) => k && Number(v) >= 1);
  return (
    <div className="space-y-1">
      {text && (
        <p className="flex items-start gap-1.5 text-[12px] text-[#57534E]" title={`Automatic check: ${text}`}>
          <ScanEye className="mt-0.5 h-3.5 w-3.5 shrink-0" />
          <span className="line-clamp-2">
            <span className="font-medium">Automatic check:</span> {text}
          </span>
        </p>
      )}
      {chips.length > 0 && (
        <div className="flex flex-wrap gap-1 pl-5" title="Automatic scores, 1 (poor) to 5 (excellent)">
          {chips.map(([k, v]) => {
            const n = Number(v);
            const cls =
              n >= 4
                ? 'border-[#2B7A4B]/30 bg-[#2B7A4B]/10 text-[#2B7A4B]'
                : n <= 2
                  ? 'border-[#D63A2A]/30 bg-[#D63A2A]/10 text-[#D63A2A]'
                  : 'border-[#57534E]/30 bg-[#F2F0EB] text-[#57534E]';
            return (
              <span key={k} className={`rounded border px-1.5 py-px font-mono text-[10px] tabular-nums ${cls}`}>
                {k} {n}
              </span>
            );
          })}
        </div>
      )}
    </div>
  );
}

/** The film judge's eight scores (`judge`): the long-film bar is 4 or more on every one of them (32 of 40). */
const JUDGE_DIMS = ['identity', 'coherence', 'style', 'engaging', 'aesthetics', 'music', 'narration', 'match'];

function judgeOf(judge?: string): { dims: [string, number][]; total: number } | null {
  const m = new Map((judge || '').split(',').map((x) => x.split('=') as [string, string]));
  const dims = JUDGE_DIMS.map((k) => [k, Number(m.get(k))] as [string, number]);
  if (dims.some(([, n]) => !(n >= 1 && n <= 5))) return null;
  return { dims, total: dims.reduce((s, [, n]) => s + n, 0) };
}

function cellCls(n: number): string {
  return n >= 4 ? 'bg-[#2B7A4B]' : n <= 2 ? 'bg-[#D63A2A]' : 'bg-[#C9C4B8]';
}

/** One row's film-judge scores as chips: on a version's own row, under its automatic check. */
function JudgeLine({ judge }: { judge?: string }) {
  const j = judgeOf(judge);
  if (!j) return null;
  const meets = j.dims.every(([, n]) => n >= 4);
  return (
    <div className="flex flex-wrap items-center gap-1 pl-5" title="The film judge's scores, 1 (poor) to 5 (excellent); the bar is 4 on all eight">
      <span className={`font-mono text-[10px] font-medium ${meets ? 'text-[#2B7A4B]' : 'text-[#57534E]'}`}>
        film judge {j.total}/40{meets ? ' · meets the bar' : ''}
      </span>
      {j.dims.map(([k, n]) => (
        <span key={k} className="inline-flex items-center gap-0.5 font-mono text-[10px] text-[#57534E] tabular-nums">
          <span className={`inline-block h-2 w-2 rounded-sm ${cellCls(n)}`} />
          {k} {n}
        </span>
      ))}
    </div>
  );
}

/** An experiment's rounds, oldest first: each version a run reviewed (its film-judge scores), so the progression of
 * the scores shows on its row without unfolding it. A version only marked or with clips put back has no new review. */
function Rounds({ rows, onPick }: { rows: VersionRow[]; onPick: () => void }) {
  let prev = '';
  const rounds = [...rows]
    .reverse()
    .map((r) => ({ r, j: judgeOf(r.judge) }))
    .filter(({ r, j }) => {
      if (!j) return false;
      // a version a run reviewed is a round; one that carries the review before it (a verdict marked) is not
      if (!/automatic check/i.test(r.what || '') && r.judge === prev) return false;
      prev = r.judge || '';
      return true;
    });
  if (rounds.length === 0) return null;
  return (
    <div className="space-y-1 pl-5">
      <p className="text-[11px] text-[#57534E]">
        <span className="font-medium">Film judge by round</span> · the bar is 4 on all eight (32 of 40)
      </p>
      <div className="flex flex-wrap gap-1">
        {rounds.map(({ r, j }) => {
          const meets = j!.dims.every(([, n]) => n >= 4);
          return (
            <button
              key={r.version}
              type="button"
              onClick={onPick}
              title={`Version ${r.version}: ${j!.dims.map(([k, n]) => `${k} ${n}`).join(', ')} = ${j!.total}/40${
                r.note ? ` · ${r.note}` : ''
              }`}
              className={`flex cursor-pointer flex-col items-center gap-0.5 rounded border px-1.5 py-1 hover:bg-[#F2F0EB] ${
                meets ? 'border-[#2B7A4B]/40 bg-[#2B7A4B]/5' : 'border-[#E4E1DA] bg-white'
              }`}
            >
              <span className="font-mono text-[10px] text-[#57534E]">v{r.version}</span>
              <span className="flex gap-px">
                {j!.dims.map(([k, n]) => (
                  <span key={k} className={`inline-block h-2.5 w-1.5 rounded-[1px] ${cellCls(n)}`} />
                ))}
              </span>
              <span className={`font-mono text-[11px] font-semibold tabular-nums ${meets ? 'text-[#2B7A4B]' : 'text-[#18181B]'}`}>
                {j!.total}
              </span>
            </button>
          );
        })}
      </div>
    </div>
  );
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

interface PageProps {
  project: StoryProject;
  onBack: () => void;
  onOpen: (project: StoryProject, stage?: StageId) => void;
  onReplace: (project: StoryProject) => void; // a new copy of the story, staying on this page
}

export function VersionsPage({ project, onBack, onOpen, onReplace }: PageProps) {
  const p = project as StoryvidProject;
  const s = p.storyvidStorage;
  // The page shows the story's film (App.tsx hands it the Library's entry, and puts the film back on screen first):
  // the save state of a visit (an older version, an experiment) is not the film's.
  const state = useSaveState(p.id);
  const live = state?.visit ? undefined : state;
  const key = live?.key ?? s?.key ?? null;
  const filmKey = key?.startsWith('exp~') ? null : key;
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
      const film = data?.film;
      const last = data?.latest ?? 0;
      const root = data ? rootVersion(e, data.experiments) : null;
      const lines = [`Make experiment “${e.film}” (its version ${e.version}) the next version of ${film}, version ${last + 1}?`];
      if (root && root < last)
        lines.push(
          `It started from version ${root}. ${last - root === 1 ? `Version ${last} was` : `Versions ${root + 1}–${last} were`} saved since and ` +
            'are not in it: the film becomes exactly what the experiment made (nothing is merged).'
        );
      lines.push('The film keeps every version it has; this adds one on top.');
      if (!window.confirm(lines.join('\n\n'))) return;
      await settle(p.id);
      await api(`/api/projects/${encodeURIComponent(e.key)}/promote`, {});
      await refresh();
      setFlashNext('latest');
    });

  // A chip jumps to the row it names, which lights up for a moment.
  const [flash, setFlash] = useState('');
  const [flashNext, setFlashNext] = useState('');
  const goto = (id: string) => {
    const el = document.getElementById(id);
    if (!el) return;
    el.scrollIntoView({ behavior: 'smooth', block: 'center' });
    setFlash(id);
    window.setTimeout(() => setFlash((f) => (f === id ? '' : f)), 1600);
  };
  useEffect(() => {
    if (!data || !flashNext) return;
    setFlashNext('');
    window.setTimeout(() => goto(versionId(data.latest)), 50);
  }, [data, flashNext]);

  const latest = data?.latest ?? s?.latest ?? 0;
  const img = storyCover(project);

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
          </div>
        </div>

        {/* The cover plays the film, as the Library's cards do (no Preview button: the owner's choice) */}
        <div className="lg:col-span-5 lg:self-center">
          <div className="overflow-hidden rounded-2xl border border-[#E4E1DA] bg-white">
            {img || filmMedia(project) ? (
              <FilmThumb
                project={project}
                cover={img}
                alt={`${project.title} tissue-paper collage artwork`}
                frame=""
                onNoFilm={() => void openVersion(null, 'screening')}
                onOpenPipeline={() => void openVersion(null)}
              />
            ) : (
              <div className="flex aspect-video items-center justify-center bg-[#F2F0EB] font-display text-lg text-[#57534E]">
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
            <p className="max-w-3xl text-sm text-[#57534E]">
              The film’s own line, newest first: a version is kept when you Sync (or Save Version here) and when a pipeline
              run finishes. Experiments branch off the version they started from; promoting one makes it the film’s next
              version. Saved versions open read-only; continue from one to keep working on it.
            </p>
          </div>
          <span className="font-mono text-xs text-[#57534E] tabular-nums">
            {filmKey
              ? data
                ? [
                    `${data.versions.length} version${data.versions.length === 1 ? '' : 's'}`,
                    data.experiments.length
                      ? `${data.experiments.length} experiment${data.experiments.length === 1 ? '' : 's'}`
                      : '',
                  ]
                    .filter(Boolean)
                    .join(' · ')
                : ''
              : 'not saved yet'}
          </span>
        </div>

        {!filmKey ? (
          <div className="rounded-2xl border border-dashed border-[#E4E1DA] bg-white px-6 py-10 text-center">
            <p className="font-display text-lg text-[#18181B]">No versions yet</p>
            <p className="mt-1 text-sm text-[#57534E]">
              This story is as Paperwing ships it. Your first change keeps it in Google Cloud, as version 1 with your change
              as its draft.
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
          <Tree
            data={data}
            canEdit={Boolean(s?.canEdit)}
            busy={busy}
            flash={flash}
            goto={goto}
            onOpen={(version, key) => void openVersion(version, undefined, key)}
            onDiscard={() => void discard()}
            onSave={() => void saveDraft()}
            onPromote={(e) => void promote(e)}
          />
        )}
      </section>
    </main>
  );
}

interface TreeProps {
  data: VersionsAnswer;
  canEdit: boolean;
  busy: string;
  flash: string;
  goto: (id: string) => void;
  onOpen: (version: number | null, key?: string) => void;
  onDiscard: () => void;
  onSave: () => void;
  onPromote: (e: Experiment) => void;
}

/** The story's versions and experiments as a tree (layout() above). */
function Tree({ data, canEdit, busy, flash, goto, onOpen, onDiscard, onSave, onPromote }: TreeProps) {
  // an experiment is one row, as on Kuafu's page; Show its versions draws each of its versions as a row of its own
  const [unfolded, setUnfolded] = useState<Set<string>>(() => new Set());
  const fold = (film: string) =>
    setUnfolded((u) => {
      const n = new Set(u);
      if (n.has(film)) n.delete(film);
      else n.add(film);
      return n;
    });
  const { nodes, dots, segs, lanes } = layout(data, unfolded);
  const gutter = laneX(lanes - 1) + 18;
  const spin = <Loader2 className="h-3.5 w-3.5 animate-spin" />;
  const fromChip = (f: Ref | undefined) => {
    if (!f?.area) return null;
    if (f.area === 'experiments' && f.film)
      return (
        <Chip
          icon="branch"
          text={`from experiment ${f.film}${f.version ? ` (version ${f.version})` : ''}`}
          title="Started from what that experiment made"
          onClick={() => goto(expId(f.film!))}
        />
      );
    if (f.version)
      return (
        <Chip
          icon="branch"
          text={`from version ${f.version}`}
          title={`Started from version ${f.version} of ${data.film}`}
          onClick={() => goto(versionId(f.version!))}
        />
      );
    return null;
  };

  return (
    <div className="overflow-hidden rounded-2xl border border-[#E4E1DA] bg-white">
      <div className="flex flex-wrap items-center gap-x-5 gap-y-1 border-b border-[#E4E1DA] bg-[#FAFAF8] px-5 py-2.5 font-mono text-[11px] text-[#57534E]">
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-full bg-[#18181B]" />
          saved version
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-full bg-[#D63A2A]" />
          latest
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-full border-2 border-[#57534E] bg-white" />
          experiment (a run that tried a change)
        </span>
        {data.draft && (
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full border-2 border-dashed border-[#D97706] bg-[#FFFBEB]" />
            unsaved changes
          </span>
        )}
      </div>
      {nodes.map((n, i) => {
        const latestRow = n.kind === 'version' && n.r.version === data.latest;
        const bg =
          flash === n.id
            ? 'bg-[#FEF3C7]'
            : n.kind === 'draft'
              ? 'bg-[#FFFBEB]'
              : latestRow && !data.draft
                ? 'bg-[#FAFAF8]'
                : 'bg-white';
        const dot: DotKind =
          n.kind === 'draft'
            ? 'draft'
            : n.kind === 'exp'
              ? { verdict: n.e.verdict }
              : n.kind === 'step'
                ? 'step'
                : latestRow
                  ? 'latest'
                  : 'version';
        const step = n.kind === 'step';
        return (
          <article key={n.id} id={n.id} className={`flex scroll-mt-24 transition-colors duration-500 ${bg}`}>
            <div className="relative shrink-0 self-stretch" style={{ width: gutter }}>
              <Rail segs={segs[i]} lane={dots[i]} dot={dot} />
            </div>
            <div
              className={`flex min-w-0 flex-1 flex-col gap-3 pr-5 sm:flex-row sm:items-center ${step ? 'py-2.5' : 'py-4'} ${
                i ? `border-t ${step ? 'border-dashed border-[#EDEBE6]' : 'border-[#E4E1DA]'}` : ''
              }`}
            >
              {n.kind === 'draft' ? (
                <>
                  <div className="flex w-14 shrink-0 flex-col items-start">
                    <PencilLine className="h-5 w-5 text-[#B45309]" />
                    <span className="font-mono text-[10px] font-medium uppercase tracking-wide text-[#B45309]">Draft</span>
                  </div>
                  <div className="min-w-0 flex-1 space-y-1">
                    <div className="flex flex-wrap items-baseline gap-x-3 gap-y-0.5">
                      <h3 className="font-sans text-sm font-semibold text-[#18181B]">Unsaved changes</h3>
                      <span className="text-xs text-[#57534E] tabular-nums">{when(n.d.saved)}</span>
                    </div>
                    <p className="truncate text-[13px] text-[#57534E]" title={n.d.what}>
                      {n.d.what}
                    </p>
                    <p className="font-mono text-[11px] text-[#57534E] tabular-nums">
                      on version {n.d.base}
                      {n.d.stale && <span className="text-[#B45309]"> · version {data.latest} was saved since</span>}
                      {' · '}kept automatically, not a version until you save it
                    </p>
                  </div>
                  <div className="flex shrink-0 flex-wrap items-center gap-2">
                    {canEdit && (
                      <>
                        <button type="button" disabled={Boolean(busy)} onClick={onDiscard} className={LIGHT}>
                          {busy === 'discard' ? spin : <Trash2 className="h-3.5 w-3.5" />}
                          Discard
                        </button>
                        <button type="button" disabled={Boolean(busy)} onClick={onSave} className={LIGHT}>
                          {busy === 'save' ? spin : <Save className="h-3.5 w-3.5" />}
                          Save Version
                        </button>
                      </>
                    )}
                    <button type="button" disabled={Boolean(busy)} onClick={() => onOpen(null)} className={DARK}>
                      {busy === 'open-latest' && spin}
                      Continue Editing
                      <ArrowRight className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </>
              ) : n.kind === 'version' ? (
                (() => {
                  const r = n.r;
                  const editable = latestRow && !data.draft;
                  const o = origin(r);
                  const pf = promotedFrom(r);
                  return (
                    <>
                      <div className="flex w-14 shrink-0 flex-col items-start">
                        <span className="font-mono text-lg font-semibold tabular-nums text-[#18181B]">{r.version}</span>
                        {latestRow && (
                          <span className="font-mono text-[10px] font-medium uppercase tracking-wide text-[#D63A2A]">Latest</span>
                        )}
                      </div>
                      <div className="min-w-0 flex-1 space-y-1">
                        <div className="flex flex-wrap items-baseline gap-x-3 gap-y-0.5">
                          <h3 className="font-sans text-sm font-semibold text-[#18181B]">{r.label || who(r.by) || 'Saved'}</h3>
                          <span className="text-xs text-[#57534E] tabular-nums">{when(r.saved)}</span>
                        </div>
                        {(pf || o) && (
                          <div className="flex flex-wrap items-center gap-1.5">
                            {pf && (
                              <Chip
                                icon="merge"
                                text={`promoted from experiment ${pf.film} (version ${pf.version})`}
                                title="This version is what that experiment made"
                                onClick={() => goto(expId(pf.film))}
                              />
                            )}
                            {o && (
                              <Chip
                                icon="branch"
                                text={`from version ${o}`}
                                title={`Its content started from version ${o}; ${
                                  r.version - o === 2 ? `version ${o + 1} is` : `versions ${o + 1}–${r.version - 1} are`
                                } not in it`}
                                onClick={() => goto(versionId(o))}
                              />
                            )}
                          </div>
                        )}
                        {detail(r) && (
                          <p className="truncate text-[13px] text-[#57534E]" title={r.what}>
                            {detail(r)}
                          </p>
                        )}
                        <CheckLine text={r.check} scores={r.scores} />
                        <JudgeLine judge={r.judge} />
                        <p className="font-mono text-[11px] text-[#57534E] tabular-nums">
                          {r.beats ?? 0} scenes · {r.clips ?? 0}/{r.beats ?? 0} clips · {money(r.usd)} spent so far
                          {r.link && (
                            <>
                              {' · '}
                              <a
                                href={r.link}
                                target="_blank"
                                rel="noreferrer"
                                className="inline-flex items-center gap-0.5 underline hover:text-[#18181B]"
                              >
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
                          onClick={() => onOpen(editable ? null : r.version)}
                          className={editable ? DARK : LIGHT}
                        >
                          {busy === `open-${editable ? 'latest' : r.version}` && spin}
                          {editable ? 'Open' : 'Open read-only'}
                          <ArrowRight className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </>
                  );
                })()
              ) : n.kind === 'step' ? (
                (() => {
                  const r = n.r;
                  const v = r.verdict ? VERDICT[r.verdict] : undefined;
                  const text = r.note || detail(r);
                  return (
                    <>
                      <div className="flex w-14 shrink-0 flex-col items-start">
                        <span
                          className="font-mono text-sm font-semibold tabular-nums text-[#57534E]"
                          title={`Version ${r.version} of experiment ${n.e.film}`}
                        >
                          {r.version}
                        </span>
                        {n.newest && (
                          <span className="font-mono text-[10px] font-medium uppercase tracking-wide text-[#57534E]">Newest</span>
                        )}
                      </div>
                      <div className="min-w-0 flex-1 space-y-1">
                        <div className="flex flex-wrap items-center gap-x-3 gap-y-0.5">
                          <h3 className="font-sans text-[13px] font-medium text-[#18181B]">{r.label || who(r.by) || 'Saved'}</h3>
                          {v && (
                            <span
                              className={`rounded-full border px-2 py-0.5 text-[11px] font-medium ${v.cls}`}
                              title={r.verdictBy ? `Verdict recorded by ${r.verdictBy}` : undefined}
                            >
                              {v.text}
                              {verdictWho(r.verdictBy) && <span className="font-normal"> · {verdictWho(r.verdictBy)}</span>}
                            </span>
                          )}
                          {!v && r.verdictOn ? (
                            <span
                              className="text-[11px] text-[#57534E]"
                              title={`The experiment's verdict was given on version ${r.verdictOn}; this version has not been judged`}
                            >
                              not judged yet
                            </span>
                          ) : null}
                          <span className="text-xs text-[#57534E] tabular-nums">{when(r.saved)}</span>
                        </div>
                        {text && (
                          <p className="text-[12.5px] text-[#57534E] line-clamp-2" title={r.what}>
                            {text}
                          </p>
                        )}
                        <CheckLine text={r.check} scores={r.scores} />
                        <JudgeLine judge={r.judge} />
                        <p className="font-mono text-[11px] text-[#57534E] tabular-nums">
                          {r.clips ?? 0}/{r.beats ?? 0} clips · {money(r.usd)} spent so far
                          {r.link && (
                            <>
                              {' · '}
                              <a
                                href={r.link}
                                target="_blank"
                                rel="noreferrer"
                                className="inline-flex items-center gap-0.5 underline hover:text-[#18181B]"
                              >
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
                          onClick={() => onOpen(n.newest ? null : r.version, n.e.key)}
                          className={LIGHT}
                        >
                          {busy === `open-${n.e.key}${n.newest ? 'latest' : r.version}` && spin}
                          Open read-only
                        </button>
                      </div>
                    </>
                  );
                })()
              ) : (
                (() => {
                  const e = n.e;
                  const v = e.verdict ? VERDICT[e.verdict] : undefined;
                  const steps = e.history?.length ?? 0;
                  const open = steps > 0 && unfolded.has(e.film);
                  // what it holds already is a film version (a verdict or note since changes nothing): Promote would
                  // only copy it; going back to it is that version's Continue from
                  const done = e.promoted ? Number(e.promoted) : null;
                  return (
                    <>
                      <div className="flex w-14 shrink-0 flex-col items-start">
                        <FlaskConical className="h-5 w-5 text-[#57534E]" />
                      </div>
                      <div className="min-w-0 flex-1 space-y-1">
                        <div className="flex flex-wrap items-center gap-x-3 gap-y-0.5">
                          <span className="font-mono text-[10px] font-medium uppercase tracking-wide text-[#57534E]">Experiment</span>
                          <h3 className="font-mono text-sm font-semibold text-[#18181B] break-all">{e.film}</h3>
                          {e.version && !open ? (
                            <span
                              className="font-mono text-[11px] text-[#18181B] tabular-nums"
                              title={`Its newest version is ${e.version}; Open read-only opens it`}
                            >
                              newest: version {e.version}
                            </span>
                          ) : null}
                          {v ? (
                            <span
                              className={`rounded-full border px-2 py-0.5 text-[11px] font-medium ${v.cls}`}
                              title={
                                e.verdictOn
                                  ? `Given on version ${e.verdictOn}${e.verdictBy ? ` by ${e.verdictBy}` : ''}; the versions since have not been judged`
                                  : e.verdictBy
                                    ? `Verdict recorded by ${e.verdictBy}`
                                    : undefined
                              }
                            >
                              {v.text}
                              {verdictWho(e.verdictBy) && <span className="font-normal"> · {verdictWho(e.verdictBy)}</span>}
                              {e.verdictOn ? <span className="font-normal"> · on v{e.verdictOn}</span> : null}
                            </span>
                          ) : (
                            <span className="text-[11px] text-[#57534E]">no verdict yet</span>
                          )}
                          <span className="text-xs text-[#57534E] tabular-nums">{when(e.saved)}</span>
                        </div>
                        {/* unfolded, the newest version's row below shows its note and check */}
                        {open ? null : e.note ? (
                          <p className="text-[13px] text-[#18181B] line-clamp-2" title={e.what}>
                            {e.note}
                          </p>
                        ) : (
                          e.what && (
                            <p className="truncate text-[13px] text-[#57534E]" title={e.what}>
                              {e.what}
                            </p>
                          )
                        )}
                        {!open && <CheckLine text={e.check} scores={e.scores} />}
                        {e.history && e.history.length > 0 && <Rounds rows={e.history} onPick={() => !open && fold(e.film)} />}
                        <div className="flex flex-wrap items-center gap-1.5">
                          {fromChip(e.from)}
                          {(e.promotedAs || []).map((x) => (
                            <Chip
                              key={x.version}
                              icon="merge"
                              text={`promoted as version ${x.version}`}
                              title={`Its version ${x.from} became version ${x.version} of ${data.film}`}
                              onClick={() => goto(versionId(x.version))}
                            />
                          ))}
                          {steps > 0 ? (
                            <button
                              type="button"
                              aria-expanded={open}
                              onClick={() => fold(e.film)}
                              className="inline-flex items-center gap-0.5 rounded px-1 font-mono text-[11px] text-[#18181B] hover:bg-[#F2F0EB] cursor-pointer"
                            >
                              {open ? <ChevronDown className="h-3.5 w-3.5" /> : <ChevronRight className="h-3.5 w-3.5" />}
                              {open
                                ? `Hide its ${e.versions} version${e.versions === 1 ? '' : 's'}`
                                : `Show its ${e.versions} version${e.versions === 1 ? '' : 's'}`}
                            </button>
                          ) : null}
                          <span className="font-mono text-[11px] text-[#57534E] tabular-nums">
                            {steps > 0 ? '' : `${e.versions} version${e.versions === 1 ? '' : 's'} · `}
                            {e.clips ?? 0}/{e.beats ?? 0} clips · {money(e.usd)} spent
                          </span>
                        </div>
                      </div>
                      <div className="flex shrink-0 items-center gap-2">
                        {!open && (
                          <button type="button" disabled={Boolean(busy)} onClick={() => onOpen(null, e.key)} className={LIGHT}>
                            {busy === `open-${e.key}latest` && spin}
                            Open read-only
                          </button>
                        )}
                        {done ? (
                          <span
                            className="inline-flex items-center gap-1 px-2 text-xs font-medium text-[#2B7A4B]"
                            title={`What it made is version ${done} of ${data.film}, with nothing new since. To go back to it, open version ${done} and continue from it.`}
                          >
                            <Check className="h-3.5 w-3.5" />
                            Promoted
                          </span>
                        ) : (
                          <button
                            type="button"
                            disabled={Boolean(busy) || !canEdit}
                            title={canEdit ? undefined : 'Sign in with the studio password to promote'}
                            onClick={() => onPromote(e)}
                            className={DARK}
                          >
                            {busy === `promote-${e.key}` && spin}
                            Promote
                          </button>
                        )}
                      </div>
                    </>
                  );
                })()
              )}
            </div>
          </article>
        );
      })}
    </div>
  );
}

interface BannerProps {
  project: StoryProject;
  onReplace: (project: StoryProject) => void;
  onShowVersions: () => void;
}

/** Over the pipeline when what is on screen is not simply the film to edit: a saved version (read-only), a draft that
 *  a newer version overtook, a draft another window changed, a change the studio could not keep, an experiment, or a
 *  viewer's visit. A change refused on a read-only view (projectStorage.ts blockReadOnlyEdit) also says so in a note at
 *  the foot of the window, where the typing was. */
export function VersionBanner(props: BannerProps) {
  return (
    <>
      <Banner {...props} />
      <RefusedNote project={props.project} />
    </>
  );
}

function Banner({ project, onReplace, onShowVersions }: BannerProps) {
  const p = project as StoryvidProject;
  const s = p.storyvidStorage;
  const live = useSaveState(p.id);
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');
  const [password, setPassword] = useState('');
  const [signing, setSigning] = useState(false);
  if (!s) return null;

  const running = Boolean(s.running); // a run's progress (cloudAutoProduce.ts showProgress)
  const experiment = !running && Boolean(s.key?.startsWith('exp~'));
  const conflict = !running && live?.status === 'conflict';
  const notSaved = !running && !conflict && live?.status === 'error';
  const stale = !running && !experiment && Boolean(live?.draft ?? s.draft) && Boolean(live?.stale ?? s.stale);
  const older = !running && !experiment && !s.draft && s.version < s.latest;
  const drafted = !running && !experiment && !older && Boolean(s.hasDraft); // the latest saved version, while a draft exists
  const viewer = !running && !experiment && !older && !drafted && s.readOnly;
  if (!running && !experiment && !older && !drafted && !viewer && !conflict && !stale && !notSaved) return null;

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
  const tryAgain = () =>
    run('retry', async () => {
      const st = await retrySave(p.id);
      if (st?.status === 'error') throw new Error(st.error || 'Still not saved.');
    });

  let title: string;
  let text: string;
  if (running) {
    title = 'Auto Produce is making this film on Cloud Run';
    text =
      'What is on screen is the film as the run has it so far, read-only: changes and Generate wait until it ends. ' +
      'When it ends, the version it saves opens here. Auto Produce shows its progress and can stop it.';
  } else if (conflict) {
    title = 'This film changed in another window';
    text = `${live?.error || ''} Your last change here was not kept. Reload to see the film as it is now.`;
  } else if (notSaved) {
    title = 'Your last change was not saved';
    const why = (live?.error || 'The studio did not answer').replace(/[.\s]*$/, '.');
    text = `${why} It stays on screen and is sent again with your next change; leaving the page now would lose it.`;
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
        {notSaved && (
          <button type="button" disabled={Boolean(busy)} onClick={() => void tryAgain()} className={DARK}>
            {busy === 'retry' ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <RotateCcw className="h-3.5 w-3.5" />}
            Try again
          </button>
        )}
        {stale && !conflict && !notSaved && s.canEdit && (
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

/** A change refused on a read-only view: what is on screen stays as it was, and this says why, for a few seconds. */
function RefusedNote({ project }: { project: StoryProject }) {
  const p = project as StoryvidProject;
  const s = p.storyvidStorage;
  const at = useRefusedEdit(p.id);
  const [shown, setShown] = useState(0);
  useEffect(() => {
    if (!at || Date.now() - at > 2000) return; // one refused before this view
    setShown(at);
    const t = window.setTimeout(() => setShown(0), 5000);
    return () => window.clearTimeout(t);
  }, [at]);
  if (!shown || !s) return null;
  const why = s.running
    ? 'Auto Produce is making this film on Cloud Run. Change it when the run ends, or stop the run.'
    : s.key?.startsWith('exp~')
    ? 'an experiment is read-only here. Promote it on the versions page to change the film.'
    : !s.draft && s.version < s.latest
      ? `version ${s.version} is read-only. Continue from this version (above) to change it.`
      : s.hasDraft
        ? 'this saved version is read-only. Continue editing (above) to go back to your unsaved changes.'
        : 'view only. Sign in with the studio password to make changes.';
  return createPortal(
    <div
      role="status"
      className="fixed bottom-6 left-1/2 z-50 max-w-[min(92vw,560px)] -translate-x-1/2 rounded-xl bg-[#18181B] px-4 py-2.5 text-[13px] text-white shadow-lg"
    >
      Not changed: {why}
    </div>,
    document.body
  );
}

/** Opens the versions page from the address (#versions=<key>): after a reload, or from a link (the API's historyUrl). */
export function useStoryvidNav(projects: StoryProject[], show: (projectId: string) => void) {
  const showRef = useRef(show);
  showRef.current = show;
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
