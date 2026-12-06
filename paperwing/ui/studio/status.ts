// One set of statuses for scenes, takes and films (the studio's vocabulary: docs/STUDIO.md).
import type { DerivedScene, FilmPayload, Kind, LibraryFilm, Review, Stages } from './api';

export type SceneStatus = 'waiting' | 'approved' | 'retake' | 'outdated' | 'missing' | 'failed';

export const STATUS: Record<SceneStatus, { label: string; fg: string; bg: string; border: string; dot: string }> = {
  waiting: { label: 'Waiting for you', fg: '#6B4500', bg: '#FBF3E2', border: '#E9D3A6', dot: '#D99A1E' },
  approved: { label: 'Approved', fg: '#1F5F39', bg: '#EEF6F0', border: '#BFDCC8', dot: '#2B7A4B' },
  retake: { label: 'Retake', fg: '#8E2318', bg: '#FCEDEA', border: '#F0B9AF', dot: '#D63A2A' },
  outdated: { label: 'Out of date', fg: '#5B4A1E', bg: '#F5F0E1', border: '#DDD3B5', dot: '#9C8340' },
  missing: { label: 'Not made yet', fg: '#57534E', bg: '#F2F0EB', border: '#E4E1DA', dot: '#A8A29E' },
  failed: { label: 'Failed', fg: '#8E2318', bg: '#FCEDEA', border: '#F0B9AF', dot: '#B92E20' },
};

// Rough prices, as the run estimate uses them (paperwing/webapp/jobs.py).
export const CLIP_USD_PER_SEC = (12.0 * 5792) / 1e6;
export const IMAGE_USD = 0.045;

export function reviewOf(f: FilmPayload, sceneId: string, kind: Kind, take?: string | null): Review | null {
  const t = take ?? f.review?.current[sceneId]?.[kind];
  if (!t) return null;
  return f.review?.reviews[`${sceneId}|${kind}|${t}`] ?? null;
}

/** The kind of take a scene is judged by now: its clip if it has one, else its keyframe. */
export function focusKind(f: FilmPayload, sceneId: string): Kind | null {
  const cur = f.review?.current[sceneId];
  const s = f.project.scenes.find((x) => x.id === sceneId);
  if (cur?.clip || s?.videoClipUrl) return 'clip';
  if (cur?.keyframe || s?.keyframeImage) return 'keyframe';
  return null;
}

export function filmHasClips(f: FilmPayload): boolean {
  return f.project.scenes.some((s) => s.videoClipUrl) || Object.values(f.review?.current ?? {}).some((c) => c.clip);
}

export function sceneStatus(f: FilmPayload, d: DerivedScene): { status: SceneStatus; kind: Kind | null; why: string[] } {
  const kind = focusKind(f, d.id);
  if (!kind) {
    const err = d.clip.error || d.keyframe.error;
    return err ? { status: 'failed', kind: null, why: [err] } : { status: 'missing', kind: null, why: [] };
  }
  const r = reviewOf(f, d.id, kind);
  const kfRetake = kind === 'clip' && reviewOf(f, d.id, 'keyframe')?.status === 'retake';
  if (r?.status === 'retake' || kfRetake) return { status: 'retake', kind, why: r?.note ? [r.note] : [] };
  // once the film has clips, a scene without one waits for the next Run, not for you (review.py's counts agree)
  if (kind === 'keyframe' && filmHasClips(f)) {
    const err = d.clip.error;
    return err ? { status: 'failed', kind, why: [err] } : { status: 'missing', kind, why: ['no clip yet: the next Run makes it'] };
  }
  const asset = kind === 'clip' ? d.clip : d.keyframe;
  if (asset.state === 'outdated' || asset.state === 'redo') return { status: 'outdated', kind, why: asset.reasons };
  if (r?.status === 'approved') return { status: 'approved', kind, why: [] };
  return { status: 'waiting', kind, why: [] };
}

export type StepState = 'done' | 'now' | 'yours' | 'todo' | 'partly';

export interface Step {
  id: 'story' | 'pictures' | 'stills' | 'clips' | 'takes' | 'publish';
  label: string;
  who: 'you' | 'run';
  state: StepState;
  detail: string;
}

/** The stage track: Paperwing's pipeline with the studio's reviews around it. */
export function stageTrack(
  stages: Stages | undefined,
  counts: { waiting: number; retake: number; approved: number; scenes: number } | undefined,
  master: { version: number } | null | undefined,
  version: number | undefined,
  area: string | undefined,
): Step[] {
  const s = stages;
  const scenes = s?.story.total ?? 0;
  const pics = s
    ? s.keyframes.done === s.keyframes.total && s.voice.done === s.voice.total && s.cast.complete && scenes > 0
    : false;
  const clips = s?.clips.done ?? 0;
  const clipsDone = scenes > 0 && clips === scenes;
  const c = counts ?? { waiting: 0, retake: 0, approved: 0, scenes: 0 };
  const steps: Step[] = [
    { id: 'story', label: 'Story', who: 'you', state: scenes ? 'done' : 'yours', detail: scenes ? `${scenes} scenes` : 'paste the tale' },
    {
      id: 'pictures',
      label: 'Make pictures',
      who: 'run',
      state: pics ? 'done' : scenes ? 'partly' : 'todo',
      detail: s ? `${s.keyframes.done}/${s.keyframes.total} keyframes` : '',
    },
    {
      id: 'stills',
      label: 'Watch with stills',
      who: 'you',
      state: clips > 0 ? 'done' : pics ? 'yours' : 'todo',
      detail: clips > 0 ? 'reviewed' : pics ? 'play it, fix words or pictures' : 'after the pictures',
    },
    {
      id: 'clips',
      label: 'Make clips',
      who: 'run',
      state: clipsDone ? 'done' : clips > 0 ? 'partly' : 'todo',
      detail: `${clips}/${scenes} clips`,
    },
    {
      id: 'takes',
      label: 'Approve takes',
      who: 'you',
      state: !clipsDone && clips === 0 ? 'todo' : c.waiting > 0 || c.retake > 0 ? 'yours' : c.approved > 0 ? 'done' : 'todo',
      detail:
        c.waiting || c.retake
          ? [c.waiting && `${c.waiting} waiting`, c.retake && `${c.retake} retake`].filter(Boolean).join(' · ')
          : `${c.approved}/${c.scenes} approved`,
    },
    {
      id: 'publish',
      label: 'Publish',
      who: 'you',
      state:
        area === 'experiments'
          ? 'todo'
          : master && master.version === version
            ? 'done'
            : master
              ? 'partly'
              : clipsDone && c.waiting === 0 && c.retake === 0 && c.approved > 0
                ? 'yours'
                : 'todo',
      detail:
        area === 'experiments'
          ? 'promote first'
          : master
            ? master.version === version
              ? `Golden Master: v${master.version}`
              : `Golden Master: v${master.version} (now v${version})`
            : 'not published',
    },
  ];
  return steps;
}

export function libraryTrack(f: LibraryFilm): Step[] {
  return stageTrack(f.stages, f.reviews, f.master ?? null, f.version, f.area);
}
