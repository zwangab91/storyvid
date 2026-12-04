import {
  ArrowRight,
  Check,
  ChevronDown,
  ChevronUp,
  ExternalLink,
  Globe,
  Loader2,
  Lock,
  Mic,
  Plus,
  Scissors,
  Square,
  Trash2,
  Wand2,
} from 'lucide-react';
import { useRef, useState } from 'react';
import { AudioLocaleSwitcher } from './AudioLocaleSwitcher';
import type {
  CharacterProfile,
  SceneMusicMood,
  StoryLanguage,
  StoryProject,
  StoryScene,
  VoiceName,
} from '../types/studio';
import {
  estimateSpeechSeconds,
  measureAudioDuration,
  requestOneTakeNarrationSession,
  requestSceneNarration,
  requestSplitBeat,
  requestStoryboard,
} from '../utils/apiClient';
import { MUSIC_MOOD_META, MUSIC_MOOD_ORDER, normalizeSceneMusicMood } from '../utils/musicMoods';
import {
  isScenePronunciationOutdated,
  normalizePronunciationGuide,
  previewScenePronunciation,
} from '../utils/pronunciationGuide';

interface StageStoryBeatsProps {
  project: StoryProject;
  onUpdateProject: (updater: (prev: StoryProject) => StoryProject) => void;
  onNextStage: () => void;
}

const MAX_SINGLE_SHOT_VOICE_SEC = 13.8;

const VOICE_OPTIONS: Array<{ id: VoiceName; label: string }> = [
  { id: 'Kore', label: 'Kore — Warm Storyteller' },
  { id: 'Zephyr', label: 'Zephyr — Bright & Gentle' },
  { id: 'Puck', label: 'Puck — Playful Fable' },
  { id: 'Charon', label: 'Charon — Deep Folkloric' },
  { id: 'Fenrir', label: 'Fenrir — Rich Narrator' },
];

