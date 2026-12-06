// Paperwing's own components (the Screening Room, the story and cast screens) edit a whole project through
// onUpdateProject(updater). Here the project they get has media as links, and each change they make to a field the
// studio may edit (the server's knobs) is saved, a moment after the last keystroke, as a new version (PATCH).
// Anything else they change (a paid step's status, scenes added or removed) stays in the page and is not saved.
import { useCallback, useEffect, useRef, useState } from 'react';
import type { StoryProject } from '../upstream/src/types/studio';
import { api, withMediaUrls, type FilmPayload } from './api';
import type { FilmCtx } from './FilmPage';

type Change = { target: string; id?: string; field: string; value: unknown };

function getPath(o: any, path: string) {
  return path.split('.').reduce((x, k) => (x == null ? undefined : x[k]), o);
}

const same = (a: unknown, b: unknown) => JSON.stringify(a ?? null) === JSON.stringify(b ?? null);

export function diffProject(before: StoryProject, after: StoryProject, knobs: FilmPayload['knobs']): { changes: Change[]; unsaved: string[] } {
  const changes: Change[] = [];
  const unsaved: string[] = [];
  for (const f of knobs.project) {
    const a = getPath(before, f);
    const b = getPath(after, f);
    if (!same(a, b)) changes.push({ target: 'project', field: f, value: b });
  }
  const bs = new Map((before.scenes ?? []).map((s) => [s.id, s]));
  const as = new Map((after.scenes ?? []).map((s) => [s.id, s]));
  if (bs.size !== as.size || [...as.keys()].some((k) => !bs.has(k))) unsaved.push('scenes were added, split or removed');
  for (const [id, s] of as) {
    const old = bs.get(id);
    if (!old) continue;
    for (const f of knobs.scene) {
      if (!same((old as any)[f], (s as any)[f])) changes.push({ target: 'scene', id, field: f, value: (s as any)[f] });
    }
  }
  const bc = new Map((before.characters ?? []).map((c) => [c.id, c]));
  const ac = new Map((after.characters ?? []).map((c) => [c.id, c]));
  if (bc.size !== ac.size || [...ac.keys()].some((k) => !bc.has(k))) unsaved.push('the cast was changed');
  for (const [id, c] of ac) {
    const old = bc.get(id);
    if (!old) continue;
    for (const f of knobs.character) {
      if (!same((old as any)[f], (c as any)[f])) changes.push({ target: 'character', id, field: f, value: (c as any)[f] });
    }
  }
  const bq = (before.musicCues ?? {}) as Record<string, any>;
  const aq = (after.musicCues ?? {}) as Record<string, any>;
  for (const mood of Object.keys(aq)) {
    for (const f of knobs.cue) {
      if (!same(bq[mood]?.[f], aq[mood]?.[f]) && aq[mood]?.[f] !== undefined) changes.push({ target: 'cue', id: mood, field: f, value: aq[mood][f] });
    }
  }
  return { changes, unsaved };
}

export type SaveState = { kind: 'idle' | 'pending' | 'saving' | 'saved' | 'error'; text?: string };

/** The project for Paperwing's components, and the save of their edits. */
export function usePaperwingProject(ctx: FilmCtx) {
  const { film } = ctx;
  const base = useRef<StoryProject>(film.project);
  const [project, setProject] = useState<StoryProject>(() => withMediaUrls(film.project, film.media));
  const [save, setSave] = useState<SaveState>({ kind: 'idle' });
  const latest = useRef(project);
  const timer = useRef<number | undefined>(undefined);
  const dirty = useRef(false);
  const version = film.storage?.version;

  // a new version from elsewhere (a run, a restore): start again from it, unless edits here wait to be saved
  useEffect(() => {
    if (dirty.current) return;
    base.current = film.project;
    const p = withMediaUrls(film.project, film.media);
    latest.current = p;
    setProject(p);
  }, [version, film.project, film.media]);

  const flush = useCallback(async () => {
    const { changes, unsaved } = diffProject(withMediaUrls(base.current, film.media), latest.current, film.knobs);
    if (!changes.length) {
      dirty.current = false;
      setSave(unsaved.length ? { kind: 'error', text: `Not saved: ${unsaved.join('; ')} (that is a new storyboard, which a Run makes).` } : { kind: 'idle' });
      return;
    }
    if (!ctx.canEdit) {
      setSave({ kind: 'error', text: 'Sign in to save edits.' });
      return;
    }
    setSave({ kind: 'saving' });
    try {
      const f = await api.patch(film.key, changes);
      base.current = f.project;
      dirty.current = false;
      ctx.setFilm(f);
      setSave({ kind: 'saved', text: `Saved as v${f.storage?.version}` + (unsaved.length ? ` (not saved: ${unsaved.join('; ')})` : '') });
    } catch (e) {
      setSave({ kind: 'error', text: (e as Error).message });
    }
  }, [ctx, film.key, film.knobs, film.media]);

  const onUpdateProject = useCallback(
    (updater: (prev: StoryProject) => StoryProject) => {
      setProject((prev) => {
        const next = updater(prev);
        latest.current = next;
        return next;
      });
      dirty.current = true;
      setSave({ kind: 'pending' });
      window.clearTimeout(timer.current);
      timer.current = window.setTimeout(flush, 1200);
    },
    [flush],
  );

  useEffect(() => () => window.clearTimeout(timer.current), []);
  return { project, onUpdateProject, save };
}
