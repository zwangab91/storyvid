// Takes the place of the Google Drive panel in Paperwing's left rail (upstream src/components/PipelineRail.tsx,
// patched in plugin.ts), laid out as that panel is: a heading with the save state, the destination box, two buttons
// and a status line with an Open link. On this site the films are kept in Google Cloud Storage, so there is nothing to
// sign in to. Every change is kept automatically in the film's draft (projectStorage.ts), so nothing is lost; a version
// is made when you are happy with the film as it is:
//   destination box, Open  the story's folder in Google Cloud Console (as Drive's box and Open went to its Drive folder;
//                          the Console opens only for an account with access to the Paperwing project).
//   Save Version  makes the draft the film's next version, with an optional name (kept forever). Drive's Sync.
//   Versions      opens the story's versions page (VersionsPage.tsx): Drive's Browse for this story (its History,
//                 Restore and Load). The Library is the other half of Browse: every story in the bucket.
// The film the pipeline rendered is downloaded in the Screening Room (PipelineFilm.tsx), where films are made.
import { Check, ExternalLink, History, Loader2, Save } from 'lucide-react';
import { useState } from 'react';
import type { StoryProject } from '../upstream/src/types/studio';
import { saveVersion, useSaveState, type StoryvidProject } from './projectStorage';
import { showVersions } from './nav';

