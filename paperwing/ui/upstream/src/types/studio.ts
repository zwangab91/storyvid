export type StoryLanguage = 'en' | 'zh';

export type StageId = 'auto' | 'story' | 'style' | 'keyframes' | 'motion' | 'screening';

export type CaptionMode = 'native' | 'bilingual' | 'en' | 'zh' | 'off';

export type MotionMode = 'cutout-2d' | 'ai-video';

export type ReferenceMode = 'auto' | 'full' | 'style-only';

export type AssetStatus = 'idle' | 'generating' | 'ready' | 'error';

export type ImageQualityTier = 'standard' | 'high';

export type VoiceName = 'Kore' | 'Zephyr' | 'Puck' | 'Charon' | 'Fenrir';

export type VideoDurationMode = 'auto' | '5s' | '8s' | '10s' | '12s' | '15s';

export type SceneMusicMood = 'heroic-warm' | 'somber-tense' | 'joyful-finale';

export interface MoodCueTrack {
  prompt: string;
  audio?: string;
  status: AssetStatus;
  error?: string;
}

export interface PaletteSwatch {
  name: string;
  hex: string;
  usage: string;
}

export interface CharacterProfile {
  id: string;
  name: string;
  role: string;
  description: string;
  referenceSheetImage?: string;
  referenceSheetStatus: AssetStatus;
  referenceSheetError?: string;
}

export interface StyleProfile {
  paperTexture: 'delicate' | 'rich-acrylic' | 'heavy-impasto';
  edgeStyle: 'crisp-scissor' | 'hand-torn-deckle';
  backdropStyle: 'archival-cream' | 'painted-wash' | 'storybook-mixed';
  characterBible: string;
  palette: PaletteSwatch[];
  styleNotes: string;
}

export interface StoryScene {
  id: string;
  index: number;
  title: string;
  narrationText: string;
  translationText: string;
  visualPrompt: string;
  motionPrompt: string;
  backgroundTone: 'daylight-paper' | 'moonlit-indigo' | 'warm-dusk';
  musicMood?: SceneMusicMood;
  characterIds?: string[];
  referenceMode?: ReferenceMode;
  lastResolvedReferenceMode?: 'full' | 'style-only';
  durationSec: number;
  keyframeImage?: string;
  keyframeStatus: AssetStatus;
  keyframeError?: string;
  videoClipUrl?: string;
  videoDurationSec?: number;
  videoRenderedNarrationText?: string;
  videoInteractionId?: string;
  videoStatus: AssetStatus;
  videoError?: string;
  motionMode: MotionMode;
  narrationAudio?: string;
  narrationDurationSec?: number;
  recordedNarrationText?: string;
  recordedPronunciationGuide?: string;
  oneTakeTrackId?: string;
  oneTakeStartSec?: number;
  oneTakeEndSec?: number;
  pauseAfterSec?: number;
  pronunciationNotes?: string;
  narrationStatus: AssetStatus;
  narrationError?: string;
}

export interface GroundingSource {
  title: string;
  uri: string;
}

export interface GroundingTrace {
  notes: string;
  sources: GroundingSource[];
  promptBeforeGrounding: string;
  promptAfterGrounding: string;
  characterBibleBefore?: string;
  characterBibleAfter?: string;
  generatedAt: number;
}

export interface ArchiveRef {
  series: string;
  project: string;
  autoSave: boolean;
  locked?: boolean;
  lastSyncedAt?: number;
}

export interface LocaleSceneAudio {
  narrationText: string;
  translationText?: string;
  narrationAudio?: string;
  narrationDurationSec?: number;
  recordedNarrationText?: string;
  recordedPronunciationGuide?: string;
  oneTakeTrackId?: string;
  oneTakeStartSec?: number;
  oneTakeEndSec?: number;
  pauseAfterSec?: number;
  pronunciationNotes?: string;
}

export interface LocaleAudioBundle {
  language: StoryLanguage;
  voiceName: VoiceName;
  pronunciationGuide?: string;
  masterNarrationTracks?: Record<string, string>;
  scenes: Record<string, LocaleSceneAudio>;
  updatedAt: number;
}

export interface ExportedRenderMeta {
  fileName: string;
  locale: StoryLanguage;
  format: 'mp4' | 'webm';
  fingerprint: string;
  sizeBytes: number;
  exportedAt: number;
}

export interface StoryProject {
  id: string;
  slug: string;
  title: string;
  nativeTitle: string;
  subtitle: string;
  language: StoryLanguage;
  activeAudioLocale?: StoryLanguage;
  audioLocales?: Partial<Record<StoryLanguage, LocaleAudioBundle>>;
  archiveRef?: ArchiveRef;
  exportedRenders?: Record<string, ExportedRenderMeta>;
  castLocked?: boolean;
  castSourceArchive?: string;
  isPilot: boolean;
  coverImage: string;
  sourceText: string;
  useSearchGrounding?: boolean;
  groundingSources?: GroundingSource[];
  groundingTrace?: GroundingTrace;
  voiceName: VoiceName;
  pronunciationGuide?: string;
  masterNarrationTracks?: Record<string, string>;
  imageQuality: ImageQualityTier;
  videoClipDuration: VideoDurationMode;
  styleProfile: StyleProfile;
  characters?: CharacterProfile[];
  referenceSheetImage?: string;
  referenceSheetStatus: AssetStatus;
  referenceSheetError?: string;
  musicPrompt: string;
  musicAudio?: string;
  musicStatus: AssetStatus;
  musicError?: string;
  musicCues?: Partial<Record<SceneMusicMood, MoodCueTrack>>;
  musicVolume: number;
  captionMode: CaptionMode;
  scenes: StoryScene[];
  updatedAt: number;
}
