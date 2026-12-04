import type {
  CharacterProfile,
  ImageQualityTier,
  SceneMusicMood,
  StageId,
  StoryProject,
  StoryScene,
  VideoDurationMode,
  VoiceName,
} from '../types/studio';
import {
  computeTargetVideoDurationSec,
  measureAudioDuration,
  measureVideoDuration,
  requestAcousticMusic,
  requestExtractCast,
  requestOneTakeNarrationSession,
  requestSceneKeyframe,
  requestSceneNarration,
  requestSceneVideo,
  requestSplitBeat,
  requestStoryboard,
  requestStyleSheet,
} from './apiClient';
import {
  getActiveProjectMoods,
  getMoodCueTrack,
  MUSIC_MOOD_META,
  normalizeSceneMusicMood,
} from './musicMoods';
import {
  isScenePronunciationOutdated,
  normalizePronunciationGuide,
} from './pronunciationGuide';

export type AutoPipelineMode = 'smart-complete' | 'fresh-rebuild';

export type AutoPipelineStepId =
  | 'storyboard'
  | 'narration'
  | 'cast-sheets'
  | 'keyframes'
  | 'animation'
  | 'music';

export type AutoPipelineStepStatus =
  | 'pending'
  | 'running'
  | 'completed'
  | 'skipped'
  | 'error';

export interface AutoPipelineStepState {
  id: AutoPipelineStepId;
  stepNum: string;
  stageId: StageId;
  label: string;
  detail: string;
  status: AutoPipelineStepStatus;
  completedItems?: number;
  totalItems?: number;
  error?: string;
}

export interface AutoSelectedParams {
  voiceName: VoiceName;
  imageQuality: ImageQualityTier;
  videoClipDuration: VideoDurationMode;
  useSearchGrounding: boolean;
  musicCueCount: number;
}

export interface AutoPipelineRunState {
  projectId: string;
  projectTitle: string;
  mode: AutoPipelineMode;
  status: 'running' | 'completed' | 'cancelled' | 'error';
  startedAt: number;
  finishedAt?: number;
  currentStepId: AutoPipelineStepId | null;
  steps: AutoPipelineStepState[];
  autoParams: AutoSelectedParams;
  summaryError?: string;
  hadWarnings?: boolean;
}

const MAX_SINGLE_SHOT_VOICE_SEC = 13.8;

export function resolveAutoParameters(project: StoryProject): AutoSelectedParams {
  const voiceName: VoiceName =
    project.voiceName || (project.language === 'zh' ? 'Kore' : 'Zephyr');
  const useSearchGrounding =
    project.useSearchGrounding !== undefined ? project.useSearchGrounding : true;
  const activeMoods = getActiveProjectMoods(project);

  return {
    voiceName,
    imageQuality: 'high',
    videoClipDuration: 'auto',
    useSearchGrounding,
    musicCueCount: activeMoods.length,
  };
}

export function isPlaceholderCustomStoryboard(project: StoryProject): boolean {
  return (
    !project.isPilot &&
    project.scenes.length === 1 &&
    project.scenes[0].title === 'Opening Scene' &&
    !project.scenes[0].narrationAudio &&
    !project.scenes[0].keyframeImage
  );
}

function isSceneVoiceFresh(project: StoryProject, scene: StoryScene): boolean {
  if (!scene.narrationAudio) return false;
  if (!scene.narrationDurationSec || scene.narrationDurationSec > MAX_SINGLE_SHOT_VOICE_SEC) {
    return false;
  }
  if (
    scene.recordedNarrationText !== undefined &&
    scene.recordedNarrationText !== scene.narrationText
  ) {
    return false;
  }
  const currentGuide = normalizePronunciationGuide(
    project.pronunciationGuide,
    scene.pronunciationNotes
  );
  if (
    isScenePronunciationOutdated({
      narrationText: scene.narrationText,
      hasAudio: true,
      recordedPronunciationGuide: scene.recordedPronunciationGuide,
      currentGuide,
    })
  ) {
    return false;
  }
  return true;
}

function isSceneVideoFresh(scene: StoryScene): boolean {
  if (!scene.videoClipUrl) return false;
  if (
    scene.videoRenderedNarrationText !== undefined &&
    scene.videoRenderedNarrationText !== scene.narrationText
  ) {
    return false;
  }
  return true;
}

export function buildIdleStepsForProject(project: StoryProject): AutoPipelineStepState[] {
  const isPlaceholder = isPlaceholderCustomStoryboard(project);
  const totalScenes = project.scenes.length;
  const voicedCount = project.scenes.filter((s) => isSceneVoiceFresh(project, s)).length;
  const castChars = project.characters ?? [];
  const readyCastSheets = castChars.filter((c) => Boolean(c.referenceSheetImage)).length;
  const keyframesReady = project.scenes.filter((s) => Boolean(s.keyframeImage)).length;
  const videosReady = project.scenes.filter((s) => isSceneVideoFresh(s)).length;
  const activeMoods = getActiveProjectMoods(project);
  const readyMoods = activeMoods.filter((m) => Boolean(getMoodCueTrack(project, m).audio)).length;

  const storyboardReady = totalScenes > 0 && !isPlaceholder;
  const voicesReady = storyboardReady && voicedCount === totalScenes;
  const sheetsReady =
    castChars.length > 0
      ? readyCastSheets === castChars.length
      : Boolean(project.referenceSheetImage);
  const allKeyframesReady = storyboardReady && keyframesReady === totalScenes;
  const allVideosReady = storyboardReady && videosReady === totalScenes;
  const allMusicReady = readyMoods === activeMoods.length && activeMoods.length > 0;

  return [
    {
      id: 'storyboard',
      stepNum: '01',
      stageId: 'story',
      label: 'Storyboard & Cast Breakdown',
      detail: storyboardReady
        ? `${totalScenes} beats${castChars.length > 0 ? ` · ${castChars.length} cast members` : ''}`
        : 'Will break manuscript into beats, cast bible & mood cues',
      status: storyboardReady ? 'completed' : 'pending',
      completedItems: storyboardReady ? totalScenes : 0,
      totalItems: storyboardReady ? totalScenes : undefined,
    },
    {
      id: 'narration',
      stepNum: '02',
      stageId: 'story',
      label: 'Continuous One-Take Voiceover',
      detail: voicesReady
        ? `${voicedCount}/${totalScenes} beats locked (≤15s)`
        : `${voicedCount}/${totalScenes} beats voiced · auto-splits >13.8s`,
      status: voicesReady ? 'completed' : 'pending',
      completedItems: voicedCount,
      totalItems: totalScenes,
    },
    {
      id: 'cast-sheets',
      stepNum: '03',
      stageId: 'style',
      label: 'Character Model Sheets',
      detail:
        castChars.length > 0
          ? `${readyCastSheets}/${castChars.length} cast sheets locked`
          : sheetsReady
            ? 'Reference sheet ready'
            : 'Will lock hand-painted collage style sheet',
      status: sheetsReady ? 'completed' : 'pending',
      completedItems: castChars.length > 0 ? readyCastSheets : sheetsReady ? 1 : 0,
      totalItems: castChars.length > 0 ? castChars.length : 1,
    },
    {
      id: 'keyframes',
      stepNum: '04',
      stageId: 'keyframes',
      label: 'Collage Keyframes',
      detail: `${keyframesReady}/${totalScenes} scenes illustrated`,
      status: allKeyframesReady ? 'completed' : 'pending',
      completedItems: keyframesReady,
      totalItems: totalScenes,
    },
    {
      id: 'animation',
      stepNum: '05',
      stageId: 'motion',
      label: 'AI Cutout Animation',
      detail: `${videosReady}/${totalScenes} voice-matched clips rendered`,
      status: allVideosReady ? 'completed' : 'pending',
      completedItems: videosReady,
      totalItems: totalScenes,
    },
    {
      id: 'music',
      stepNum: '06',
      stageId: 'screening',
      label: 'Acoustic Score Cues',
      detail: `${readyMoods}/${activeMoods.length} emotional mood cues composed`,
      status: allMusicReady ? 'completed' : 'pending',
      completedItems: readyMoods,
      totalItems: activeMoods.length,
    },
  ];
}

