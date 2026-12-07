// Replaces upstream src/data/pilotStories.ts. The app starts from these projects instead of its bundled pilots: every
// story from Google Cloud in Paperwing's own order (its pilots, the newest film of each or the pilot as Paperwing ships
// it, then the other films), as GET /api/ui/projects serves them (paperwing/webapp/paperwing_ui.py) with media
// references already turned into links.
//
// The screens assume at least one project, so this module settles that before the app mounts: when the site asks
// for a password (STUDIO_VIEW_PASSWORD) it shows a sign-in form first, and when the projects cannot be loaded it
// shows why and stops there.
//
// The media links are signed and last 6 to 12 hours (paperwing/gcs.py), so a tab left open overnight would show
// broken covers, previews and players. useFreshStories fetches the stories again when the tab is back (or still open)
// after a few hours; App.tsx (patched in plugin.ts) takes a fresh story whole where nothing is waiting to be saved,
// and elsewhere only its new links (relink), so no change is lost.
import { useEffect, useRef } from 'react';
import type { StoryProject } from '../upstream/src/types/studio';
import { adoptProject } from './projectStorage';

type Answer = { status: number; body: { projects?: StoryProject[]; readOnly?: boolean; error?: string } };

async function getProjects(): Promise<Answer> {
  const r = await fetch('/api/ui/projects', { credentials: 'same-origin', headers: { Accept: 'application/json' } });
  let body: Answer['body'] = {};
  try {
    body = await r.json();
  } catch {
    body = { error: `The studio API answered ${r.status} without JSON.` };
  }
  return { status: r.status, body };
}

const PANEL =
  'max-width:420px;margin:18vh auto;padding:32px;font:15px/1.5 system-ui,sans-serif;color:#18181B;' +
  'background:#FBFAF7;border:1px solid #E4E2DC;border-radius:16px';

function show(html: string): HTMLElement {
  const root = document.getElementById('root') || document.body;
  root.innerHTML = `<div style="${PANEL}">${html}</div>`;
  return root;
}

function stop(message: string): never {
  show(`<h1 style="font:600 22px Georgia,serif;margin:0 0 12px">Paperwing Studio</h1>
    <p style="margin:0 0 16px"></p><a href="/paperwing/" style="color:#D93A2B">Try again</a>`)
    .querySelector('p')!.textContent = message;
  throw new Error(message);
}

function signIn(reason: string): Promise<void> {
  const root = show(`<h1 style="font:600 22px Georgia,serif;margin:0 0 8px">Paperwing Studio</h1>
    <p style="margin:0 0 16px;color:#52525B"></p>
    <form><input type="password" autocomplete="current-password" placeholder="Password" required
      style="width:100%;box-sizing:border-box;padding:10px 12px;border:1px solid #D4D4D8;border-radius:10px;font:inherit">
    <button style="margin-top:12px;width:100%;padding:10px;border:0;border-radius:10px;background:#D93A2B;color:#fff;font:600 15px system-ui">
      Sign in</button><p data-err style="color:#B91C1C;margin:10px 0 0"></p></form>`);
  root.querySelector('p')!.textContent = reason;
  const form = root.querySelector('form')!;
  const input = form.querySelector('input')!;
  const err = form.querySelector<HTMLElement>('[data-err]')!;
  input.focus();
  return new Promise((resolve) => {
    form.addEventListener('submit', async (ev) => {
      ev.preventDefault();
      err.textContent = '';
      const r = await fetch('/api/login', {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ password: input.value }),
      }).catch(() => null);
      if (r && r.ok) return resolve();
      const body = r ? await r.json().catch(() => ({})) : {};
      err.textContent = body.error || 'Could not sign in.';
    });
  });
}

let readOnly = true;

