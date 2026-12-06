// Screening: Paperwing's own Screening Room, as it is. It plays the film from the scenes (a keyframe stands in for a
// clip not made yet), which is the review before the clips: watch it with stills, fix words or pictures for cents.
import { StageScreeningRoom } from '../upstream/src/components/StageScreeningRoom';
import { go } from './App';
import type { FilmCtx } from './FilmPage';
import { usePaperwingProject } from './paperwing';
import { SaveBadge } from './SaveBadge';
import { Notice } from './ui';

export default function ScreeningTab({ ctx }: { ctx: FilmCtx }) {
  const { project, onUpdateProject, save } = usePaperwingProject(ctx);
  const clips = ctx.film.derived.stages.clips;
  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="max-w-3xl text-sm text-[#57534E]">
          {clips.done < clips.total
            ? `Watch with stills: ${clips.total - clips.done} scene${clips.total - clips.done > 1 ? 's play their keyframe' : ' plays its keyframe'} until its clip is made. Fix the words or a picture in Scenes, then Make clips.`
            : "Paperwing's Screening Room: the film as the pipeline puts it together. Its captions and music settings are saved as a new version."}
        </p>
        <SaveBadge save={save} />
      </div>
      {ctx.film.derived.film.state === 'outdated' && (
        <Notice tone="warn">The rendered film is older than some scenes; the next Run renders it again.</Notice>
      )}
      <StageScreeningRoom
        project={project}
        onUpdateProject={onUpdateProject}
        onJumpToStage={(stage) => go({ film: ctx.film.key, tab: stage === 'story' ? 'story' : 'scenes' })}
      />
    </div>
  );
}