function when(iso?: string): string {
  if (!iso) return '';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return '';
  return d.toLocaleString([], { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' });
}

function by(who?: string): string {
  if (!who) return '';
  return who === 'studio' ? 'Saved in the studio' : who === 'workflow' ? 'Pipeline run' : who;
}

const BUTTON =
  'inline-flex items-center justify-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-medium disabled:opacity-50 disabled:cursor-not-allowed whitespace-nowrap cursor-pointer transition-colors';

export function StoragePanel({ project }: { project: StoryProject }) {
  const p = project as StoryvidProject;
  const s = p.storyvidStorage;
  const live = useSaveState(p.id);
  const [naming, setNaming] = useState(false);
  const [name, setName] = useState('');
  const [error, setError] = useState('');
  if (!s) return null;

  const key = live?.key ?? s.key;
  const version = live?.version ?? s.base ?? s.version;
  const status = live?.status ?? (s.readOnly ? 'readonly' : 'idle');
  const draft = live?.draft ?? Boolean(s.draft);
  const busy = status === 'committing';
  const older = !s.draft && s.version < s.latest;
  const filmId = key ? key.replace(/^exp~/, '') : s.film;
  const area = key?.startsWith('exp~') ? 'experiments' : 'films';
  const changes = draft || status === 'pending' || status === 'saving';
  const canSave = !s.readOnly && changes && status !== 'conflict' && status !== 'error' && !busy;

  const badge = (() => {
    switch (status) {
      case 'pending':
      case 'saving':
        return (
          <span className="inline-flex items-center gap-1 font-mono text-[11px] font-medium text-[#57534E]">
            <Loader2 className="h-3 w-3 animate-spin" />
            Keeping changes
          </span>
        );
      case 'committing':
        return (
          <span className="inline-flex items-center gap-1 font-mono text-[11px] font-medium text-[#57534E]">
            <Loader2 className="h-3 w-3 animate-spin" />
            Saving version
          </span>
        );
      case 'error':
        return <span className="font-mono text-[11px] font-medium text-[#D63A2A]">Not kept</span>;
      case 'conflict':
        return <span className="font-mono text-[11px] font-medium text-[#D63A2A]">Reload</span>;
      case 'readonly':
        return (
          <span className="font-mono text-[11px] font-medium text-[#57534E]">
            {older || s.hasDraft ? 'Saved version' : 'View only'}
          </span>
        );
      default:
        if (draft)
          return (
            <span className="inline-flex items-center gap-1.5 font-mono text-[11px] font-medium text-[#B45309]">
              <span className="h-1.5 w-1.5 rounded-full bg-[#D97706]" />
              Unsaved changes
            </span>
          );
        return key ? (
          <span className="inline-flex items-center gap-1 font-mono text-[11px] font-medium text-[#2B7A4B]">
            <Check className="h-3 w-3" />
            Saved
          </span>
        ) : null;
    }
  })();

  const statusLine = (() => {
    if (!key) return 'As Paperwing ships it: your first change starts a draft.';
    if (draft) {
      const t = when(live?.saved ?? s.saved);
      return [`Changes on version ${version}`, t && `kept ${t}`].filter(Boolean).join(' · ');
    }
    const bits = [`Version ${version}`];
    const t = when(live?.saved ?? s.saved);
    if (t) bits.push(t);
    if (older) bits.push(`latest is ${s.latest}`);
    return bits.join(' · ');
  })();
  const detail =
    error ||
    live?.error ||
    (draft
      ? live?.what ?? s.what
      : live?.label
        ? `“${live.label}”`
        : live?.what && live.status === 'idle' && live.version !== s.version
          ? live.what
          : [s.label ? `“${s.label}”` : by(s.by), s.what].filter(Boolean).join(': '));

  const submit = async (force = false) => {
    setError('');
    const r = await saveVersion(p.id, name.trim(), force);
    if (r.ok) {
      setNaming(false);
      setName('');
      return;
    }
    if (r.stale) {
      const yes = window.confirm(
        `These changes started from version ${r.stale.base}, and version ${r.stale.latest} was saved since (by a run or another window).\n\n` +
          `Save them anyway? The film as you see it here becomes the newest version; version ${r.stale.latest} stays in the history.`
      );
      if (yes) await submit(true);
      return;
    }
    setError(r.error || 'Not saved.');
  };

  return (
    <div className="space-y-2.5 pt-4 border-t border-[#E4E1DA]">
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs font-medium text-[#57534E]">Google Cloud</span>
        {badge}
      </div>

      {s.console && key ? (
        <a
          href={s.console}
          target="_blank"
          rel="noopener noreferrer"
          title="Open this story's folder in Google Cloud Console: every version's record (versions/) and file (media/). It opens for a Google account with access to the Paperwing project."
          className="group block w-full rounded-lg border border-[#E4E1DA] bg-white px-2.5 py-2 text-left hover:border-[#18181B]/40 transition-colors"
        >
          <div className="flex items-center justify-between gap-1.5">
            <span className="font-mono text-[10px] text-[#57534E] leading-tight">Cloud Storage / Paperwing / {area} /</span>
            <ExternalLink className="h-3 w-3 shrink-0 text-[#57534E] group-hover:text-[#18181B]" />
          </div>
          <div className="mt-0.5 font-mono text-[11px] font-medium text-[#18181B] break-all leading-snug">{filmId}</div>
        </a>
      ) : (
        <div
          className="w-full rounded-lg border border-[#E4E1DA] bg-white px-2.5 py-2 text-left"
          title="Where this story will be kept: the studio's private Google Cloud Storage bucket (its folder is made with your first change)"
        >
          <div className="font-mono text-[10px] text-[#57534E] leading-tight">Cloud Storage / Paperwing / {area} /</div>
          <div className="mt-0.5 font-mono text-[11px] font-medium text-[#18181B] break-all leading-snug">
            {filmId || p.slug}
          </div>
        </div>
      )}

      {naming ? (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            void submit();
          }}
          onKeyDown={(e) => {
            if (e.key === 'Escape') setNaming(false);
          }}
          className="rounded-lg border border-[#18181B]/30 bg-white p-2.5 space-y-2"
        >
          <label htmlFor="rail-version-name" className="block text-[10px] font-medium text-[#57534E]">
            Name this version (optional)
          </label>
          <input
            id="rail-version-name"
            type="text"
            value={name}
            maxLength={120}
            onChange={(e) => setName(e.target.value)}
            placeholder="e.g. fixed the fox's tail"
            autoFocus
            className="w-full rounded border border-[#E4E1DA] bg-[#FAFAF8] px-2 py-1 font-mono text-[11px] text-[#18181B] focus:border-[#18181B] focus:bg-white focus:outline-none"
          />
          <div className="flex items-center justify-end gap-1.5 pt-0.5">
            <button
              type="button"
              onClick={() => setNaming(false)}
              className="rounded border border-[#E4E1DA] bg-white px-2 py-1 text-[11px] font-medium text-[#57534E] hover:bg-[#F2F0EB] hover:text-[#18181B] cursor-pointer"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={busy || !canSave}
              className="inline-flex items-center gap-1 rounded bg-[#18181B] px-2.5 py-1 text-[11px] font-medium text-white hover:bg-[#27272A] disabled:opacity-50 cursor-pointer"
            >
              {busy && <Loader2 className="h-3 w-3 animate-spin" />}
              Save Version
            </button>
          </div>
        </form>
      ) : (
        <div className="grid grid-cols-2 gap-1.5">
          <button
            type="button"
            disabled={!canSave}
            onClick={() => {
              setError('');
              setNaming(true);
            }}
            title={
              canSave
                ? `Make these changes version ${(live?.latest ?? s.latest) + 1} of the film, kept forever`
                : s.readOnly
                  ? older || s.hasDraft
                    ? 'A saved version: continue from it first (the banner above)'
                    : 'Sign in with the studio password to save'
                  : status === 'conflict'
                    ? 'Reload to see the latest first'
                    : 'Nothing to save: no changes since this version'
            }
            className={`${BUTTON} ${
              canSave
                ? 'border-[#18181B] bg-[#18181B] text-white hover:bg-[#D63A2A] hover:border-[#D63A2A]'
                : 'border-[#E4E1DA] bg-white text-[#18181B] hover:bg-[#FAFAF8]'
            }`}
          >
            <Save className={`h-3.5 w-3.5 shrink-0 ${canSave ? 'text-white' : 'text-[#57534E]'}`} />
            Save Version
          </button>
          <button
            type="button"
            onClick={() => showVersions(p.id)}
            title="Browse this story's versions: open an earlier one or continue from it, its experiments, promote one"
            className={`${BUTTON} border-[#E4E1DA] bg-white text-[#18181B] hover:bg-[#FAFAF8]`}
          >
            <History className="h-3.5 w-3.5 shrink-0 text-[#57534E]" />
            Versions
          </button>
        </div>
      )}

      <div className="space-y-0.5 font-mono text-[11px] tabular-nums">
        <div className="flex items-center justify-between gap-2">
          <span className="truncate text-[#18181B]" title={statusLine}>
            {statusLine}
          </span>
          {s.console && key && (
            <a
              href={s.console}
              target="_blank"
              rel="noopener noreferrer"
              title="This story's folder in Google Cloud Console"
              className="inline-flex items-center gap-1 text-[#D63A2A] hover:underline shrink-0"
            >
              Open
              <ExternalLink className="h-3 w-3" />
            </a>
          )}
        </div>
        {detail && (
          <p
            className={`truncate ${error || live?.error ? 'text-[#D63A2A] whitespace-normal' : 'text-[#57534E]'}`}
            title={detail}
          >
            {detail}
          </p>
        )}
      </div>

      <p className="text-[11px] text-[#57534E] leading-snug">
        Changes are kept automatically as a draft. Save Version when you are happy with them; saved versions are kept
        forever.
      </p>
    </div>
  );
}
