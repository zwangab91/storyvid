// Replaces upstream src/data/pilotStories.ts. The app starts from these projects instead of its bundled pilots: every
// story from Google Cloud in Paperwing's own order (its pilots, the newest film of each or the pilot as Paperwing ships
// it, then the other films), as GET /api/ui/projects serves them (paperwing/webapp/paperwing_ui.py) with media
// references already turned into links.
//
// The screens assume at least one project, so this module settles that before the app mounts: when the site asks
// for a password (STUDIO_VIEW_PASSWORD) it shows a sign-in form first, and when the projects cannot be loaded it
// shows why and stops there.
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

/** Signed in with the studio password (not the view password): Paperwing's Drive panel shows as connected
 *  (googleAuth.ts). */
export const canEdit = !readOnly;

export const PILOT_COVER_PATHS: Record<string, string> = {};

export function createInitialPilotProjects(): StoryProject[] {
  return structuredClone(loaded);
}