function createInitialRunState(
  project: StoryProject,
  mode: AutoPipelineMode,
  autoParams: AutoSelectedParams
): AutoPipelineRunState {
  const steps: AutoPipelineStepState[] = [
    {
      id: 'storyboard',
      stepNum: '01',
      stageId: 'story',
      label: 'Storyboard & Cast Breakdown',
      detail: 'Queued',
      status: 'pending',
    },
    {
      id: 'narration',
      stepNum: '02',
      stageId: 'story',
      label: 'Continuous One-Take Voiceover',
      detail: 'Queued',
      status: 'pending',
    },
    {
      id: 'cast-sheets',
      stepNum: '03',
      stageId: 'style',
      label: 'Character Model Sheets',
      detail: 'Queued',
      status: 'pending',
    },
    {
      id: 'keyframes',
      stepNum: '04',
      stageId: 'keyframes',
      label: 'Collage Keyframes',
      detail: 'Queued',
      status: 'pending',
    },
    {
      id: 'animation',
      stepNum: '05',
      stageId: 'motion',
      label: 'AI Cutout Animation',
      detail: 'Queued',
      status: 'pending',
    },
    {
      id: 'music',
      stepNum: '06',
      stageId: 'screening',
      label: 'Acoustic Score Cues',
      detail: 'Queued',
      status: 'pending',
    },
  ];

  return {
    projectId: project.id,
    projectTitle:
      project.nativeTitle === project.title
        ? project.title
        : `${project.nativeTitle} (${project.title})`,
    mode,
    status: 'running',
    startedAt: Date.now(),
    currentStepId: 'storyboard',
    steps,
    autoParams,
  };
}

export interface RunAutoPipelineOptions {
  initialProject: StoryProject;
  mode: AutoPipelineMode;
  signal: AbortSignal;
  updateProject: (updater: (prev: StoryProject) => StoryProject) => void;
  onProgress: (state: AutoPipelineRunState) => void;
}