export function StageStoryBeats({ project, onUpdateProject, onNextStage }: StageStoryBeatsProps) {
  const [isGenerating, setIsGenerating] = useState(false);
  const [isBatchVoices, setIsBatchVoices] = useState(false);
  const [voiceSessionNote, setVoiceSessionNote] = useState<string | null>(null);
  const [splittingSceneId, setSplittingSceneId] = useState<string | null>(null);
  const [sceneVoiceNotes, setSceneVoiceNotes] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);
  const [showPromptDiff, setShowPromptDiff] = useState(true);
  const [diffTab, setDiffTab] = useState<'prompt' | 'character-bible'>('prompt');
  const abortRef = useRef<AbortController | null>(null);

  const voicesReady = project.scenes.filter((s) => Boolean(s.narrationAudio)).length;
  const isSceneGuideStale = (s: StoryScene) =>
    isScenePronunciationOutdated({
      narrationText: s.narrationText,
      hasAudio: Boolean(s.narrationAudio),
      recordedPronunciationGuide: s.recordedPronunciationGuide,
      currentGuide: normalizePronunciationGuide(project.pronunciationGuide, s.pronunciationNotes),
    });

  const guideMatchedScenes = project.scenes.filter((s) => {
    const g = normalizePronunciationGuide(project.pronunciationGuide, s.pronunciationNotes);
    return g ? previewScenePronunciation(s.narrationText, g).isAffected : false;
  });
  const guideOutdatedScenes = project.scenes.filter(isSceneGuideStale);

  const allVoicesLocked =
    project.scenes.length > 0 &&
    project.scenes.every(
      (s) =>
        Boolean(s.narrationAudio) &&
        Boolean(s.narrationDurationSec && s.narrationDurationSec <= MAX_SINGLE_SHOT_VOICE_SEC) &&
        (s.recordedNarrationText === undefined || s.recordedNarrationText === s.narrationText) &&
        !isSceneGuideStale(s)
    );

  const setSceneNote = (sceneId: string, note: string | null) => {
    setSceneVoiceNotes((prev) => {
      if (!note) {
        if (!(sceneId in prev)) return prev;
        const next = { ...prev };
        delete next[sceneId];
        return next;
      }
      return { ...prev, [sceneId]: note };
    });
  };

  const hasLockedCastAvailable = Boolean(project.characters && project.characters.length > 0);
  const preserveLockedCast = Boolean(project.castLocked && hasLockedCastAvailable);

  const handleGenerateStoryboard = async () => {
    setError(null);
    setIsGenerating(true);
    try {
      const lockedCharsForPrompt = preserveLockedCast
        ? (project.characters || []).map((c) => ({
            id: c.id,
            name: c.name,
            role: c.role,
            description: c.description,
          }))
        : undefined;

      const result = await requestStoryboard({
        title: project.title,
        nativeTitle: project.nativeTitle,
        language: project.language,
        sourceText: project.sourceText,
        useSearchGrounding: Boolean(project.useSearchGrounding),
        preserveLockedCast,
        lockedCharacters: lockedCharsForPrompt,
      });

      if (!Array.isArray(result?.scenes) || result.scenes.length === 0) {
        throw new Error('Storyboard generation returned no scenes. Please try again.');
      }

      const stamp = Date.now();
      const nextScenes: StoryScene[] = result.scenes.map((scene, idx) => ({
        id: `${project.id}-s-${stamp}-${idx + 1}`,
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

      onUpdateProject((prev) => {
        const keepCastLocked = Boolean(prev.castLocked && prev.characters && prev.characters.length > 0);
        const nextCharacterBible = keepCastLocked
          ? prev.styleProfile.characterBible
          : result.characterBible || prev.styleProfile.characterBible;
        const characterBibleChanged =
          !keepCastLocked &&
          nextCharacterBible.trim() !== (prev.styleProfile.characterBible || '').trim();
        const hasGroundingTrace = Boolean(
          result.groundingNotes ||
            (result.groundingSources && result.groundingSources.length > 0) ||
            (result.promptBeforeGrounding && result.promptAfterGrounding)
        );
        const existingCharById = new Map((prev.characters ?? []).map((c) => [c.id, c]));

        let nextCharacters: CharacterProfile[] | undefined;
        if (keepCastLocked) {
          // Keep every locked character verbatim with its Stage 2 sheet, and append any brand-new cast members
          const lockedIds = new Set((prev.characters ?? []).map((c) => c.id));
          const extraChars: CharacterProfile[] = (result.characters || [])
            .filter((c) => !lockedIds.has(c.id))
            .map((c) => ({
              id: c.id,
              name: c.name,
              role: c.role,
              description: c.description,
              referenceSheetStatus: 'idle',
            }));
          nextCharacters = [...(prev.characters ?? []), ...extraChars];
        } else if (Array.isArray(result.characters) && result.characters.length > 0) {
          nextCharacters = result.characters.map((c) => {
            const prevChar = existingCharById.get(c.id);
            const sameDesc =
              prevChar && prevChar.description.trim() === c.description.trim();
            return {
              id: c.id,
              name: c.name,
              role: c.role,
              description: c.description,
              referenceSheetImage: sameDesc ? prevChar.referenceSheetImage : undefined,
              referenceSheetStatus:
                sameDesc && prevChar.referenceSheetImage ? 'ready' : 'idle',
            };
          });
        } else {
          nextCharacters = prev.characters;
        }

        const nextMusicCues = result.musicCuePrompts
          ? {
              'heroic-warm': {
                prompt: result.musicCuePrompts.heroicWarm || result.musicPrompt || prev.musicPrompt,
                audio: prev.musicCues?.['heroic-warm']?.audio,
                status: prev.musicCues?.['heroic-warm']?.audio ? ('ready' as const) : ('idle' as const),
              },
              'somber-tense': {
                prompt: result.musicCuePrompts.somberTense || prev.musicCues?.['somber-tense']?.prompt || '',
                audio: prev.musicCues?.['somber-tense']?.audio,
                status: prev.musicCues?.['somber-tense']?.audio ? ('ready' as const) : ('idle' as const),
              },
              'joyful-finale': {
                prompt: result.musicCuePrompts.joyfulFinale || prev.musicCues?.['joyful-finale']?.prompt || '',
                audio: prev.musicCues?.['joyful-finale']?.audio,
                status: prev.musicCues?.['joyful-finale']?.audio ? ('ready' as const) : ('idle' as const),
              },
            }
          : prev.musicCues;

        return {
          ...prev,
          characters: nextCharacters,
          musicPrompt: result.musicPrompt || prev.musicPrompt,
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
          referenceSheetImage: characterBibleChanged ? undefined : prev.referenceSheetImage,
          referenceSheetStatus: characterBibleChanged ? 'idle' : prev.referenceSheetStatus,
          referenceSheetError: characterBibleChanged ? undefined : prev.referenceSheetError,
          styleProfile: keepCastLocked
            ? prev.styleProfile
            : {
                ...prev.styleProfile,
                characterBible: nextCharacterBible,
                styleNotes: result.styleNotes || prev.styleProfile.styleNotes,
                palette: result.palette?.length ? result.palette.slice(0, 5) : prev.styleProfile.palette,
              },
          scenes: nextScenes,
          updatedAt: Date.now(),
        };
      });
      if (result.groundingNotes) {
        setShowPromptDiff(true);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to generate storyboard.');
    } finally {
      setIsGenerating(false);
    }
  };

  const updateScene = (sceneId: string, patch: Partial<StoryScene>) => {
    onUpdateProject((prev) => ({
      ...prev,
      scenes: prev.scenes.map((s) => (s.id === sceneId ? { ...s, ...patch } : s)),
      updatedAt: Date.now(),
    }));
  };

  const addScene = () => {
    onUpdateProject((prev) => {
      const nextIndex = prev.scenes.length + 1;
      const newScene: StoryScene = {
        id: `${prev.id}-custom-${Date.now()}`,
        index: nextIndex,
        title: `Scene ${nextIndex}`,
        narrationText: '',
        translationText: '',
        visualPrompt: '',
        motionPrompt: 'Gentle 2D paper-cutout stop-motion animation.',
        backgroundTone: 'daylight-paper',
        musicMood: 'heroic-warm',
        referenceMode: 'auto',
        durationSec: 6,
        keyframeStatus: 'idle',
        videoStatus: 'idle',
        motionMode: 'cutout-2d',
        narrationStatus: 'idle',
      };
      return {
        ...prev,
        scenes: [...prev.scenes, newScene],
        updatedAt: Date.now(),
      };
    });
  };

  const removeScene = (sceneId: string) => {
    onUpdateProject((prev) => {
      if (prev.scenes.length <= 1) return prev;
      const remaining = prev.scenes
        .filter((s) => s.id !== sceneId)
        .map((s, idx) => ({ ...s, index: idx + 1 }));
      return { ...prev, scenes: remaining, updatedAt: Date.now() };
    });
  };

  /**
   * True Audio-First Auto-Split:
   * Whenever a beat's recorded voiceover measures over 14.5s, split it cleanly
   * into <=15s sub-beats and immediately record each sub-beat's voiceover BEFORE
   * any Stage 3 illustrations or Stage 4 videos are generated.
   */
  const autoSplitOverLengthVoiceBeat = async (
    scene: StoryScene,
    measuredSec: number,
    signal?: AbortSignal,
    depth = 0
  ) => {
    const targetParts = Math.max(2, Math.min(6, Math.ceil(measuredSec / 10)));
    setSceneNote(
      scene.id,
      `Recorded ${measuredSec.toFixed(1)}s (>15s limit) — auto-splitting into ${targetParts} beats & re-recording...`
    );
    updateScene(scene.id, { narrationStatus: 'generating', narrationError: undefined });

    let splitScenes: StoryScene[];
    try {
      const result = await requestSplitBeat(
        {
          storyTitle: project.title,
          language: project.language,
          characterBible: project.styleProfile.characterBible,
          characters: project.characters?.map((c) => ({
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

      if (signal?.aborted) {
        setSceneNote(scene.id, null);
        updateScene(scene.id, { narrationStatus: scene.narrationAudio ? 'ready' : 'idle' });
        return;
      }

      if (!Array.isArray(result?.beats) || result.beats.length === 0) {
        throw new Error('Beat split returned no sub-beats. Please try again.');
      }

      const stamp = Date.now();
      splitScenes = result.beats.map((b, i) => ({
        id: `${project.id}-split-${stamp}-${i + 1}`,
        index: scene.index + i,
        title: b.title,
        narrationText: b.narrationText,
        translationText: b.translationText || '',
        visualPrompt: b.visualPrompt,
        motionPrompt: b.motionPrompt,
        backgroundTone:
          b.backgroundTone === 'moonlit-indigo' || b.backgroundTone === 'warm-dusk'
            ? b.backgroundTone
            : 'daylight-paper',
        musicMood: normalizeSceneMusicMood(b.musicMood || scene.musicMood),
        characterIds: Array.isArray(b.characterIds) ? b.characterIds : scene.characterIds,
        referenceMode:
          b.referenceMode === 'full' || b.referenceMode === 'style-only'
            ? b.referenceMode
            : 'auto',
        durationSec: Math.max(3, Math.min(15, Number(b.durationSec) || 8)),
        keyframeStatus: 'idle',
        videoStatus: 'idle',
        motionMode: 'cutout-2d',
        narrationStatus: 'generating',
      }));

      setSceneNote(scene.id, null);
      onUpdateProject((prev) => {
        const idx = prev.scenes.findIndex((s) => s.id === scene.id);
        if (idx === -1) return prev;
        const nextList = [
          ...prev.scenes.slice(0, idx),
          ...splitScenes,
          ...prev.scenes.slice(idx + 1),
        ].map((s, i) => ({ ...s, index: i + 1 }));
        return { ...prev, scenes: nextList, updatedAt: Date.now() };
      });
    } catch (err) {
      setSceneNote(scene.id, null);
      if (!signal?.aborted) {
        updateScene(scene.id, {
          narrationStatus: 'error',
          narrationError: err instanceof Error ? err.message : 'Failed to auto-split beat.',
        });
      }
      return;
    }

    for (const subScene of splitScenes) {
      if (signal?.aborted) break;
      await generateVoiceForScene(subScene, signal, depth + 1);
    }
  };

  const generateVoiceForScene = async (
    scene: StoryScene,
    signal?: AbortSignal,
    depth = 0
  ): Promise<void> => {
    if (!scene.narrationText.trim()) return;
    updateScene(scene.id, { narrationStatus: 'generating', narrationError: undefined });
    setSceneNote(scene.id, 'Recording voiceover...');
    const combinedGuide = normalizePronunciationGuide(
      project.pronunciationGuide,
      scene.pronunciationNotes
    );
    try {
      const result = await requestSceneNarration(
        {
          text: scene.narrationText,
          language: project.language,
          voiceName: project.voiceName,
          mood: scene.musicMood,
          pronunciationGuide: combinedGuide || undefined,
        },
        signal
      );
      if (signal?.aborted) {
        setSceneNote(scene.id, null);
        updateScene(scene.id, { narrationStatus: scene.narrationAudio ? 'ready' : 'idle' });
        return;
      }

      const duration = await measureAudioDuration(result.audioDataUrl);

      if (duration > MAX_SINGLE_SHOT_VOICE_SEC && depth < 2) {
        await autoSplitOverLengthVoiceBeat(
          {
            ...scene,
            narrationAudio: result.audioDataUrl,
            narrationDurationSec: duration,
            recordedNarrationText: scene.narrationText,
            recordedPronunciationGuide: combinedGuide,
          },
          duration,
          signal,
          depth
        );
        return;
      }

      const lockedShotSec = Math.max(3, Math.min(15, Math.ceil(duration + 0.9)));
      setSceneNote(scene.id, null);
      updateScene(scene.id, {
        narrationAudio: result.audioDataUrl,
        narrationDurationSec: duration,
        recordedNarrationText: scene.narrationText,
        recordedPronunciationGuide: combinedGuide,
        oneTakeTrackId: undefined,
        oneTakeStartSec: undefined,
        oneTakeEndSec: undefined,
        durationSec: lockedShotSec,
        narrationStatus: 'ready',
        narrationError: undefined,
      });
    } catch (err) {
      setSceneNote(scene.id, null);
      if (signal?.aborted) {
        updateScene(scene.id, { narrationStatus: scene.narrationAudio ? 'ready' : 'idle' });
        return;
      }
      updateScene(scene.id, {
        narrationStatus: 'error',
        narrationError: err instanceof Error ? err.message : 'Failed to generate voiceover.',
      });
    }
  };

  const handleBatchVoices = async (onlyMissingOrOutdated: boolean) => {
    const targets = onlyMissingOrOutdated
      ? project.scenes.filter(
          (s) =>
            s.narrationText.trim() &&
            (!s.narrationAudio ||
              !s.narrationDurationSec ||
              s.narrationDurationSec > MAX_SINGLE_SHOT_VOICE_SEC ||
              (s.recordedNarrationText !== undefined &&
                s.recordedNarrationText !== s.narrationText) ||
              isSceneGuideStale(s))
        )
      : project.scenes.filter((s) => s.narrationText.trim());

    if (targets.length === 0) return;

    const controller = new AbortController();
    abortRef.current = controller;
    setError(null);
    setIsBatchVoices(true);
    setVoiceSessionNote('Recording beats per-scene with unified storyteller tone...');
    try {
      for (const scene of targets) {
        if (controller.signal.aborted) break;
        await generateVoiceForScene(scene, controller.signal);
      }
    } finally {
      setIsBatchVoices(false);
      setVoiceSessionNote(null);
      abortRef.current = null;
    }
  };

  const handleOneTakeSession = async () => {
    const activeScenes = project.scenes.filter((s) => s.narrationText.trim());
    if (activeScenes.length === 0) return;

    const controller = new AbortController();
    abortRef.current = controller;
    setError(null);
    setIsBatchVoices(true);
    setVoiceSessionNote(
      'Recording continuous One-Take studio chapters and auto-slicing into per-scene takes...'
    );

    // Mark active scenes as generating
    onUpdateProject((prev) => ({
      ...prev,
      scenes: prev.scenes.map((s) =>
        s.narrationText.trim()
          ? { ...s, narrationStatus: 'generating', narrationError: undefined }
          : s
      ),
    }));

    try {
      const res = await requestOneTakeNarrationSession(
        {
          scenes: activeScenes.map((s) => ({
            id: s.id,
            title: s.title,
            narrationText: s.narrationText,
            musicMood: s.musicMood,
            pronunciationNotes: s.pronunciationNotes,
          })),
          language: project.language,
          voiceName: project.voiceName,
          pronunciationGuide: project.pronunciationGuide?.trim() || undefined,
        },
        controller.signal
      );

      if (controller.signal.aborted) {
        onUpdateProject((prev) => ({
          ...prev,
          scenes: prev.scenes.map((s) =>
            s.narrationStatus === 'generating'
              ? { ...s, narrationStatus: s.narrationAudio ? 'ready' : 'idle' }
              : s
          ),
        }));
        return;
      }

      // Keep exact server master-track span durations for One-Take scenes (so cuts align to the unbroken master WAV),
      // and measure standalone browser duration only for pickup fallbacks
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
      if (!Array.isArray(res?.segments) || res.segments.length === 0) {
        throw new Error('One-Take narration session returned no voiceover segments. Please try again.');
      }

      for (const seg of res.segments) {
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
      for (const trk of res.masterTracks || []) {
        if (trk.id && trk.audioDataUrl) {
          nextMasterTracks[trk.id] = trk.audioDataUrl;
        }
      }

      const overLengthScenes: Array<{ scene: StoryScene; duration: number }> = [];

      onUpdateProject((prev) => ({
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

      // Automatically split any beat whose sliced voiceover exceeded the 15s single-shot ceiling
      for (const item of overLengthScenes) {
        if (controller.signal.aborted) break;
        await autoSplitOverLengthVoiceBeat(item.scene, item.duration, controller.signal, 0);
      }
    } catch (err) {
      if (!controller.signal.aborted) {
        setError(
          err instanceof Error
            ? err.message
            : 'One-Take narration session failed. You can retry or use Record Per-Scene.'
        );
      }
      onUpdateProject((prev) => ({
        ...prev,
        scenes: prev.scenes.map((s) =>
          s.narrationStatus === 'generating'
            ? { ...s, narrationStatus: s.narrationAudio ? 'ready' : 'idle' }
            : s
        ),
      }));
    } finally {
      setIsBatchVoices(false);
      setVoiceSessionNote(null);
      abortRef.current = null;
    }
  };

  const handleSplitScene = async (scene: StoryScene) => {
    if (!scene.narrationText.trim() || splittingSceneId || isBatchVoices) return;
    setError(null);
    setSplittingSceneId(scene.id);
    try {
      const result = await requestSplitBeat({
        storyTitle: project.title,
        language: project.language,
        characterBible: project.styleProfile.characterBible,
        characters: project.characters?.map((c) => ({
          id: c.id,
          name: c.name,
          role: c.role,
          description: c.description,
        })),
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
      });

      if (!Array.isArray(result?.beats) || result.beats.length === 0) {
        throw new Error('Beat split returned no sub-beats. Please try again.');
      }

      const stamp = Date.now();
      const splitScenes: StoryScene[] = result.beats.map((b, i) => ({
        id: `${project.id}-split-${stamp}-${i + 1}`,
        index: scene.index + i,
        title: b.title,
        narrationText: b.narrationText,
        translationText: b.translationText || '',
        visualPrompt: b.visualPrompt,
        motionPrompt: b.motionPrompt,
        backgroundTone:
          b.backgroundTone === 'moonlit-indigo' || b.backgroundTone === 'warm-dusk'
            ? b.backgroundTone
            : 'daylight-paper',
        musicMood: normalizeSceneMusicMood(b.musicMood || scene.musicMood),
        characterIds: Array.isArray(b.characterIds) ? b.characterIds : scene.characterIds,
        referenceMode:
          b.referenceMode === 'full' || b.referenceMode === 'style-only'
            ? b.referenceMode
            : 'auto',
        durationSec: Math.max(3, Math.min(15, Number(b.durationSec) || 6)),
        keyframeStatus: 'idle',
        videoStatus: 'idle',
        motionMode: 'cutout-2d',
        narrationStatus: 'idle',
      }));

      onUpdateProject((prev) => {
        const idx = prev.scenes.findIndex((s) => s.id === scene.id);
        if (idx === -1) return prev;
        const nextList = [
          ...prev.scenes.slice(0, idx),
          ...splitScenes,
          ...prev.scenes.slice(idx + 1),
        ].map((s, i) => ({ ...s, index: i + 1 }));
        return { ...prev, scenes: nextList, updatedAt: Date.now() };
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to split beat.');
    } finally {
      setSplittingSceneId(null);
    }
  };

  return (
    <div className="space-y-8">
      {/* Stage header */}
      <div className="flex flex-col gap-4 border-b border-[#E4E1DA] pb-6 sm:flex-row sm:items-end sm:justify-between">
        <div className="space-y-1">
          <p className="font-mono text-xs text-[#57534E] tabular-nums">
            Stage 01 · {project.scenes.length} beats · {voicesReady}/{project.scenes.length}{' '}
            voiceovers locked
          </p>
          <h1 className="font-display text-3xl font-semibold tracking-tight text-[#18181B]">
            Story, Beats & Voiceover (Audio-First)
          </h1>
          <p className="text-sm text-[#57534E]">
            Generate the beat board, then record native voiceovers first. Any beat that runs over 15s is automatically split into &le;15s beats right here—before a single illustration is drawn.
          </p>
        </div>

        <button
          type="button"
          onClick={onNextStage}
          className="inline-flex items-center gap-2 rounded-lg border border-[#E4E1DA] bg-white px-4 py-2 text-sm font-medium text-[#18181B] hover:bg-[#F2F0EB] whitespace-nowrap shrink-0 cursor-pointer"
        >
          Next: Collage Style
          <ArrowRight className="h-4 w-4" />
        </button>
      </div>

      {/* Source Story Editor */}
      <section className="rounded-2xl border border-[#E4E1DA] bg-white p-6 space-y-5">
        <div className="grid grid-cols-1 gap-4 md:grid-cols-12">
          <div className="md:col-span-7 space-y-1.5">
            <label htmlFor="edit-native-title" className="block text-xs font-medium text-[#57534E]">
              Display Title
            </label>
            <input
              id="edit-native-title"
              type="text"
              value={project.nativeTitle}
              onChange={(e) =>
                onUpdateProject((prev) => ({
                  ...prev,
                  nativeTitle: e.target.value,
                  title: prev.language === 'en' ? e.target.value : prev.title,
                  updatedAt: Date.now(),
                }))
              }
              className="w-full rounded-lg border border-[#E4E1DA] bg-[#FAFAF8] px-3 py-2 text-sm font-medium text-[#18181B] focus:border-[#18181B] focus:bg-white focus:outline-none"
            />
          </div>

          <div className="md:col-span-5 space-y-1.5">
            <span className="block text-xs font-medium text-[#57534E]">Native Narration Language</span>
            <div className="grid grid-cols-2 gap-1 rounded-lg bg-[#F2F0EB] p-1">
              {(['en', 'zh'] as StoryLanguage[]).map((lang) => (
                <button
                  key={lang}
                  type="button"
                  onClick={() =>
                    onUpdateProject((prev) => ({ ...prev, language: lang, updatedAt: Date.now() }))
                  }
                  className={`rounded-md py-1.5 text-xs font-medium transition-colors cursor-pointer ${
                    project.language === lang
                      ? 'bg-white text-[#18181B] shadow-xs'
                      : 'text-[#57534E] hover:text-[#18181B]'
                  }`}
                >
                  {lang === 'en' ? 'English' : '中文 (Mandarin)'}
                </button>
              ))}
            </div>
          </div>
        </div>

        <div className="space-y-1.5">
          <label htmlFor="source-story-text" className="block text-xs font-medium text-[#57534E]">
            Source Story Manuscript
          </label>
          <textarea
            id="source-story-text"
            rows={4}
            value={project.sourceText}
            onChange={(e) =>
              onUpdateProject((prev) => ({
                ...prev,
                sourceText: e.target.value,
                updatedAt: Date.now(),
              }))
            }
            className="w-full rounded-lg border border-[#E4E1DA] bg-[#FAFAF8] px-3.5 py-2.5 text-sm leading-relaxed text-[#18181B] focus:border-[#18181B] focus:bg-white focus:outline-none"
          />
        </div>

        <div className="flex flex-wrap items-center justify-between gap-4 pt-1">
          <div className="space-y-1.5">
            <div className="flex flex-wrap items-center gap-x-5 gap-y-1.5">
              <label className="inline-flex items-center gap-2 text-xs font-medium text-[#18181B] cursor-pointer select-none">
                <input
                  type="checkbox"
                  checked={Boolean(project.useSearchGrounding)}
                  onChange={(e) =>
                    onUpdateProject((prev) => ({
                      ...prev,
                      useSearchGrounding: e.target.checked,
                      updatedAt: Date.now(),
                    }))
                  }
                  className="h-3.5 w-3.5 rounded border-[#E4E1DA] accent-[#D63A2A] cursor-pointer"
                />
                <Globe className="h-3.5 w-3.5 text-[#57534E]" />
                <span>Verify canonical details with Google Search</span>
              </label>

              {hasLockedCastAvailable && (
                <label className="inline-flex items-center gap-2 text-xs font-medium text-[#18181B] cursor-pointer select-none">
                  <input
                    type="checkbox"
                    checked={preserveLockedCast}
                    onChange={(e) =>
                      onUpdateProject((prev) => ({
                        ...prev,
                        castLocked: e.target.checked,
                        updatedAt: Date.now(),
                      }))
                    }
                    className="h-3.5 w-3.5 rounded border-[#E4E1DA] accent-[#D63A2A] cursor-pointer"
                  />
                  <Lock className="h-3.5 w-3.5 text-[#2B7A4B]" />
                  <span>
                    Preserve locked cast identities ({project.characters?.length} character
                    {project.characters?.length === 1 ? '' : 's'})
                  </span>
                </label>
              )}
            </div>
            <p className="text-xs text-[#57534E]">
              {preserveLockedCast
                ? `Re-storyboarding will write new scenes mapped to your exact locked cast${
                    project.castSourceArchive ? ` from ${project.castSourceArchive}` : ''
                  } without modifying their Stage 2 turnaround sheets or Style Bible.`
                : 'Gemini will generate a complete cut-paper storyboard, character bible, palette swatches, and emotional score cues.'}
            </p>
          </div>
          <button
            type="button"
            disabled={isGenerating || isBatchVoices || !project.sourceText.trim()}
            onClick={handleGenerateStoryboard}
            className="inline-flex items-center gap-2 rounded-lg bg-[#D63A2A] px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-[#B92E20] disabled:opacity-50 whitespace-nowrap shrink-0 cursor-pointer"
          >
            {isGenerating ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Wand2 className="h-4 w-4" />
            )}
            {isGenerating ? 'Generating Storyboard...' : '1. Generate Storyboard'}
          </button>
        </div>

        {(project.groundingTrace || (project.groundingSources && project.groundingSources.length > 0)) && (
          <div className="border-t border-[#E4E1DA] pt-4 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="space-y-0.5">
                <p className="text-xs font-semibold text-[#18181B]">
                  {project.groundingTrace?.notes
                    ? 'Google Search Grounding Notes & Prompt Trace'
                    : 'Last Storyboard Prompt Trace'}
                </p>
                <p className="text-[11px] text-[#57534E]">
                  {project.groundingTrace?.notes
                    ? 'Inspect the exact canonical notes retrieved from Google Search and compare the prompt before vs. after grounding.'
                    : 'Search grounding was off for the last generation (before and after prompts are identical).'}
                </p>
              </div>

              <button
                type="button"
                onClick={() => setShowPromptDiff((v) => !v)}
                className="inline-flex items-center gap-1.5 rounded-lg border border-[#E4E1DA] bg-[#FAFAF8] px-3 py-1.5 text-xs font-medium text-[#18181B] hover:bg-[#F2F0EB] whitespace-nowrap shrink-0 cursor-pointer"
              >
                {showPromptDiff ? (
                  <>
                    Hide Details
                    <ChevronUp className="h-3.5 w-3.5" />
                  </>
                ) : (
                  <>
                    Show Grounding & Prompt Diff
                    <ChevronDown className="h-3.5 w-3.5" />
                  </>
                )}
              </button>
            </div>

            {showPromptDiff && (
              <div className="space-y-4">
                {project.groundingTrace?.notes && (
                  <div className="space-y-1.5">
                    <p className="text-[11px] font-medium text-[#57534E]">
                      Search Grounding Notes (Verified Canonical Fact Sheet)
                    </p>
                    <div className="max-h-56 overflow-y-auto rounded-lg border border-[#E4E1DA] bg-[#FAFAF8] p-3.5 text-xs leading-relaxed text-[#18181B] whitespace-pre-wrap">
                      {project.groundingTrace.notes}
                    </div>
                  </div>
                )}

                {((project.groundingTrace?.sources && project.groundingTrace.sources.length > 0) ||
                  (project.groundingSources && project.groundingSources.length > 0)) && (
                  <div className="space-y-1.5">
                    <p className="text-[11px] font-medium text-[#57534E]">
                      Google Search Sources (
                      {(project.groundingTrace?.sources || project.groundingSources || []).length})
                    </p>
                    <div className="flex flex-wrap gap-x-4 gap-y-1">
                      {(project.groundingTrace?.sources || project.groundingSources || [])
                        .slice(0, 8)
                        .map((src) => (
                          <a
                            key={src.uri}
                            href={src.uri}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-1 text-xs text-[#18181B] underline decoration-[#E4E1DA] underline-offset-2 hover:decoration-[#18181B]"
                          >
                            <span className="max-w-[260px] truncate">{src.title}</span>
                            <ExternalLink className="h-3 w-3 text-[#57534E] shrink-0" />
                          </a>
                        ))}
                    </div>
                  </div>
                )}

                {project.groundingTrace && (
                  <div className="space-y-2.5">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="text-[11px] font-medium text-[#57534E]">
                        Before vs. After Grounded Search Modification
                      </span>
                      <div className="inline-flex rounded-lg bg-[#F2F0EB] p-0.5">
                        <button
                          type="button"
                          onClick={() => setDiffTab('prompt')}
                          className={`rounded-md px-2.5 py-1 text-[11px] font-medium transition-colors whitespace-nowrap shrink-0 cursor-pointer ${
                            diffTab === 'prompt'
                              ? 'bg-white text-[#18181B] shadow-xs'
                              : 'text-[#57534E] hover:text-[#18181B]'
                          }`}
                        >
                          Storyboard Prompt
                        </button>
                        <button
                          type="button"
                          onClick={() => setDiffTab('character-bible')}
                          className={`rounded-md px-2.5 py-1 text-[11px] font-medium transition-colors whitespace-nowrap shrink-0 cursor-pointer ${
                            diffTab === 'character-bible'
                              ? 'bg-white text-[#18181B] shadow-xs'
                              : 'text-[#57534E] hover:text-[#18181B]'
                          }`}
                        >
                          Character Bible Output
                        </button>
                      </div>
                    </div>

                    {diffTab === 'prompt' ? (
                      <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
                        <div className="space-y-1">
                          <p className="font-mono text-[11px] text-[#57534E]">
                            Before Grounding (Base Prompt)
                          </p>
                          <pre className="max-h-64 overflow-y-auto rounded-lg border border-[#E4E1DA] bg-[#FAFAF8] p-3 font-mono text-[11px] leading-relaxed text-[#18181B] whitespace-pre-wrap break-words">
                            {project.groundingTrace.promptBeforeGrounding || '(not recorded)'}
                          </pre>
                        </div>
                        <div className="space-y-1">
                          <p className="font-mono text-[11px] text-[#D63A2A]">
                            After Grounding (Prompt Sent to Storyboard Model)
                          </p>
                          <pre className="max-h-64 overflow-y-auto rounded-lg border border-[#E4E1DA] bg-white p-3 font-mono text-[11px] leading-relaxed text-[#18181B] whitespace-pre-wrap break-words">
                            {project.groundingTrace.promptAfterGrounding || '(not recorded)'}
                          </pre>
                        </div>
                      </div>
                    ) : (
                      <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
                        <div className="space-y-1">
                          <p className="font-mono text-[11px] text-[#57534E]">
                            Character Bible (Before)
                          </p>
                          <div className="max-h-56 overflow-y-auto rounded-lg border border-[#E4E1DA] bg-[#FAFAF8] p-3 text-xs leading-relaxed text-[#18181B] whitespace-pre-wrap">
                            {project.groundingTrace.characterBibleBefore || '(none)'}
                          </div>
                        </div>
                        <div className="space-y-1">
                          <p className="font-mono text-[11px] text-[#D63A2A]">
                            Character Bible (After Grounded Generation)
                          </p>
                          <div className="max-h-56 overflow-y-auto rounded-lg border border-[#E4E1DA] bg-white p-3 text-xs leading-relaxed text-[#18181B] whitespace-pre-wrap">
                            {project.groundingTrace.characterBibleAfter || '(none)'}
                          </div>
                        </div>
                      </div>
                    )}
                  </div>
                )}
              </div>
            )}
          </div>
        )}

        {error && (
          <div className="rounded-lg border border-[#D63A2A]/30 bg-[#D63A2A]/5 px-4 py-3 text-xs text-[#D63A2A]">
            {error}
          </div>
        )}
      </section>

      {/* Picture-Locked Multi-Locale Dubbing Switcher */}
      <AudioLocaleSwitcher project={project} onUpdateProject={onUpdateProject} />

      {/* Audio-First Voiceover & Beat Lock Bar */}
      <section className="rounded-2xl border border-[#E4E1DA] bg-white p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="space-y-0.5">
            <div className="flex items-center gap-2">
              <h2 className="font-display text-lg font-semibold text-[#18181B]">
                Voiceover Track &amp; &le;15s Beat Lock
              </h2>
              {allVoicesLocked && (
                <span className="inline-flex items-center gap-1 text-xs font-medium text-[#2B7A4B]">
                  <Check className="h-3.5 w-3.5" />
                  All beats locked (&le;15s)
                </span>
              )}
            </div>
            <p className="text-xs text-[#57534E]">
              Record in one continuous studio read (auto-sliced into per-scene takes) or record per-scene. Any single beat can be re-recorded as a pickup later.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <div className="flex items-center gap-2">
              <label htmlFor="stage1-voice-persona" className="text-xs font-medium text-[#57534E]">
                Narrator
              </label>
              <select
                id="stage1-voice-persona"
                value={project.voiceName}
                onChange={(e) =>
                  onUpdateProject((prev) => ({
                    ...prev,
                    voiceName: e.target.value as VoiceName,
                    updatedAt: Date.now(),
                  }))
                }
                className="rounded-lg border border-[#E4E1DA] bg-[#FAFAF8] px-3 py-1.5 text-xs font-medium text-[#18181B]"
              >
                {VOICE_OPTIONS.map((v) => (
                  <option key={v.id} value={v.id}>
                    {v.label}
                  </option>
                ))}
              </select>
            </div>

            {isBatchVoices ? (
              <button
                type="button"
                onClick={() => abortRef.current?.abort()}
                className="inline-flex items-center gap-1.5 rounded-lg border border-[#D63A2A] bg-white px-4 py-2 text-xs font-medium text-[#D63A2A] cursor-pointer"
              >
                <Square className="h-3.5 w-3.5" />
                Stop Recording
              </button>
            ) : (
              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  disabled={isGenerating || project.scenes.length === 0}
                  onClick={handleOneTakeSession}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-[#18181B] px-3.5 py-2 text-xs font-medium text-white hover:bg-[#D63A2A] disabled:opacity-40 whitespace-nowrap shrink-0 cursor-pointer"
                >
                  <Mic className="h-3.5 w-3.5" />
                  Record One-Take Session
                </button>
                <button
                  type="button"
                  disabled={isGenerating || project.scenes.length === 0}
                  onClick={() => handleBatchVoices(!allVoicesLocked)}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-[#E4E1DA] bg-white px-3.5 py-2 text-xs font-medium text-[#18181B] hover:bg-[#F2F0EB] disabled:opacity-40 whitespace-nowrap shrink-0 cursor-pointer"
                >
                  <Mic className="h-3.5 w-3.5" />
                  {allVoicesLocked ? 'Re-record Per-Scene' : 'Record Per-Scene'}
                </button>
              </div>
            )}
          </div>
        </div>

        {/* Pronunciation Guide (TTS-only override & phonetic hints; captions stay unchanged) */}
        <div className="space-y-2 border-t border-[#E4E1DA] pt-3">
          <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:gap-3">
            <label
              htmlFor="stage1-pronunciation-guide"
              className="text-xs font-medium text-[#57534E] whitespace-nowrap shrink-0"
            >
              Pronunciation Guide
            </label>
            <input
              id="stage1-pronunciation-guide"
              type="text"
              value={project.pronunciationGuide ?? ''}
              onChange={(e) =>
                onUpdateProject((prev) => ({
                  ...prev,
                  pronunciationGuide: e.target.value,
                  updatedAt: Date.now(),
                }))
              }
              placeholder={
                project.language === 'zh'
                  ? 'Use A=B homophone swaps for reliable TTS overrides (captions stay unchanged), e.g. 生僻字=同音字'
                  : 'Use A=B spoken replacements for reliable TTS overrides (captions stay unchanged), e.g. word=spoken-form'
              }
              className="w-full rounded-lg border border-[#E4E1DA] bg-[#FAFAF8] px-3 py-1.5 text-xs text-[#18181B] focus:border-[#18181B] focus:bg-white focus:outline-none"
            />
          </div>

          {(project.pronunciationGuide?.trim() || guideOutdatedScenes.length > 0) && (
            <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-[#57534E]">
              <span>
                {guideMatchedScenes.length > 0
                  ? `Matches ${guideMatchedScenes.length} ${guideMatchedScenes.length === 1 ? 'beat' : 'beats'} (${guideMatchedScenes.map((s) => String(s.index).padStart(2, '0')).join(', ')}).`
                  : 'No beats currently match these pronunciation entries.'}
                {guideOutdatedScenes.length > 0
                  ? ` ${guideOutdatedScenes.length} recorded ${guideOutdatedScenes.length === 1 ? 'beat needs' : 'beats need'} re-recording to apply changes.`
                  : guideMatchedScenes.length > 0 && voicesReady > 0
                    ? ' All matched recordings are up to date.'
                    : ''}
              </span>

              {guideOutdatedScenes.length > 0 && !isBatchVoices && (
                <button
                  type="button"
                  disabled={isGenerating}
                  onClick={() => handleBatchVoices(true)}
                  className="inline-flex items-center gap-1 rounded-md border border-[#D63A2A] bg-white px-2.5 py-1 text-[11px] font-medium text-[#D63A2A] hover:bg-[#D63A2A]/5 disabled:opacity-40 cursor-pointer whitespace-nowrap"
                >
                  <Mic className="h-3 w-3" />
                  Re-record {guideOutdatedScenes.length} affected{' '}
                  {guideOutdatedScenes.length === 1 ? 'beat' : 'beats'}
                </button>
              )}
            </div>
          )}
        </div>

        {voiceSessionNote && (
          <div className="flex items-center gap-2 text-xs font-medium text-[#18181B]">
            <Loader2 className="h-3.5 w-3.5 animate-spin text-[#D63A2A] shrink-0" />
            <span>{voiceSessionNote}</span>
          </div>
        )}
      </section>

      {/* Editable Scene Beats */}
      <section className="space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="font-display text-xl font-semibold text-[#18181B]">
              Scene Storyboard
            </h2>
            <p className="text-xs text-[#57534E] tabular-nums">
              {project.scenes.length} beats · {voicesReady}/{project.scenes.length} voiced · all scripts and collage prompts editable inline
            </p>
          </div>
          <button
            type="button"
            onClick={addScene}
            disabled={isBatchVoices}
            className="inline-flex items-center gap-1.5 rounded-lg border border-[#E4E1DA] bg-white px-3.5 py-1.5 text-xs font-medium text-[#18181B] hover:bg-[#F2F0EB] disabled:opacity-40 cursor-pointer"
          >
            <Plus className="h-3.5 w-3.5" />
            Add Beat
          </button>
        </div>

        <div className="space-y-4">
          {project.scenes.map((scene) => {
            const hasRecordedVoice = Boolean(scene.narrationAudio && scene.narrationDurationSec);
            const estSpeechSec = hasRecordedVoice
              ? Math.ceil(scene.narrationDurationSec!)
              : estimateSpeechSeconds(scene.narrationText, project.language);
            const scriptEditedSinceRecording = Boolean(
              scene.narrationAudio &&
                scene.recordedNarrationText !== undefined &&
                scene.recordedNarrationText !== scene.narrationText
            );
            const sceneEffectiveGuide = normalizePronunciationGuide(
              project.pronunciationGuide,
              scene.pronunciationNotes
            );
            const pronunciationPreview = previewScenePronunciation(
              scene.narrationText,
              sceneEffectiveGuide
            );
            const pronunciationOutdated = isSceneGuideStale(scene);
            const willAutoSplit = hasRecordedVoice
              ? scene.narrationDurationSec! > MAX_SINGLE_SHOT_VOICE_SEC
              : estSpeechSec > 14;
            const isSplittingThis = splittingSceneId === scene.id;
            const isRecordingThis = scene.narrationStatus === 'generating';
            const voiceNote = sceneVoiceNotes[scene.id];

            return (
              <div
                key={scene.id}
                className="rounded-2xl border border-[#E4E1DA] bg-white p-5 space-y-4"
              >
                <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#E4E1DA] pb-3">
                  <div className="flex items-center gap-3 flex-1 min-w-[220px]">
                    <span className="font-mono text-xs font-medium text-[#D63A2A] tabular-nums">
                      {String(scene.index).padStart(2, '0')}
                    </span>
                    <input
                      type="text"
                      value={scene.title}
                      onChange={(e) => updateScene(scene.id, { title: e.target.value })}
                      aria-label={`Scene ${scene.index} title`}
                      className="flex-1 bg-transparent font-display text-base font-semibold text-[#18181B] focus:outline-none border-b border-transparent focus:border-[#18181B]/30 pb-0.5"
                    />
                  </div>

                  <div className="flex flex-wrap items-center gap-2.5 text-xs text-[#57534E]">
                    <select
                      value={scene.backgroundTone}
                      onChange={(e) =>
                        updateScene(scene.id, {
                          backgroundTone: e.target.value as StoryScene['backgroundTone'],
                        })
                      }
                      aria-label={`Scene ${scene.index} paper backdrop`}
                      className="rounded-md border border-[#E4E1DA] bg-[#FAFAF8] px-2.5 py-1 text-xs text-[#18181B]"
                    >
                      <option value="daylight-paper">Archival Cream Paper</option>
                      <option value="moonlit-indigo">Moonlit Indigo Paper</option>
                      <option value="warm-dusk">Warm Dusk Wash</option>
                    </select>

                    <select
                      value={normalizeSceneMusicMood(scene.musicMood)}
                      onChange={(e) =>
                        updateScene(scene.id, {
                          musicMood: e.target.value as SceneMusicMood,
                        })
                      }
                      aria-label={`Scene ${scene.index} emotional score mood`}
                      className="rounded-md border border-[#E4E1DA] bg-[#FAFAF8] px-2.5 py-1 text-xs text-[#18181B]"
                    >
                      {MUSIC_MOOD_ORDER.map((moodId) => (
                        <option key={moodId} value={moodId}>
                          {MUSIC_MOOD_META[moodId].label}
                        </option>
                      ))}
                    </select>

                    <label className="inline-flex items-center gap-1.5 font-mono tabular-nums">
                      <input
                        type="number"
                        min={3}
                        max={15}
                        value={scene.durationSec}
                        onChange={(e) =>
                          updateScene(scene.id, {
                            durationSec: Math.max(3, Math.min(15, Number(e.target.value) || 6)),
                          })
                        }
                        className="w-12 rounded-md border border-[#E4E1DA] bg-[#FAFAF8] px-2 py-1 text-right text-xs text-[#18181B]"
                      />
                      <span>s</span>
                    </label>

                    <button
                      type="button"
                      disabled={
                        Boolean(splittingSceneId) ||
                        isBatchVoices ||
                        isRecordingThis ||
                        !scene.narrationText.trim()
                      }
                      onClick={() => handleSplitScene(scene)}
                      title="Split this beat into 2 consecutive shots"
                      className={`inline-flex items-center gap-1 rounded-md border px-2 py-1 text-[11px] font-medium transition-colors disabled:opacity-40 cursor-pointer ${
                        willAutoSplit
                          ? 'border-[#D63A2A] text-[#D63A2A] hover:bg-[#D63A2A]/5'
                          : 'border-[#E4E1DA] text-[#57534E] hover:bg-[#F2F0EB] hover:text-[#18181B]'
                      }`}
                    >
                      {isSplittingThis ? (
                        <Loader2 className="h-3 w-3 animate-spin" />
                      ) : (
                        <Scissors className="h-3 w-3" />
                      )}
                      {isSplittingThis ? 'Splitting...' : 'Split Beat'}
                    </button>

                    {project.scenes.length > 1 && (
                      <button
                        type="button"
                        disabled={isBatchVoices}
                        onClick={() => removeScene(scene.id)}
                        className="p-1 text-[#57534E] hover:text-[#D63A2A] disabled:opacity-40 cursor-pointer"
                        aria-label={`Remove scene ${scene.index}`}
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    )}
                  </div>
                </div>

                <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
                  <div className="space-y-3">
                    <div className="space-y-1">
                      <div className="flex items-center justify-between gap-2">
                        <label className="block text-xs font-medium text-[#57534E]">
                          Voiceover &amp; Caption Script ({project.language === 'zh' ? '中文' : 'English'})
                        </label>
                        <span
                          className={`font-mono text-[11px] tabular-nums ${
                            willAutoSplit
                              ? 'font-medium text-[#D63A2A]'
                              : pronunciationOutdated
                                ? 'font-medium text-[#B45309]'
                                : hasRecordedVoice && !scriptEditedSinceRecording
                                  ? 'font-medium text-[#2B7A4B]'
                                  : 'text-[#57534E]'
                          }`}
                        >
                          {hasRecordedVoice
                            ? scriptEditedSinceRecording
                              ? `${scene.narrationDurationSec!.toFixed(1)}s recorded · script edited`
                              : pronunciationOutdated
                                ? `${scene.narrationDurationSec!.toFixed(1)}s recorded · guide updated`
                                : willAutoSplit
                                  ? `${scene.narrationDurationSec!.toFixed(1)}s voice · will auto-split`
                                  : `${scene.narrationDurationSec!.toFixed(1)}s voice locked`
                            : willAutoSplit
                              ? `~${estSpeechSec}s est. · auto-splits on voiceover`
                              : `~${estSpeechSec}s est.`}
                        </span>
                      </div>
                      <textarea
                        rows={2}
                        value={scene.narrationText}
                        onChange={(e) => updateScene(scene.id, { narrationText: e.target.value })}
                        className="w-full rounded-lg border border-[#E4E1DA] bg-[#FAFAF8] px-3 py-2 text-sm text-[#18181B] focus:border-[#18181B] focus:bg-white focus:outline-none"
                      />
                      {pronunciationPreview.isAffected && (
                        <p className="text-[11px] text-[#57534E]">
                          <span className="font-medium text-[#18181B]">TTS guide:</span>{' '}
                          {[
                            ...pronunciationPreview.matchedOverrides.map(
                              (ov) => `${ov.from} → ${ov.to}`
                            ),
                            ...pronunciationPreview.matchedHints,
                          ].join(' · ')}
                        </p>
                      )}
                    </div>

                    <div className="space-y-1">
                      <label className="block text-xs font-medium text-[#57534E]">
                        Translated Subtitle ({project.language === 'zh' ? 'English' : '中文'})
                      </label>
                      <input
                        type="text"
                        value={scene.translationText}
                        onChange={(e) => updateScene(scene.id, { translationText: e.target.value })}
                        placeholder={
                          project.language === 'zh'
                            ? 'Optional English translation for bilingual captions'
                            : 'Optional Chinese translation for bilingual captions'
                        }
                        className="w-full rounded-lg border border-[#E4E1DA] bg-[#FAFAF8] px-3 py-1.5 text-xs text-[#18181B] focus:border-[#18181B] focus:bg-white focus:outline-none"
                      />
                    </div>
                  </div>

                  <div className="space-y-3">
                    <div className="space-y-1">
                      <label className="block text-xs font-medium text-[#57534E]">
                        Collage Illustration Prompt (Visual Direction)
                      </label>
                      <textarea
                        rows={2}
                        value={scene.visualPrompt}
                        onChange={(e) => updateScene(scene.id, { visualPrompt: e.target.value })}
                        className="w-full rounded-lg border border-[#E4E1DA] bg-[#FAFAF8] px-3 py-2 text-xs leading-relaxed text-[#18181B] focus:border-[#18181B] focus:bg-white focus:outline-none"
                      />
                    </div>
                    <div className="space-y-1">
                      <label className="block text-xs font-medium text-[#57534E]">
                        Cutout Animation Choreography
                      </label>
                      <input
                        type="text"
                        value={scene.motionPrompt}
                        onChange={(e) => updateScene(scene.id, { motionPrompt: e.target.value })}
                        className="w-full rounded-lg border border-[#E4E1DA] bg-[#FAFAF8] px-3 py-1.5 text-xs text-[#18181B] focus:border-[#18181B] focus:bg-white focus:outline-none"
                      />
                    </div>
                  </div>
                </div>

                {/* Per-Beat Cast Tagging Row (when structured cast exists) */}
                {project.characters && project.characters.length > 0 && (
                  <div className="flex flex-wrap items-center gap-2 border-t border-[#E4E1DA] pt-3">
                    <span className="text-[11px] font-medium text-[#57534E]">Cast in beat:</span>
                    {project.characters.map((char) => {
                      const currentIds = Array.isArray(scene.characterIds) ? scene.characterIds : [];
                      const isTagged = currentIds.includes(char.id);
                      return (
                        <button
                          key={char.id}
                          type="button"
                          onClick={() => {
                            const nextIds = isTagged
                              ? currentIds.filter((id) => id !== char.id)
                              : [...currentIds, char.id];
                            updateScene(scene.id, {
                              characterIds: nextIds,
                              referenceMode: nextIds.length > 0 ? 'full' : 'style-only',
                            });
                          }}
                          className={`inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-[11px] font-medium transition-colors cursor-pointer ${
                            isTagged
                              ? 'border-[#18181B] bg-[#18181B] text-white'
                              : 'border-[#E4E1DA] bg-[#FAFAF8] text-[#57534E] hover:text-[#18181B]'
                          }`}
                        >
                          {isTagged && <Check className="h-3 w-3" />}
                          {char.name}
                        </button>
                      );
                    })}
                    <button
                      type="button"
                      onClick={() =>
                        updateScene(scene.id, {
                          characterIds: [],
                          referenceMode: 'style-only',
                        })
                      }
                      className={`rounded-md border px-2 py-0.5 text-[11px] font-medium transition-colors cursor-pointer ${
                        !scene.characterIds || scene.characterIds.length === 0
                          ? 'border-[#18181B] bg-white text-[#18181B]'
                          : 'border-[#E4E1DA] bg-[#FAFAF8] text-[#57534E] hover:text-[#18181B]'
                      }`}
                    >
                      Scenery Only
                    </button>
                  </div>
                )}

                {/* Per-Beat Audio-First Voiceover Strip */}
                <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[#E4E1DA] pt-3">
                  <div className="flex-1 min-w-[220px]">
                    {voiceNote ? (
                      <span className="inline-flex items-center gap-2 text-xs font-medium text-[#18181B]">
                        <Loader2 className="h-3.5 w-3.5 animate-spin text-[#D63A2A] shrink-0" />
                        {voiceNote}
                      </span>
                    ) : scene.narrationAudio ? (
                      <audio
                        key={`${scene.id}-${scene.narrationAudio.length}-${scene.narrationAudio.slice(-24)}`}
                        controls
                        src={scene.narrationAudio}
                        className="h-9 w-full max-w-md"
                      />
                    ) : (
                      <span className="text-xs text-[#57534E]">
                        Record voiceover to lock this beat’s exact shot duration (&le;15s).
                      </span>
                    )}
                  </div>

                  <button
                    type="button"
                    disabled={isRecordingThis || isBatchVoices || !scene.narrationText.trim()}
                    onClick={() => generateVoiceForScene(scene)}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-[#E4E1DA] bg-white px-3 py-1.5 text-xs font-medium text-[#18181B] hover:bg-[#F2F0EB] disabled:opacity-40 whitespace-nowrap shrink-0 cursor-pointer"
                  >
                    {isRecordingThis ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin text-[#D63A2A]" />
                    ) : (
                      <Mic className="h-3.5 w-3.5" />
                    )}
                    {scene.narrationAudio ? 'Re-record Voice' : 'Record Voiceover'}
                  </button>
                </div>

                {scene.narrationError && (
                  <p className="text-xs text-[#D63A2A]">{scene.narrationError}</p>
                )}
              </div>
            );
          })}
        </div>
      </section>
    </div>
  );
}
