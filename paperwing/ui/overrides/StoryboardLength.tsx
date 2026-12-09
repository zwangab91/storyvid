// Stage 01's Film length, beside Generate Storyboard (plugin.ts patches StageStoryBeats.tsx; a deviation,
// docs/ARCHITECTURE.md, Deviations: "beats"). Paperwing's Director condenses any story into 5 to 8 beats (about a
// minute of film); "From the story text" asks it for one beat per ~8 s of the story read aloud, so the whole story is
// told: the storyboard step's `beats` "story" (paperwing/service.py), the same as Auto Produce's Film length
// (overrides/RunDialog.tsx). The service counts the beats (pipeline.story_beats); this shows the same count.
import { Ruler } from 'lucide-react';
import type { StoryLanguage } from '../upstream/src/types/studio';
import { estimateSpeechSeconds } from '../upstream/src/utils/apiClient';

export type BeatsFrom = 'story' | 'paperwing';

const BEATS_RANGE = [5, 60] as const;
const STORY_BEAT_SEC = 8;

/** Python's round(): halves go to the even neighbour, so this matches pipeline.story_beats. */
function roundHalfEven(x: number): number {
  const f = Math.floor(x);
  const d = x - f;
  return d > 0.5 ? f + 1 : d < 0.5 ? f : f % 2 === 0 ? f : f + 1;
}

/** How many beats "From the story text" asks for (pipeline.story_beats). */
export function storyBeats(sourceText: string, language: StoryLanguage): number {
  const secs = estimateSpeechSeconds(sourceText || '', language);
  return Math.max(BEATS_RANGE[0], Math.min(BEATS_RANGE[1], roundHalfEven(secs / STORY_BEAT_SEC)));
}

export function StoryboardLength({
  sourceText,
  language,
  value,
  onChange,
  disabled,
}: {
  sourceText: string;
  language: StoryLanguage;
  value: BeatsFrom;
  onChange: (v: BeatsFrom) => void;
  disabled?: boolean;
}) {
  const n = storyBeats(sourceText, language);
  return (
    <label
      className="inline-flex items-center gap-2 text-xs font-medium text-[#18181B] select-none"
      title={
        "Paperwing's Director condenses any story into 5 to 8 beats (about a minute of film). From the story text " +
        'asks for one beat per ~8 s of the story read aloud, so the whole story is told.'
      }
    >
      <Ruler className="h-3.5 w-3.5 text-[#57534E]" />
      <span>Film length</span>
      <select
        value={value}
        disabled={disabled}
        onChange={(e) => onChange(e.target.value === 'paperwing' ? 'paperwing' : 'story')}
        className="rounded-md border border-[#E4E1DA] bg-white px-2 py-1 text-xs text-[#18181B] focus:border-[#18181B] focus:outline-none cursor-pointer disabled:opacity-50"
        aria-label="Film length"
      >
        <option value="story">From the story text: about {n} beats</option>
        <option value="paperwing">Paperwing's: 5 to 8 beats</option>
      </select>
    </label>
  );
}
