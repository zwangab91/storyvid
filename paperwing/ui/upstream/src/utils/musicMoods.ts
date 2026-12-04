import type { MoodCueTrack, SceneMusicMood, StoryLanguage, StoryProject, StoryScene } from '../types/studio';

export const MUSIC_MOOD_ORDER: SceneMusicMood[] = [
  'heroic-warm',
  'somber-tense',
  'joyful-finale',
];

export const MUSIC_MOOD_META: Record<
  SceneMusicMood,
  { label: string; shortLabel: string; description: string }
> = {
  'heroic-warm': {
    label: 'Warm & Adventurous',
    shortLabel: 'Warm',
    description: 'Curiosity, opening wonder, and active journey beats.',
  },
  'somber-tense': {
    label: 'Somber & Tense',
    shortLabel: 'Somber',
    description: 'Storms, thirst, danger, exhaustion, and tender sacrifice.',
  },
  'joyful-finale': {
    label: 'Joyful & Uplifting',
    shortLabel: 'Uplifting',
    description: 'Blooming transformation, reunion, and warm closing resolution.',
  },
};

export function normalizeSceneMusicMood(value: unknown): SceneMusicMood {
  if (value === 'somber-tense' || value === 'joyful-finale' || value === 'heroic-warm') {
    return value;
  }
  return 'heroic-warm';
}

export function getSceneMusicMood(scene: Pick<StoryScene, 'musicMood'>): SceneMusicMood {
  return normalizeSceneMusicMood(scene.musicMood);
}

export function deriveDefaultMoodPrompt(
  baseMusicPrompt: string,
  mood: SceneMusicMood,
  language: StoryLanguage
): string {
  const cleanBase = (baseMusicPrompt || '').trim();
  const ensembleFallback =
    language === 'zh'
      ? 'gentle Chinese guzheng, warm bamboo flute, soft chamber strings, and light wooden percussion'
      : 'warm wooden glockenspiel, soft clarinet, gentle harp, and delicate pizzicato strings';

  const core = cleanBase || `Acoustic children storybook chamber score with ${ensembleFallback}`;

  if (mood === 'somber-tense') {
    return `Poignant, hushed minor-key acoustic storybook chamber variation rooted in the same instrumental palette (${core}): slow reflective legato phrasing, sustained low strings or resonant solo flute/guzheng, tender dramatic tension and emotional restraint, zero bouncy percussion, no vocals, 30 seconds loopable.`;
  }

  if (mood === 'joyful-finale') {
    return `Radiant, heartwarming acoustic storybook finale rooted in the same instrumental palette (${core}): blooming major-key resolution, shimmering delicate glockenspiel and woodwinds, peaceful uplifting wonder, soft dynamics under narration, no vocals, 30 seconds loopable.`;
  }

  return `${core} Warm, curious, gently rhythmic storybook pulse for opening and journey scenes, soft dynamics under narration, no vocals, 30 seconds loopable.`;
}

export function getActiveProjectMoods(project: Pick<StoryProject, 'scenes'>): SceneMusicMood[] {
  const used = new Set<SceneMusicMood>();
  for (const scene of project.scenes) {
    used.add(getSceneMusicMood(scene));
  }
  const ordered = MUSIC_MOOD_ORDER.filter((m) => used.has(m));
  return ordered.length > 0 ? ordered : ['heroic-warm'];
}

export function getMoodCueTrack(
  project: Pick<StoryProject, 'musicCues' | 'musicPrompt' | 'musicAudio' | 'musicStatus' | 'musicError' | 'language'>,
  mood: SceneMusicMood
): MoodCueTrack {
  const existing = project.musicCues?.[mood];
  if (existing) {
    return {
      ...existing,
      prompt: existing.prompt || deriveDefaultMoodPrompt(project.musicPrompt, mood, project.language),
    };
  }
  // Backward compatibility: surface legacy single soundtrack on heroic-warm if no per-mood cues exist yet
  const hasAnyCueAudio = Boolean(
    project.musicCues && Object.values(project.musicCues).some((c) => Boolean(c?.audio))
  );
  if (mood === 'heroic-warm' && !hasAnyCueAudio && project.musicAudio) {
    return {
      prompt: project.musicPrompt || deriveDefaultMoodPrompt('', mood, project.language),
      audio: project.musicAudio,
      status: project.musicStatus || 'ready',
      error: project.musicError,
    };
  }
  return {
    prompt: deriveDefaultMoodPrompt(project.musicPrompt, mood, project.language),
    status: 'idle',
  };
}

/**
 * Resolves the best available audio data URL for a scene's mood, gracefully falling back
 * to the legacy single soundtrack or any already-composed cue so partial scores always play smoothly.
 */
