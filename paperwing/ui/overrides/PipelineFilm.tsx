// The film the pipeline rendered, in the Screening Room (upstream src/components/StageScreeningRoom.tsx, patched in
// plugin.ts): a strip under the header with a Download link. Paperwing renders films only in the browser (Render Film,
// which is not stored); on this site each pipeline run (Cloud Run) also renders the story's film and keeps it with the
// version (hosted.py storage_info `films`). The Google Cloud panel has only what Paperwing's Drive panel had.
// A dub's film (master_<locale>, manifest.py) is the one shown while the language switcher above is on its language;
// the other language's films are linked by name.
import { Download, Film } from 'lucide-react';
import type { StoryProject } from '../upstream/src/types/studio';
import type { StoryvidProject } from './projectStorage';

function size(bytes?: number): string {
  if (!bytes) return '';
  return bytes >= 1024 * 1024 ? `${(bytes / (1024 * 1024)).toFixed(1)} MB` : `${Math.max(1, Math.round(bytes / 1024))} KB`;
}

const LANGUAGE: Record<string, string> = { en: 'English', zh: '中文' };

const dubOf = (name: string) => /^master_([a-z]{2})\./i.exec(name)?.[1].toLowerCase();

/** The language of each rendered film: a dub's is in its name (master_en.mp4); the story's own film is in the
 * recorded language that has no master_ film (the language switcher changes project.language, so that is only the
 * last resort). */
export function filmLocales(names: string[], project: Pick<StoryProject, 'language' | 'audioLocales'>):
  Record<string, string> {
  const dubs = new Set(names.map(dubOf).filter(Boolean) as string[]);
  const rest = Object.keys(project.audioLocales || {}).filter((l) => !dubs.has(l));
  const own = rest.length === 1 ? rest[0] : project.language;
  return Object.fromEntries(names.map((n) => [n, dubOf(n) || own]));
}

export function PipelineFilm({ project }: { project: StoryProject }) {
  const s = (project as StoryvidProject).storyvidStorage;
  const all = s?.films || [];
  if (!all.length) return null;
  const active = project.activeAudioLocale || project.language;
  const loc = filmLocales(all.map((f) => f.name), project);
  const dubbed = new Set(Object.values(loc)).size > 1;
  // the films in the language the switcher is on first (the list keeps MP4 before WebM)
  const films = [...all.filter((f) => loc[f.name] === active), ...all.filter((f) => loc[f.name] !== active)];
  const film = films[0];
  const others = films.slice(1);
  const say = (name: string) => LANGUAGE[loc[name]] || loc[name];
  return (
    <div className="flex flex-col gap-2 rounded-xl border border-[#E4E1DA] bg-white px-4 py-2.5 text-xs sm:flex-row sm:items-center sm:justify-between">
      <div className="min-w-0 space-y-0.5">
        <p className="inline-flex items-center gap-2 font-mono text-[#18181B]">
          <Film className="h-3.5 w-3.5 shrink-0 text-[#57534E]" />
          <span className="truncate" title={film.name}>
            The film the pipeline rendered: {film.name}
            {dubbed ? ` (${say(film.name)})` : ''}
            {film.bytes ? ` · ${size(film.bytes)}` : ''}
          </span>
        </p>
        <p className="text-[11px] text-[#57534E] leading-snug">
          Rendered at the end of a pipeline run and kept with this version. Changes made here since are not in it:
          Render Film makes one that has them.
        </p>
      </div>
      <div className="flex items-center gap-3 shrink-0">
        {others.map((f) => (
          <a
            key={f.name}
            href={f.url}
            title={`Download ${f.name}${f.bytes ? ` (${size(f.bytes)})` : ''}`}
            className="font-mono text-[11px] font-medium text-[#57534E] underline hover:text-[#18181B]"
          >
            {dubbed && loc[f.name] !== loc[film.name] ? `${say(f.name)} ` : ''}.{f.name.split('.').pop()}
          </a>
        ))}
        <a
          href={film.url}
          title={`Download ${film.name}`}
          className="inline-flex items-center gap-1.5 rounded-lg border border-[#E4E1DA] bg-white px-3 py-1.5 text-xs font-medium text-[#18181B] hover:bg-[#F2F0EB] whitespace-nowrap"
        >
          <Download className="h-3.5 w-3.5 text-[#57534E]" />
          Download Film
        </a>
      </div>
    </div>
  );
}