async function loadProjects(): Promise<StoryProject[]> {
  let answer: Answer;
  try {
    answer = await getProjects();
    if (answer.status === 401) {
      await signIn(answer.body.error || 'Sign in to open the studio.');
      answer = await getProjects();
    }
  } catch (e) {
    stop(`Could not reach the studio API: ${e instanceof Error ? e.message : String(e)}`);
  }
  const { status, body } = answer!;
  if (status !== 200) stop(body.error || `The studio API answered ${status}.`);
  const projects = Array.isArray(body.projects) ? body.projects : [];
  readOnly = body.readOnly !== false;
  if (!projects.length) stop('There are no stories yet.');
  return projects;
}

const loaded: StoryProject[] = await loadProjects();
for (const p of loaded) adoptProject(p); // what later changes are compared with (projectStorage.ts)
let fetchedAt = Date.now(); // when the stories on screen were fetched

const STALE_AFTER = 3 * 3600 * 1000; // links are good for at least 6 hours after they are handed out
const CHECK_EVERY = 10 * 60 * 1000;

/** Calls onFresh with the stories as the studio has them now, once the ones on screen are a few hours old: when the
 *  tab is shown again, gets the focus, or every few minutes while it is shown. */
export function useFreshStories(onFresh: (projects: StoryProject[]) => void) {
  const ref = useRef(onFresh);
  ref.current = onFresh;
  useEffect(() => {
    let busy = false;
    const check = async () => {
      if (busy || document.visibilityState !== 'visible' || Date.now() - fetchedAt < STALE_AFTER) return;
      busy = true;
      try {
        const a = await getProjects();
        if (a.status === 200 && Array.isArray(a.body.projects) && a.body.projects.length) {
          fetchedAt = Date.now();
          ref.current(a.body.projects);
        }
      } catch {
        // offline for now: the next check tries again
      } finally {
        busy = false;
      }
    };
    const onCheck = () => void check();
    document.addEventListener('visibilitychange', onCheck);
    window.addEventListener('focus', onCheck);
    const t = window.setInterval(onCheck, CHECK_EVERY);
    return () => {
      document.removeEventListener('visibilitychange', onCheck);
      window.removeEventListener('focus', onCheck);
      window.clearInterval(t);
    };
  }, []);
}

// A link's identity: the object it names (its address without the signature), and whether it downloads.
function linkKey(u: string): string | null {
  if (!/^(https?:\/\/|\/)/.test(u) || !u.includes('?')) return null;
  const [path, query] = u.split('?', 2);
  return `${path}${/(^|&)(response-content-disposition|download)=/.test(query) ? ' (download)' : ''}`;
}

/** Every signed link in these projects, by the object it names. */
export function freshLinks(projects: StoryProject[]): Map<string, string> {
  const out = new Map<string, string>();
  const walk = (v: unknown) => {
    if (typeof v === 'string') {
      const k = linkKey(v);
      if (k) out.set(k, v);
    } else if (Array.isArray(v)) v.forEach(walk);
    else if (v && typeof v === 'object') Object.values(v).forEach(walk);
  };
  walk(projects);
  return out;
}

/** The project with each signed link that names an object in `links` replaced by the fresh one (nothing else
 *  changes; the same project when no link did). */
export function relink<T>(p: T, links: Map<string, string>): T {
  let changed = false;
  const walk = (v: unknown): unknown => {
    if (typeof v === 'string') {
      const k = linkKey(v);
      const f = k ? links.get(k) : undefined;
      if (f && f !== v) {
        changed = true;
        return f;
      }
      return v;
    }
    if (Array.isArray(v)) return v.map(walk);
    if (v && typeof v === 'object') return Object.fromEntries(Object.entries(v).map(([k, x]) => [k, walk(x)]));
    return v;
  };
  const out = walk(p) as T;
  return changed ? out : p;
}

/** Signed in with the studio password (not the view password): Paperwing's Drive panel shows as connected
 *  (googleAuth.ts). */
export const canEdit = !readOnly;

export const PILOT_COVER_PATHS: Record<string, string> = {};

export function createInitialPilotProjects(): StoryProject[] {
  return structuredClone(loaded);
}
