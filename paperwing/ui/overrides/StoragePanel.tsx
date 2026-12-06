// Takes the place of the Google Drive panel in Paperwing's left rail (upstream src/components/PipelineRail.tsx,
// patched in vite.config.ts). On this site there is nothing to sign in to and nothing to sync: every run and every
// edit is saved by storyvid as a new version of the film (docs/STORAGE.md). The panel shows where the film is kept,
// its current version, and links to its history (on the classic page) and to its rendered film.
// The details come from GET /api/ui/projects as project.storyvidStorage (paperwing/webapp/hosted.py).
import { Check, Download, ExternalLink, History } from 'lucide-react';
import type { StoryProject } from '../upstream/src/types/studio';

interface StoryvidStorage {
  where: 'bucket' | 'branch';
  area?: string;
  film?: string;
  version?: number;
  saved?: string;
  by?: string;
  what?: string;
  verdict?: string;
  branch?: string;
  folder?: string;
  commit?: string;
  historyUrl: string;
  films?: { name: string; url: string }[];
}

function when(iso?: string): string {
  if (!iso) return '';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return '';
  return d.toLocaleString([], { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' });
}

export function StoragePanel({ project }: { project: StoryProject }) {
  const s = (project as StoryProject & { storyvidStorage?: StoryvidStorage }).storyvidStorage;
  if (!s) return null;
  const film = (s.films || [])[0]; // the story's own film, MP4 first (hosted.py storage_info)
  const inBucket = s.where === 'bucket';
  const line = [by(s.by), s.what].filter(Boolean).join(': ');

  return (
    <div className="space-y-2.5 pt-4 border-t border-[#E4E1DA]">
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs font-medium text-[#57534E]">Storage</span>
        <span
          className="inline-flex items-center gap-1 font-mono text-[11px] font-medium text-[#2B7A4B]"
          title="Every run and every edit is saved automatically as a new version; nothing is overwritten."
        >
          <Check className="h-3 w-3" />
          Saved
        </span>
      </div>

      <div className="w-full rounded-lg border border-[#E4E1DA] bg-white px-2.5 py-2 text-left">
        <div className="font-mono text-[10px] text-[#57534E] leading-tight">
          {inBucket ? `storyvid storage · private / ${s.area} /` : `storyvid repository / ${s.branch} /`}
        </div>
        <div className="mt-0.5 font-mono text-[11px] font-medium text-[#18181B] break-all leading-snug">
          {inBucket ? s.film : s.folder}
        </div>
      </div>

      <div className="space-y-0.5 font-mono text-[11px] tabular-nums">
        <p className="text-[#18181B]">
          {inBucket ? `Version ${s.version}` : `Commit ${(s.commit || '').slice(0, 7)}`}
          {s.saved ? ` · ${when(s.saved)}` : ''}
          {s.verdict ? ` · ${s.verdict}` : ''}
        </p>
        {line && (
          <p className="text-[#57534E] truncate" title={line}>
            {line}
          </p>
        )}
      </div>

      <div className="grid grid-cols-2 gap-1.5">
        <a
          href={s.historyUrl}
          target="_blank"
          rel="noopener"
          title={
            inBucket
              ? 'Every saved version of this film: restore an earlier one, compare costs, promote an experiment'
              : 'This film on the classic studio page'
          }
          className="inline-flex items-center justify-center gap-1.5 rounded-lg border border-[#E4E1DA] bg-white px-2.5 py-1.5 text-xs font-medium text-[#18181B] hover:bg-[#FAFAF8] whitespace-nowrap cursor-pointer"
        >
          <History className="h-3.5 w-3.5 text-[#D63A2A]" />
          History
          <ExternalLink className="h-3 w-3 text-[#57534E]" />
        </a>
        {film ? (
          <a
            href={film.url}
            title={`Download the film the pipeline rendered: ${film.name}`}
            className="inline-flex items-center justify-center gap-1.5 rounded-lg border border-[#E4E1DA] bg-white px-2.5 py-1.5 text-xs font-medium text-[#18181B] hover:bg-[#FAFAF8] whitespace-nowrap cursor-pointer"
          >
            <Download className="h-3.5 w-3.5 text-[#57534E]" />
            Film
          </a>
        ) : (
          <span
            title="The pipeline renders the film once every beat has a clip"
            className="inline-flex items-center justify-center gap-1.5 rounded-lg border border-[#E4E1DA] bg-[#FAFAF8] px-2.5 py-1.5 text-xs font-medium text-[#A8A29E] whitespace-nowrap"
          >
            <Download className="h-3.5 w-3.5" />
            No film yet
          </span>
        )}
      </div>

      <p className="text-[11px] text-[#57534E] leading-snug">
        {inBucket
          ? 'Saved automatically: each paid file as soon as it is made, and a new version after every run and edit. Nothing is overwritten.'
          : 'Saved by each pipeline run to the storyvid repository.'}
      </p>
    </div>
  );
}

function by(who?: string): string {
  if (!who) return '';
  return who === 'studio' ? 'studio edit' : who;
}