export function resolveAudioForMood(
  project: Pick<StoryProject, 'musicCues' | 'musicAudio'>,
  mood: SceneMusicMood
): { key: string; url: string } | null {
  const exact = project.musicCues?.[mood]?.audio;
  if (exact) {
    return { key: mood, url: exact };
  }
  if (project.musicAudio) {
    return { key: 'legacy-default', url: project.musicAudio };
  }
  for (const fallbackMood of MUSIC_MOOD_ORDER) {
    const candidate = project.musicCues?.[fallbackMood]?.audio;
    if (candidate) {
      return { key: fallbackMood, url: candidate };
    }
  }
  return null;
}

export function countReadyActiveMoodCues(project: StoryProject): {
  ready: number;
  total: number;
  activeMoods: SceneMusicMood[];
} {
  const activeMoods = getActiveProjectMoods(project);
  const ready = activeMoods.filter((m) => Boolean(getMoodCueTrack(project, m).audio)).length;
  return { ready, total: activeMoods.length, activeMoods };
}

export interface MusicTransitionProfile {
  kind: 'hold' | 'crossfade' | 'v-fade';
  /** Outgoing track taper duration in seconds */
  fadeOutSec: number;
  /** Brief quiet breath between outgoing fade-out and incoming swell (for V-fade emotional turns) */
  dipHoldSec: number;
  /** Incoming track swell duration in seconds */
  fadeInSec: number;
  /** Seconds BEFORE the scene cut to begin gently tapering the outgoing cue (musical anticipation) */
  preLeadSec: number;
}

/**
 * Computes a story-driven musical transition profile between two consecutive scenes.
 * - Same mood: continuous uninterrupted phrase ('hold')
 * - Sharp emotional turn (entering or leaving 'somber-tense'): V-fade dip-and-swell so happy and sad cues never collide
 * - Gentle tonal shift ('heroic-warm' <-> 'joyful-finale'): smooth proportional musical overlap ('crossfade')
 */
export function computeMusicTransitionProfile(
  fromMood: SceneMusicMood | null | undefined,
  toMood: SceneMusicMood | null | undefined
): MusicTransitionProfile {
  const a = normalizeSceneMusicMood(fromMood);
  const b = normalizeSceneMusicMood(toMood);

  if (!fromMood || a === b) {
    return {
      kind: 'hold',
      fadeOutSec: 0.45,
      dipHoldSec: 0,
      fadeInSec: 0.45,
      preLeadSec: 0,
    };
  }

  // Sharp dramatic turn (warm/joyful <-> somber/tense): taper outgoing early, breathe, then swell incoming
  if (a === 'somber-tense' || b === 'somber-tense') {
    return {
      kind: 'v-fade',
      fadeOutSec: 1.45,
      dipHoldSec: 0.35,
      fadeInSec: 1.85,
      preLeadSec: 1.0,
    };
  }

  // Gentle tonal shift (heroic-warm <-> joyful-finale): lush proportional overlap
  return {
    kind: 'crossfade',
    fadeOutSec: 2.2,
    dipHoldSec: 0,
    fadeInSec: 2.2,
    preLeadSec: 0.75,
  };
}

/**
 * Computes a natural picture-book breathing pause after `scene` finishes speaking,
 * adapting to the narrative transition rather than using a single rigid pause everywhere.
 * - Honors the narrator's actual measured pause (`scene.pauseAfterSec`) when recorded via One-Take Session.
 * - Otherwise adapts dynamically to dramatic shifts, backdrop/time changes, transformations, or continuous flow.
 */
export function computeNaturalScenePauseSec(
  scene: Pick<StoryScene, 'pauseAfterSec' | 'musicMood' | 'backgroundTone' | 'characterIds'>,
  nextScene?: Pick<StoryScene, 'musicMood' | 'backgroundTone' | 'characterIds'> | null
): number {
  if (typeof scene.pauseAfterSec === 'number' && Number.isFinite(scene.pauseAfterSec)) {
    return Math.max(0.35, Math.min(1.65, Math.round(scene.pauseAfterSec * 100) / 100));
  }

  // Closing cadence on the final beat before End Card blooms
  if (!nextScene) {
    return 0.95;
  }

  const currMood = getSceneMusicMood(scene);
  const nextMood = getSceneMusicMood(nextScene);

  // Sharp emotional shift (e.g., daylight wonder -> stormy tragedy, or sorrow -> hopeful rebirth)
  if (currMood !== nextMood && (currMood === 'somber-tense' || nextMood === 'somber-tense')) {
    return 1.15;
  }

  // Major reveal / joyful finale entrance
  if (currMood !== nextMood && nextMood === 'joyful-finale') {
    return 1.1;
  }

  // Time-of-day / setting shift or cast transformation between consecutive beats
  const currCast = Array.isArray(scene.characterIds) ? scene.characterIds : [];
  const nextCast = Array.isArray(nextScene.characterIds) ? nextScene.characterIds : [];
  const castChangedCompletely =
    currCast.length > 0 &&
    nextCast.length > 0 &&
    !currCast.some((id) => nextCast.includes(id));

  if (scene.backgroundTone !== nextScene.backgroundTone || castChangedCompletely) {
    return 0.9;
  }

  // Continuous flowing sequence (same mood & setting): brisk, natural rhythmic breath
  return 0.55;
}
