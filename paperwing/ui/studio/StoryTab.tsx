// Story & cast: Paperwing's stage 01 (the story and its beats) and stage 02 (the look and the cast), as they are.
// Their edits are saved as versions; their paid buttons point to Run (overrides/apiClient.studio.ts).
import { useState } from 'react';
import { StageStoryBeats } from '../upstream/src/components/StageStoryBeats';
import { StageStyleBible } from '../upstream/src/components/StageStyleBible';
import type { FilmCtx } from './FilmPage';
import { usePaperwingProject } from './paperwing';
import { SaveBadge } from './SaveBadge';
import { cx } from './ui';

export default function StoryTab({ ctx }: { ctx: FilmCtx }) {
  const { project, onUpdateProject, save } = usePaperwingProject(ctx);
  const [part, setPart] = useState<'story' | 'cast'>('story');
  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex gap-1.5" role="tablist">
          {(
            [
              ['story', 'Story and scenes'],
              ['cast', 'Look and cast'],
            ] as const
          ).map(([id, label]) => (
            <button
              key={id}
              role="tab"
              aria-selected={part === id}
              onClick={() => setPart(id)}
              className={cx(
                'rounded-full border px-3.5 py-1.5 text-sm font-semibold',
                part === id ? 'border-[#18181B] bg-[#18181B] text-white' : 'border-[#E4E1DA] bg-white text-[#57534E] hover:border-[#18181B]',
              )}
            >
              {label}
            </button>
          ))}
        </div>
        <SaveBadge save={save} />
      </div>
      {!ctx.canEdit && (
        <p className="text-sm text-[#57534E]">
          <button className="font-semibold text-[#18181B] underline" onClick={ctx.onSignIn}>
            Sign in
          </button>{' '}
          to save edits. Paid steps (a new storyboard, cast sheets) run from Run, which shows the price first.
        </p>
      )}
      {part === 'story' ? (
        <StageStoryBeats project={project} onUpdateProject={onUpdateProject} onNextStage={() => setPart('cast')} />
      ) : (
        <StageStyleBible project={project} onUpdateProject={onUpdateProject} onNextStage={() => ctx.openRun('pictures')} />
      )}
    </div>
  );
}