export async function runAutoEndToEndPipeline({
  initialProject,
  mode,
  signal,
  updateProject,
  onProgress,
}: RunAutoPipelineOptions): Promise<AutoPipelineRunState> {
  const autoParams = resolveAutoParameters(initialProject);
  let working: StoryProject = {
    ...initialProject,
    voiceName: autoParams.voiceName,
    imageQuality: autoParams.imageQuality,
    videoClipDuration: autoParams.videoClipDuration,
    useSearchGrounding: autoParams.useSearchGrounding,
  };

  let runState = createInitialRunState(working, mode, autoParams);

  const emit = () => {
    onProgress({
      ...runState,
      steps: runState.steps.map((s) => ({ ...s })),
      autoParams: {
        ...runState.autoParams,
        musicCueCount: getActiveProjectMoods(working).length,
      },
    });
  };

  const setStep = (id: AutoPipelineStepId, patch: Partial<AutoPipelineStepState>) => {
    runState = {
      ...runState,
      currentStepId: patch.status === 'running' ? id : runState.currentStepId,
      steps: runState.steps.map((s) => (s.id === id ? { ...s, ...patch } : s)),
    };
    emit();
  };

  const commitProject = (updater: (prev: StoryProject) => StoryProject) => {
    working = updater(working);
    updateProject(updater);
  };

  const cleanupGeneratingFlags = () => {
    commitProject((prev) => ({
      ...prev,
      referenceSheetStatus:
        prev.referenceSheetStatus === 'generating'
          ? prev.referenceSheetImage
            ? 'ready'
            : 'idle'
          : prev.referenceSheetStatus,
      musicStatus:
        prev.musicStatus === 'generating'
          ? prev.musicAudio
            ? 'ready'
            : 'idle'
          : prev.musicStatus,
      musicCues: prev.musicCues
        ? (Object.fromEntries(
            Object.entries(prev.musicCues).map(([mood, track]) => [
              mood,
              track && track.status === 'generating'
                ? { ...track, status: track.audio ? 'ready' : 'idle' }
                : track,
            ])
          ) as StoryProject['musicCues'])
        : prev.musicCues,
      characters: prev.characters?.map((c) =>
        c.referenceSheetStatus === 'generating'
          ? { ...c, referenceSheetStatus: c.referenceSheetImage ? 'ready' : 'idle' }
          : c
      ),
      scenes: prev.scenes.map((s) => ({
        ...s,
        narrationStatus:
          s.narrationStatus === 'generating'
            ? s.narrationAudio
              ? 'ready'
              : 'idle'
            : s.narrationStatus,
        keyframeStatus:
          s.keyframeStatus === 'generating'
            ? s.keyframeImage
              ? 'ready'
              : 'idle'
            : s.keyframeStatus,
        videoStatus:
          s.videoStatus === 'generating'
            ? s.videoClipUrl
              ? 'ready'
              : 'idle'
            : s.videoStatus,
      })),
    }));
  };

  const markCancelled = (): AutoPipelineRunState => {
    cleanupGeneratingFlags();
    runState = {
      ...runState,
      status: 'cancelled',
      finishedAt: Date.now(),
      currentStepId: null,
      steps: runState.steps.map((s) =>
        s.status === 'running' ? { ...s, status: 'pending', detail: 'Stopped by user' } : s
      ),
    };
    emit();
    return runState;
  };

  // Persist auto-selected parameters immediately
  commitProject((prev) => ({
    ...prev,
    voiceName: autoParams.voiceName,
    imageQuality: autoParams.imageQuality,
    videoClipDuration: autoParams.videoClipDuration,
    useSearchGrounding: autoParams.useSearchGrounding,
    updatedAt: Date.now(),
  }));
  emit();

  let hadWarnings = false;

  try {
    // =========================================================================
    // STEP 1: STORYBOARD & CAST BREAKDOWN
    // =========================================================================
    const needsStoryboard =
      mode === 'fresh-rebuild' ||
      working.scenes.length === 0 ||
      isPlaceholderCustomStoryboard(working);

    if (needsStoryboard) {
      if (!working.sourceText.trim()) {
        throw new Error('Source Story Manuscript is empty. Paste a story first.');
      }

      setStep('storyboard', {
        status: 'running',
        detail: autoParams.useSearchGrounding
          ? 'Verifying canonical story details & breaking into beats...'
          : 'Breaking story manuscript into illustrated beats & cast...',
      });

      const result = await requestStoryboard(
        {
          title: working.title,
          nativeTitle: working.nativeTitle,
          language: working.language,
          sourceText: working.sourceText,
          useSearchGrounding: autoParams.useSearchGrounding,
        },
        signal
      );

      if (signal.aborted) return markCancelled();

      if (!Array.isArray(result?.scenes) || result.scenes.length === 0) {
        throw new Error('Storyboard generation returned no scenes. Please try again.');
      }

      const stamp = Date.now();
      const nextScenes: StoryScene[] = result.scenes.map((scene, idx) => ({
        id: `${working.id}-s-${stamp}-${idx + 1}`,
        index: idx + 1,
        title: scene.title,
        narrationText: scene.narrationText,
        translationText: scene.translationText || '',
        visualPrompt: scene.visualPrompt,
        motionPrompt: scene.motionPrompt,
        backgroundTone:
          scene.backgroundTone === 'moonlit-indigo' || scene.backgroundTone === 'warm-dusk'
            ? scene.backgroundTone
            : 'daylight-paper',
        musicMood: normalizeSceneMusicMood(scene.musicMood),
        characterIds: Array.isArray(scene.characterIds) ? scene.characterIds : undefined,
        referenceMode:
          scene.referenceMode === 'full' || scene.referenceMode === 'style-only'
            ? scene.referenceMode
            : 'auto',
        durationSec: Math.max(3, Math.min(15, Number(scene.durationSec) || 6)),
        keyframeStatus: 'idle',
        videoStatus: 'idle',
        motionMode: 'cutout-2d',
        narrationStatus: 'idle',
      }));

      commitProject((prev) => {
        const nextCharacterBible = result.characterBible || prev.styleProfile.characterBible;
        const hasGroundingTrace = Boolean(
          result.groundingNotes ||
            (result.groundingSources && result.groundingSources.length > 0) ||
            (result.promptBeforeGrounding && result.promptAfterGrounding)
        );
        const existingCharById = new Map((prev.characters ?? []).map((c) => [c.id, c]));
        const nextCharacters: CharacterProfile[] | undefined =
          Array.isArray(result.characters) && result.characters.length > 0
            ? result.characters.map((c) => {
                const prevChar = existingCharById.get(c.id);
                const keepExistingSheet =
                  mode !== 'fresh-rebuild' &&
                  prevChar &&
                  prevChar.description.trim() === c.description.trim() &&
                  Boolean(prevChar.referenceSheetImage);
                return {
                  id: c.id,
                  name: c.name,
                  role: c.role,
                  description: c.description,
                  referenceSheetImage: keepExistingSheet ? prevChar.referenceSheetImage : undefined,
                  referenceSheetStatus: keepExistingSheet ? 'ready' : 'idle',
                };
              })
            : prev.characters;

        const nextMusicCues = result.musicCuePrompts
          ? {
              'heroic-warm': {
                prompt: result.musicCuePrompts.heroicWarm || result.musicPrompt || prev.musicPrompt,
                audio: mode === 'fresh-rebuild' ? undefined : prev.musicCues?.['heroic-warm']?.audio,
                status:
                  mode !== 'fresh-rebuild' && prev.musicCues?.['heroic-warm']?.audio
                    ? ('ready' as const)
                    : ('idle' as const),
              },
              'somber-tense': {
                prompt:
                  result.musicCuePrompts.somberTense || prev.musicCues?.['somber-tense']?.prompt || '',
                audio: mode === 'fresh-rebuild' ? undefined : prev.musicCues?.['somber-tense']?.audio,
                status:
                  mode !== 'fresh-rebuild' && prev.musicCues?.['somber-tense']?.audio
                    ? ('ready' as const)
                    : ('idle' as const),
              },
              'joyful-finale': {
                prompt:
                  result.musicCuePrompts.joyfulFinale ||
                  prev.musicCues?.['joyful-finale']?.prompt ||
                  '',
                audio:
                  mode === 'fresh-rebuild' ? undefined : prev.musicCues?.['joyful-finale']?.audio,
                status:
                  mode !== 'fresh-rebuild' && prev.musicCues?.['joyful-finale']?.audio
                    ? ('ready' as const)
                    : ('idle' as const),
              },
            }
          : mode === 'fresh-rebuild'
            ? undefined
            : prev.musicCues;

        return {
          ...prev,
          characters: nextCharacters,
          masterNarrationTracks: undefined,
          musicPrompt: result.musicPrompt || prev.musicPrompt,
          musicAudio: mode === 'fresh-rebuild' ? undefined : prev.musicAudio,
          musicStatus: mode === 'fresh-rebuild' ? 'idle' : prev.musicStatus,
          musicCues: nextMusicCues,
          groundingSources: result.groundingSources ?? [],
          groundingTrace: hasGroundingTrace
            ? {
                notes: result.groundingNotes || '',
                sources: result.groundingSources ?? [],
                promptBeforeGrounding: result.promptBeforeGrounding || '',
                promptAfterGrounding: result.promptAfterGrounding || '',
                characterBibleBefore: prev.styleProfile.characterBible,
                characterBibleAfter: nextCharacterBible,
                generatedAt: Date.now(),
              }
            : undefined,
          referenceSheetImage: mode === 'fresh-rebuild' ? undefined : prev.referenceSheetImage,
          referenceSheetStatus: mode === 'fresh-rebuild' ? 'idle' : prev.referenceSheetStatus,
          referenceSheetError: undefined,
          styleProfile: {
            ...prev.styleProfile,
            characterBible: nextCharacterBible,
            styleNotes: result.styleNotes || prev.styleProfile.styleNotes,
            palette: result.palette?.length ? result.palette.slice(0, 5) : prev.styleProfile.palette,
          },
          scenes: nextScenes,
          updatedAt: Date.now(),
        };
      });

      const castCount = working.characters?.length ?? 0;
      setStep('storyboard', {
        status: 'completed',
        detail: `${working.scenes.length} beats${castCount > 0 ? ` · ${castCount} cast members` : ''}`,
        completedItems: working.scenes.length,
        totalItems: working.scenes.length,
      });
    } else {
      // If storyboard exists but characters[] was never extracted yet, auto-extract cast cleanly
      if (!working.characters || working.characters.length === 0) {
        setStep('storyboard', {
          status: 'running',
          detail: 'Detecting story cast & tagging existing scenes...',
        });
        try {
          const castRes = await requestExtractCast(
            {
              storyTitle: working.title,
              characterBible: working.styleProfile.characterBible,
              scenes: working.scenes.map((s) => ({
                id: s.id,
                title: s.title,
                narrationText: s.narrationText,
                visualPrompt: s.visualPrompt,
              })),
            },
            signal
          );
          if (signal.aborted) return markCancelled();

          if (castRes.characters.length > 0) {
            commitProject((prev) => ({
              ...prev,
              characters: castRes.characters.map((c) => ({
                id: c.id,
                name: c.name,
                role: c.role,
                description: c.description,
                referenceSheetStatus: 'idle',
              })),
              scenes: prev.scenes.map((scene) => {
                const tagged = castRes.sceneTags[scene.id];
                if (!Array.isArray(tagged)) return scene;
                return {
                  ...scene,
                  characterIds: tagged,
                  referenceMode: tagged.length > 0 ? ('full' as const) : ('style-only' as const),
                };
              }),
              updatedAt: Date.now(),
            }));
          }
        } catch {
          if (signal.aborted) return markCancelled();
          // Non-fatal: fallback to single character bible reference sheet
        }
      }

      const castCount = working.characters?.length ?? 0;
      setStep('storyboard', {
        status: 'skipped',
        detail: `Kept ${working.scenes.length} existing beats${castCount > 0 ? ` · ${castCount} cast` : ''}`,
        completedItems: working.scenes.length,
        totalItems: working.scenes.length,
      });
    }

    if (signal.aborted) return markCancelled();

    // =========================================================================
    // STEP 2: CONTINUOUS ONE-TAKE VOICEOVER + AUTO-SPLIT (>13.8s)
    // =========================================================================
    const activeNarrationScenes = working.scenes.filter((s) => s.narrationText.trim());
    const allVoicesFresh =
      activeNarrationScenes.length > 0 &&
      activeNarrationScenes.every((s) => isSceneVoiceFresh(working, s));

    if (mode === 'smart-complete' && allVoicesFresh) {
      setStep('narration', {
        status: 'skipped',
        detail: `All ${activeNarrationScenes.length} voiceovers already locked`,
        completedItems: activeNarrationScenes.length,
        totalItems: activeNarrationScenes.length,
      });
    } else if (activeNarrationScenes.length > 0) {
      setStep('narration', {
        status: 'running',
        detail: `Recording One-Take studio chapters (${activeNarrationScenes.length} beats, ${autoParams.voiceName})...`,
        completedItems: 0,
        totalItems: activeNarrationScenes.length,
      });

      commitProject((prev) => ({
        ...prev,
        scenes: prev.scenes.map((s) =>
          s.narrationText.trim()
            ? { ...s, narrationStatus: 'generating', narrationError: undefined }
            : s
        ),
      }));

      const voiceRes = await requestOneTakeNarrationSession(
        {
          scenes: activeNarrationScenes.map((s) => ({
            id: s.id,
            title: s.title,
            narrationText: s.narrationText,
            musicMood: s.musicMood,
            pronunciationNotes: s.pronunciationNotes,
          })),
          language: working.language,
          voiceName: autoParams.voiceName,
          pronunciationGuide: working.pronunciationGuide?.trim() || undefined,
        },
        signal
      );

      if (signal.aborted) return markCancelled();

      const measuredMap = new Map<
        string,
        {
          audioDataUrl: string;
          durationSec: number;
          pauseAfterSec?: number;
          masterTrackId?: string;
          masterStartSec?: number;
          masterEndSec?: number;
        }
      >();

      if (!Array.isArray(voiceRes?.segments) || voiceRes.segments.length === 0) {
        throw new Error('One-Take narration session returned no voiceover segments. Please try again.');
      }

      for (const seg of voiceRes.segments) {
        const hasMasterSpan =
          Boolean(seg.masterTrackId) &&
          typeof seg.masterStartSec === 'number' &&
          typeof seg.masterEndSec === 'number' &&
          seg.masterEndSec > seg.masterStartSec;
        const safeDur = hasMasterSpan
          ? Math.round((seg.masterEndSec! - seg.masterStartSec!) * 100) / 100
          : (await measureAudioDuration(seg.audioDataUrl)) || seg.durationSec;

        measuredMap.set(seg.sceneId, {
          audioDataUrl: seg.audioDataUrl,
          durationSec: safeDur,
          pauseAfterSec: seg.pauseAfterSec,
          masterTrackId: hasMasterSpan ? seg.masterTrackId : undefined,
          masterStartSec: hasMasterSpan ? seg.masterStartSec : undefined,
          masterEndSec: hasMasterSpan ? seg.masterEndSec : undefined,
        });
      }

      const nextMasterTracks: Record<string, string> = {};
      for (const trk of voiceRes.masterTracks || []) {
        if (trk.id && trk.audioDataUrl) {
          nextMasterTracks[trk.id] = trk.audioDataUrl;
        }
      }

      const overLengthScenes: Array<{ scene: StoryScene; duration: number }> = [];

      commitProject((prev) => ({
        ...prev,
        masterNarrationTracks:
          Object.keys(nextMasterTracks).length > 0 ? nextMasterTracks : undefined,
        scenes: prev.scenes.map((s) => {
          const item = measuredMap.get(s.id);
          if (!item) {
            return s.narrationStatus === 'generating'
              ? { ...s, narrationStatus: s.narrationAudio ? 'ready' : 'idle' }
              : s;
          }
          const lockedShotSec = Math.max(3, Math.min(15, Math.ceil(item.durationSec + 0.9)));
          const effectiveGuide = normalizePronunciationGuide(
            prev.pronunciationGuide,
            s.pronunciationNotes
          );
          const updated: StoryScene = {
            ...s,
            narrationAudio: item.audioDataUrl,
            narrationDurationSec: item.durationSec,
            recordedNarrationText: s.narrationText,
            recordedPronunciationGuide: effectiveGuide,
            oneTakeTrackId: item.masterTrackId,
            oneTakeStartSec: item.masterStartSec,
            oneTakeEndSec: item.masterEndSec,
            pauseAfterSec: item.pauseAfterSec,
            durationSec: lockedShotSec,
            narrationStatus: 'ready',
            narrationError: undefined,
          };
          if (item.durationSec > MAX_SINGLE_SHOT_VOICE_SEC) {
            overLengthScenes.push({ scene: updated, duration: item.durationSec });
          }
          return updated;
        }),
        updatedAt: Date.now(),
      }));

      // Auto-split any beat exceeding 13.8s so every shot fits <=15s single-shot video
      const splitOverLengthBeat = async (
        scene: StoryScene,
        measuredSec: number,
        depth = 0
      ): Promise<void> => {
        if (signal.aborted) return;
        const targetParts = Math.max(2, Math.min(6, Math.ceil(measuredSec / 10)));
        setStep('narration', {
          status: 'running',
          detail: `Beat "${scene.title}" measured ${measuredSec.toFixed(1)}s — auto-splitting into ${targetParts} shots...`,
        });

        const splitRes = await requestSplitBeat(
          {
            storyTitle: working.title,
            language: working.language,
            characterBible: working.styleProfile.characterBible,
            characters: working.characters?.map((c) => ({
              id: c.id,
              name: c.name,
              role: c.role,
              description: c.description,
            })),
            targetParts,
            scene: {
              title: scene.title,
              narrationText: scene.narrationText,
              translationText: scene.translationText,
              visualPrompt: scene.visualPrompt,
              motionPrompt: scene.motionPrompt,
              backgroundTone: scene.backgroundTone,
              musicMood: scene.musicMood,
              characterIds: scene.characterIds,
            },
          },
          signal
        );

        if (signal.aborted) return;

        if (!Array.isArray(splitRes?.beats) || splitRes.beats.length === 0) {
          return;
        }

        const splitStamp = Date.now();
        const subScenes: StoryScene[] = splitRes.beats.map((b, i) => ({
          id: `${working.id}-split-${splitStamp}-${i + 1}`,
          index: 0,
          title: b.title,
          narrationText: b.narrationText,
          translationText: b.translationText || '',
          visualPrompt: b.visualPrompt,
          motionPrompt: b.motionPrompt,
          backgroundTone:
            b.backgroundTone === 'moonlit-indigo' || b.backgroundTone === 'warm-dusk'
              ? b.backgroundTone
              : scene.backgroundTone,
          musicMood: normalizeSceneMusicMood(b.musicMood ?? scene.musicMood),
          characterIds: Array.isArray(b.characterIds) ? b.characterIds : scene.characterIds,
          referenceMode:
            b.referenceMode === 'full' || b.referenceMode === 'style-only'
              ? b.referenceMode
              : scene.referenceMode || 'auto',
          durationSec: Math.max(3, Math.min(15, Number(b.durationSec) || 6)),
          keyframeStatus: 'idle',
          videoStatus: 'idle',
          motionMode: 'cutout-2d',
          narrationStatus: 'generating',
        }));

        commitProject((prev) => {
          const idx = prev.scenes.findIndex((s) => s.id === scene.id);
          if (idx === -1) return prev;
          const next = [
            ...prev.scenes.slice(0, idx),
            ...subScenes,
            ...prev.scenes.slice(idx + 1),
          ].map((s, i) => ({ ...s, index: i + 1 }));
          return { ...prev, scenes: next, updatedAt: Date.now() };
        });

        for (const sub of subScenes) {
          if (signal.aborted) return;
          const effectiveGuide = normalizePronunciationGuide(
            working.pronunciationGuide,
            sub.pronunciationNotes
          );
          const audioRes = await requestSceneNarration(
            {
              text: sub.narrationText,
              language: working.language,
              voiceName: autoParams.voiceName,
              mood: sub.musicMood,
              pronunciationGuide: effectiveGuide || undefined,
            },
            signal
          );
          if (signal.aborted) return;

          const subDur = await measureAudioDuration(audioRes.audioDataUrl);
          const lockedShotSec = Math.max(3, Math.min(15, Math.ceil(subDur + 1.0)));

          commitProject((prev) => ({
            ...prev,
            scenes: prev.scenes.map((s) =>
              s.id === sub.id
                ? {
                    ...s,
                    narrationAudio: audioRes.audioDataUrl,
                    narrationDurationSec: subDur,
                    recordedNarrationText: sub.narrationText,
                    recordedPronunciationGuide: effectiveGuide,
                    oneTakeTrackId: undefined,
                    oneTakeStartSec: undefined,
                    oneTakeEndSec: undefined,
                    durationSec: lockedShotSec,
                    narrationStatus: 'ready',
                    narrationError: undefined,
                  }
                : s
            ),
            updatedAt: Date.now(),
          }));

          if (subDur > MAX_SINGLE_SHOT_VOICE_SEC && depth < 2) {
            const updatedSub = working.scenes.find((s) => s.id === sub.id);
            if (updatedSub) {
              await splitOverLengthBeat(updatedSub, subDur, depth + 1);
            }
          }
        }
      };

      for (const item of overLengthScenes) {
        if (signal.aborted) return markCancelled();
        await splitOverLengthBeat(item.scene, item.duration, 0);
      }

      if (signal.aborted) return markCancelled();

      const finalVoiced = working.scenes.filter((s) => Boolean(s.narrationAudio)).length;
      setStep('narration', {
        status: 'completed',
        detail: `${finalVoiced}/${working.scenes.length} beats locked (≤15s)`,
        completedItems: finalVoiced,
        totalItems: working.scenes.length,
      });
    } else {
      setStep('narration', {
        status: 'skipped',
        detail: 'No narration text found',
      });
    }

    if (signal.aborted) return markCancelled();

    // =========================================================================
    // STEP 3: CHARACTER MODEL SHEETS (STAGE 2)
    // =========================================================================
    const castChars = working.characters ?? [];
    if (castChars.length > 0) {
      const targetChars =
        mode === 'fresh-rebuild'
          ? castChars
          : castChars.filter((c) => !c.referenceSheetImage);

      if (targetChars.length === 0) {
        setStep('cast-sheets', {
          status: 'skipped',
          detail: `All ${castChars.length} cast sheets already ready`,
          completedItems: castChars.length,
          totalItems: castChars.length,
        });
      } else {
        let craftAnchor =
          mode === 'fresh-rebuild'
            ? undefined
            : castChars.find((c) => Boolean(c.referenceSheetImage))?.referenceSheetImage;
        let doneCount = castChars.length - targetChars.length;
        let sheetErrors = 0;

        for (const char of targetChars) {
          if (signal.aborted) return markCancelled();

          setStep('cast-sheets', {
            status: 'running',
            detail: `Painting model sheet for ${char.name} (${doneCount + 1}/${castChars.length})...`,
            completedItems: doneCount,
            totalItems: castChars.length,
          });

          commitProject((prev) => ({
            ...prev,
            characters: (prev.characters ?? []).map((c) =>
              c.id === char.id
                ? { ...c, referenceSheetStatus: 'generating', referenceSheetError: undefined }
                : c
            ),
          }));

          try {
            const sheetRes = await requestStyleSheet(
              {
                title: working.title,
                styleProfile: working.styleProfile,
                imageQuality: autoParams.imageQuality,
                character: {
                  id: char.id,
                  name: char.name,
                  role: char.role,
                  description: char.description,
                },
                styleAnchorImage: craftAnchor,
              },
              signal
            );
            if (signal.aborted) return markCancelled();

            if (!craftAnchor) craftAnchor = sheetRes.imageDataUrl;
            doneCount += 1;

            commitProject((prev) => {
              const nextChars = (prev.characters ?? []).map((c) =>
                c.id === char.id
                  ? {
                      ...c,
                      referenceSheetImage: sheetRes.imageDataUrl,
                      referenceSheetStatus: 'ready' as const,
                      referenceSheetError: undefined,
                    }
                  : c
              );
              const firstReady = nextChars.find((c) => c.referenceSheetImage)?.referenceSheetImage;
              return {
                ...prev,
                characters: nextChars,
                referenceSheetImage: firstReady ?? prev.referenceSheetImage,
                referenceSheetStatus: firstReady ? 'ready' : prev.referenceSheetStatus,
                updatedAt: Date.now(),
              };
            });
          } catch (err) {
            if (signal.aborted) return markCancelled();
            sheetErrors += 1;
            hadWarnings = true;
            const msg = err instanceof Error ? err.message : 'Failed to generate cast sheet.';
            commitProject((prev) => ({
              ...prev,
              characters: (prev.characters ?? []).map((c) =>
                c.id === char.id
                  ? { ...c, referenceSheetStatus: 'error', referenceSheetError: msg }
                  : c
              ),
              updatedAt: Date.now(),
            }));
          }
        }

        const readySheets = (working.characters ?? []).filter((c) =>
          Boolean(c.referenceSheetImage)
        ).length;
        setStep('cast-sheets', {
          status: sheetErrors > 0 ? 'error' : 'completed',
          detail:
            sheetErrors > 0
              ? `${readySheets}/${castChars.length} cast sheets ready (${sheetErrors} failed)`
              : `${readySheets}/${castChars.length} cast model sheets locked`,
          completedItems: readySheets,
          totalItems: castChars.length,
          error: sheetErrors > 0 ? `${sheetErrors} character sheet(s) failed.` : undefined,
        });
      }
    } else {
      // Legacy single reference sheet fallback
      if (mode === 'smart-complete' && working.referenceSheetImage) {
        setStep('cast-sheets', {
          status: 'skipped',
          detail: 'Reference style sheet already ready',
          completedItems: 1,
          totalItems: 1,
        });
      } else {
        setStep('cast-sheets', {
          status: 'running',
          detail: 'Painting collage character & texture style sheet...',
          completedItems: 0,
          totalItems: 1,
        });
        commitProject((prev) => ({
          ...prev,
          referenceSheetStatus: 'generating',
          referenceSheetError: undefined,
        }));
        try {
          const sheetRes = await requestStyleSheet(
            {
              title: working.title,
              styleProfile: working.styleProfile,
              imageQuality: autoParams.imageQuality,
            },
            signal
          );
          if (signal.aborted) return markCancelled();

          commitProject((prev) => ({
            ...prev,
            referenceSheetImage: sheetRes.imageDataUrl,
            referenceSheetStatus: 'ready',
            referenceSheetError: undefined,
            updatedAt: Date.now(),
          }));
          setStep('cast-sheets', {
            status: 'completed',
            detail: 'Reference style sheet locked',
            completedItems: 1,
            totalItems: 1,
          });
        } catch (err) {
          if (signal.aborted) return markCancelled();
          hadWarnings = true;
          const msg = err instanceof Error ? err.message : 'Failed to generate style sheet.';
          commitProject((prev) => ({
            ...prev,
            referenceSheetStatus: 'error',
            referenceSheetError: msg,
          }));
          setStep('cast-sheets', {
            status: 'error',
            detail: 'Style sheet generation failed (continuing with keyframes)',
            completedItems: 0,
            totalItems: 1,
            error: msg,
          });
        }
      }
    }

    if (signal.aborted) return markCancelled();

    // =========================================================================
    // STEP 4: COLLAGE KEYFRAMES (STAGE 3)
    // =========================================================================
    const totalScenes = working.scenes.length;
    const keyframeTargets =
      mode === 'fresh-rebuild'
        ? working.scenes
        : working.scenes.filter((s) => !s.keyframeImage);

    if (keyframeTargets.length === 0 && totalScenes > 0) {
      setStep('keyframes', {
        status: 'skipped',
        detail: `All ${totalScenes} collage keyframes already ready`,
        completedItems: totalScenes,
        totalItems: totalScenes,
      });
    } else {
      let kfDone = totalScenes - keyframeTargets.length;
      let kfErrors = 0;

      const latestCharacters = working.characters ?? [];
      const hasCast = latestCharacters.length > 0;
      const canUsePilotCoverFallback = Boolean(
        working.isPilot && !working.groundingTrace && working.coverImage
      );
      const effectiveLegacyRef =
        working.referenceSheetImage || (canUsePilotCoverFallback ? working.coverImage : undefined);

      for (const targetScene of keyframeTargets) {
        if (signal.aborted) return markCancelled();

        const currentScene =
          working.scenes.find((s) => s.id === targetScene.id) ?? targetScene;
        const sceneIdx = working.scenes.findIndex((s) => s.id === currentScene.id);

        setStep('keyframes', {
          status: 'running',
          detail: `Illustrating scene ${currentScene.index}/${totalScenes}: ${currentScene.title}...`,
          completedItems: kfDone,
          totalItems: totalScenes,
        });

        commitProject((prev) => ({
          ...prev,
          scenes: prev.scenes.map((s) =>
            s.id === currentScene.id
              ? { ...s, keyframeStatus: 'generating', keyframeError: undefined }
              : s
          ),
        }));

        const taggedIds = Array.isArray(currentScene.characterIds)
          ? currentScene.characterIds
          : [];

        // Find most recent earlier scene sharing a tagged character (exact match with StageKeyframes)
        let prevKeyframeImage: string | undefined;
        if (sceneIdx > 0) {
          if (hasCast) {
            if (taggedIds.length > 0) {
              const targetSet = new Set(taggedIds);
              for (let i = sceneIdx - 1; i >= 0; i--) {
                const cand = working.scenes[i];
                if (!cand.keyframeImage) continue;
                const candIds = Array.isArray(cand.characterIds) ? cand.characterIds : [];
                if (candIds.some((id) => targetSet.has(id))) {
                  prevKeyframeImage = cand.keyframeImage;
                  break;
                }
              }
            }
          } else if (currentScene.referenceMode === 'style-only') {
            const immediatePrev = working.scenes[sceneIdx - 1];
            if (
              immediatePrev?.keyframeImage &&
              (immediatePrev.referenceMode === 'style-only' ||
                immediatePrev.lastResolvedReferenceMode === 'style-only')
            ) {
              prevKeyframeImage = immediatePrev.keyframeImage;
            }
          } else {
            for (let i = sceneIdx - 1; i >= 0; i--) {
              const cand = working.scenes[i];
              if (
                cand.keyframeImage &&
                cand.referenceMode !== 'style-only' &&
                cand.lastResolvedReferenceMode !== 'style-only'
              ) {
                prevKeyframeImage = cand.keyframeImage;
                break;
              }
            }
          }
        }

        try {
          const kfRes = await requestSceneKeyframe(
            hasCast
              ? {
                  storyTitle: working.title,
                  sceneTitle: currentScene.title,
                  visualPrompt: currentScene.visualPrompt,
                  backgroundTone: currentScene.backgroundTone,
                  styleProfile: working.styleProfile,
                  imageQuality: autoParams.imageQuality,
                  useCastMode: true,
                  characterReferences: taggedIds
                    .map((id) => latestCharacters.find((c) => c.id === id))
                    .filter((c): c is CharacterProfile => Boolean(c))
                    .map((c) => ({
                      id: c.id,
                      name: c.name,
                      description: c.description,
                      image: c.referenceSheetImage,
                    })),
                  previousKeyframeImage: prevKeyframeImage,
                  referenceMode: taggedIds.length > 0 ? 'full' : 'style-only',
                }
              : {
                  storyTitle: working.title,
                  sceneTitle: currentScene.title,
                  visualPrompt: currentScene.visualPrompt,
                  backgroundTone: currentScene.backgroundTone,
                  styleProfile: working.styleProfile,
                  imageQuality: autoParams.imageQuality,
                  referenceSheetImage:
                    currentScene.referenceMode === 'style-only'
                      ? undefined
                      : effectiveLegacyRef,
                  previousKeyframeImage: prevKeyframeImage,
                  referenceMode: currentScene.referenceMode || 'auto',
                },
            signal
          );
          if (signal.aborted) return markCancelled();

          kfDone += 1;
          commitProject((prev) => ({
            ...prev,
            coverImage: prev.coverImage || kfRes.imageDataUrl,
            scenes: prev.scenes.map((s) =>
              s.id === currentScene.id
                ? {
                    ...s,
                    keyframeImage: kfRes.imageDataUrl,
                    lastResolvedReferenceMode: kfRes.resolvedReferenceMode,
                    keyframeStatus: 'ready',
                    keyframeError: undefined,
                  }
                : s
            ),
            updatedAt: Date.now(),
          }));
        } catch (err) {
          if (signal.aborted) return markCancelled();
          kfErrors += 1;
          hadWarnings = true;
          const msg = err instanceof Error ? err.message : 'Failed to illustrate scene.';
          commitProject((prev) => ({
            ...prev,
            scenes: prev.scenes.map((s) =>
              s.id === currentScene.id
                ? { ...s, keyframeStatus: 'error', keyframeError: msg }
                : s
            ),
            updatedAt: Date.now(),
          }));
        }
      }

      const readyKf = working.scenes.filter((s) => Boolean(s.keyframeImage)).length;
      setStep('keyframes', {
        status: kfErrors > 0 ? 'error' : 'completed',
        detail:
          kfErrors > 0
            ? `${readyKf}/${totalScenes} keyframes ready (${kfErrors} failed)`
            : `${readyKf}/${totalScenes} collage keyframes illustrated`,
        completedItems: readyKf,
        totalItems: totalScenes,
        error: kfErrors > 0 ? `${kfErrors} keyframe(s) failed.` : undefined,
      });
    }

    if (signal.aborted) return markCancelled();

    // =========================================================================
    // STEP 5: AI CUTOUT ANIMATION (STAGE 4)
    // =========================================================================
    const animatableScenes = working.scenes.filter((s) => Boolean(s.keyframeImage));
    const videoTargets =
      mode === 'fresh-rebuild'
        ? animatableScenes
        : animatableScenes.filter((s) => !isSceneVideoFresh(s));

    if (videoTargets.length === 0 && animatableScenes.length > 0) {
      setStep('animation', {
        status: 'skipped',
        detail: `All ${animatableScenes.length} AI cutout clips already rendered`,
        completedItems: animatableScenes.length,
        totalItems: working.scenes.length,
      });
    } else if (animatableScenes.length === 0) {
      hadWarnings = true;
      setStep('animation', {
        status: 'error',
        detail: 'No keyframes available to animate',
        completedItems: 0,
        totalItems: working.scenes.length,
        error: 'Keyframes are required before rendering AI animation clips.',
      });
    } else {
      let vidDone = working.scenes.filter((s) => isSceneVideoFresh(s)).length;
      if (mode === 'fresh-rebuild') vidDone = 0;
      let vidErrors = 0;
      const latestCharacters = working.characters ?? [];

      for (const targetScene of videoTargets) {
        if (signal.aborted) return markCancelled();

        const scene = working.scenes.find((s) => s.id === targetScene.id) ?? targetScene;
        if (!scene.keyframeImage) continue;

        const targetDurationSec = computeTargetVideoDurationSec(
          {
            durationSec: scene.durationSec,
            narrationDurationSec: scene.narrationDurationSec,
            narrationText: scene.narrationText,
          },
          'auto',
          working.language
        );

        setStep('animation', {
          status: 'running',
          detail: `Animating scene ${scene.index}/${working.scenes.length} (${targetDurationSec}s clip): ${scene.title}...`,
          completedItems: vidDone,
          totalItems: working.scenes.length,
        });

        commitProject((prev) => ({
          ...prev,
          scenes: prev.scenes.map((s) =>
            s.id === scene.id ? { ...s, videoStatus: 'generating', videoError: undefined } : s
          ),
        }));

        const taggedIds = Array.isArray(scene.characterIds) ? scene.characterIds : [];
        const characterReferences = taggedIds
          .map((id) => latestCharacters.find((c) => c.id === id))
          .filter((c): c is CharacterProfile => Boolean(c))
          .map((c) => ({
            id: c.id,
            name: c.name,
            description: c.description,
            image: c.referenceSheetImage,
          }));

        try {
          const vidRes = await requestSceneVideo(
            {
              keyframeImage: scene.keyframeImage,
              motionPrompt: scene.motionPrompt,
              visualPrompt: scene.visualPrompt,
              narrationText: scene.narrationText,
              translationText: scene.translationText,
              language: working.language,
              styleProfile: working.styleProfile,
              characterReferences:
                characterReferences.length > 0 ? characterReferences : undefined,
              durationSec: targetDurationSec,
            },
            signal
          );
          if (signal.aborted) return markCancelled();

          const actualClipDuration =
            (await measureVideoDuration(vidRes.videoDataUrl)) ||
            vidRes.durationSec ||
            targetDurationSec;

          vidDone += 1;
          commitProject((prev) => ({
            ...prev,
            scenes: prev.scenes.map((s) =>
              s.id === scene.id
                ? {
                    ...s,
                    videoClipUrl: vidRes.videoDataUrl,
                    videoDurationSec: actualClipDuration,
                    videoRenderedNarrationText: scene.narrationText,
                    videoInteractionId: vidRes.interactionId,
                    motionMode: 'ai-video',
                    videoStatus: 'ready',
                    videoError: undefined,
                  }
                : s
            ),
            updatedAt: Date.now(),
          }));
        } catch (err) {
          if (signal.aborted) return markCancelled();
          vidErrors += 1;
          hadWarnings = true;
          const msg = err instanceof Error ? err.message : 'Failed to render AI video clip.';
          commitProject((prev) => ({
            ...prev,
            scenes: prev.scenes.map((s) =>
              s.id === scene.id ? { ...s, videoStatus: 'error', videoError: msg } : s
            ),
            updatedAt: Date.now(),
          }));
        }
      }

      const readyVids = working.scenes.filter((s) => Boolean(s.videoClipUrl)).length;
      setStep('animation', {
        status: vidErrors > 0 ? 'error' : 'completed',
        detail:
          vidErrors > 0
            ? `${readyVids}/${working.scenes.length} AI clips ready (${vidErrors} failed)`
            : `${readyVids}/${working.scenes.length} AI cutout clips rendered`,
        completedItems: readyVids,
        totalItems: working.scenes.length,
        error: vidErrors > 0 ? `${vidErrors} animation clip(s) failed.` : undefined,
      });
    }

    if (signal.aborted) return markCancelled();

    // =========================================================================
    // STEP 6: ACOUSTIC SCORE CUES (STAGE 5)
    // =========================================================================
    const activeMoods: SceneMusicMood[] = getActiveProjectMoods(working);
    const moodTargets =
      mode === 'fresh-rebuild'
        ? activeMoods
        : activeMoods.filter((m) => !getMoodCueTrack(working, m).audio);

    if (moodTargets.length === 0) {
      setStep('music', {
        status: 'skipped',
        detail: `All ${activeMoods.length} emotional score cues already composed`,
        completedItems: activeMoods.length,
        totalItems: activeMoods.length,
      });
    } else {
      let musicDone = activeMoods.length - moodTargets.length;
      let musicErrors = 0;

      for (const mood of moodTargets) {
        if (signal.aborted) return markCancelled();

        const track = getMoodCueTrack(working, mood);
        const moodLabel = MUSIC_MOOD_META[mood].label;

        setStep('music', {
          status: 'running',
          detail: `Composing "${moodLabel}" cue (${musicDone + 1}/${activeMoods.length})...`,
          completedItems: musicDone,
          totalItems: activeMoods.length,
        });

        commitProject((prev) => ({
          ...prev,
          musicStatus: mood === 'heroic-warm' ? 'generating' : prev.musicStatus,
          musicCues: {
            ...prev.musicCues,
            [mood]: {
              ...getMoodCueTrack(prev, mood),
              status: 'generating',
              error: undefined,
            },
          },
        }));

        try {
          const musicRes = await requestAcousticMusic(
            { musicPrompt: track.prompt, mood },
            signal
          );
          if (signal.aborted) return markCancelled();

          musicDone += 1;
          commitProject((prev) => ({
            ...prev,
            musicAudio: mood === 'heroic-warm' || !prev.musicAudio ? musicRes.audioDataUrl : prev.musicAudio,
            musicStatus: mood === 'heroic-warm' || !prev.musicAudio ? 'ready' : prev.musicStatus,
            musicError: undefined,
            musicCues: {
              ...prev.musicCues,
              [mood]: {
                prompt: getMoodCueTrack(prev, mood).prompt,
                audio: musicRes.audioDataUrl,
                status: 'ready',
                error: undefined,
              },
            },
            updatedAt: Date.now(),
          }));
        } catch (err) {
          if (signal.aborted) return markCancelled();
          musicErrors += 1;
          hadWarnings = true;
          const msg = err instanceof Error ? err.message : 'Failed to compose acoustic cue.';
          commitProject((prev) => ({
            ...prev,
            musicCues: {
              ...prev.musicCues,
              [mood]: {
                ...getMoodCueTrack(prev, mood),
                status: 'error',
                error: msg,
              },
            },
            updatedAt: Date.now(),
          }));
        }
      }

      const readyMoods = activeMoods.filter((m) =>
        Boolean(getMoodCueTrack(working, m).audio)
      ).length;
      setStep('music', {
        status: musicErrors > 0 ? 'error' : 'completed',
        detail:
          musicErrors > 0
            ? `${readyMoods}/${activeMoods.length} score cues ready (${musicErrors} failed)`
            : `${readyMoods}/${activeMoods.length} acoustic mood cues composed`,
        completedItems: readyMoods,
        totalItems: activeMoods.length,
        error: musicErrors > 0 ? `${musicErrors} music cue(s) failed.` : undefined,
      });
    }

    runState = {
      ...runState,
      status: 'completed',
      finishedAt: Date.now(),
      currentStepId: null,
      hadWarnings,
    };
    emit();
    return runState;
  } catch (err) {
    if (signal.aborted) return markCancelled();
    cleanupGeneratingFlags();
    const message = err instanceof Error ? err.message : 'Pipeline failed unexpectedly.';
    runState = {
      ...runState,
      status: 'error',
      finishedAt: Date.now(),
      summaryError: message,
      steps: runState.steps.map((s) =>
        s.status === 'running' ? { ...s, status: 'error', error: message, detail: message } : s
      ),
      currentStepId: null,
    };
    emit();
    return runState;
  }
}
