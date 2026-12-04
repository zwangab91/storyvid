import {
  ArrowRight,
  Film,
  Loader2,
  Mic,
  Scissors,
  Square,
} from 'lucide-react';
import { useRef, useState } from 'react';
import type {
  MotionMode,
  StoryProject,
  StoryScene,
  VideoDurationMode,
} from '../types/studio';
import {
  computeTargetVideoDurationSec,
  measureAudioDuration,
  measureVideoDuration,
  requestSceneKeyframe,
  requestSceneNarration,
  requestSceneVideo,
  requestSplitBeat,
} from '../utils/apiClient';
import { normalizeSceneMusicMood } from '../utils/musicMoods';
import { normalizePronunciationGuide } from '../utils/pronunciationGuide';

interface StageMotionAudioProps {
  project: StoryProject;
  onUpdateProject: (updater: (prev: StoryProject) => StoryProject) => void;
  onGoToStory: () => void;
  onNextStage: () => void;
}

const MAX_SINGLE_SHOT_VOICE_SEC = 13.8;

const DURATION_MODE_OPTIONS: Array<{ id: VideoDurationMode; label: string }> = [
  { id: 'auto', label: 'Auto (Match Voice)' },
  { id: '5s', label: '5s' },
  { id: '8s', label: '8s' },
  { id: '12s', label: '12s' },
  { id: '15s', label: '15s' },
];

export function StageMotionAudio({
  project,
  onUpdateProject,
  onGoToStory,
  onNextStage,
}: StageMotionAudioProps) {
  const [isBatchVideos, setIsBatchVideos] = useState(false);
  const [sceneStatusNotes, setSceneStatusNotes] = useState<Record<string, string>>({});
  const abortRef = useRef<AbortController | null>(null);

  const voicesReady = project.scenes.filter((s) => Boolean(s.narrationAudio)).length;
  const videosReady = project.scenes.filter((s) => Boolean(s.videoClipUrl)).length;
  const durationMode: VideoDurationMode = project.videoClipDuration || 'auto';

  const setSceneNote = (sceneId: string, note: string | null) => {
    setSceneStatusNotes((prev) => {
      if (!note) {
        if (!(sceneId in prev)) return prev;
        const next = { ...prev };
        delete next[sceneId];
        return next;
      }
      return { ...prev, [sceneId]: note };
    });
  };

  const updateScene = (sceneId: string, patch: Partial<StoryScene>) => {
    onUpdateProject((prev) => ({
      ...prev,
      scenes: prev.scenes.map((s) => (s.id === sceneId ? { ...s, ...patch } : s)),
      updatedAt: Date.now(),
    }));
  };

  const ensureSceneKeyframe = async (
    scene: StoryScene,
    signal?: AbortSignal,
    previousKeyframeOverride?: string
  ): Promise<string | null> => {
    if (scene.keyframeImage) return scene.keyframeImage;
    updateScene(scene.id, { keyframeStatus: 'generating', keyframeError: undefined });
    setSceneNote(scene.id, 'Illustrating collage keyframe...');
    const characters = project.characters ?? [];
    const hasCast = characters.length > 0;
    const canUsePilotCoverFallback = Boolean(
      project.isPilot && !project.groundingTrace && project.coverImage
    );
    const effectiveReference =
      project.referenceSheetImage || (canUsePilotCoverFallback ? project.coverImage : undefined);

    const taggedIds = Array.isArray(scene.characterIds) ? scene.characterIds : [];
    let prevKf = previousKeyframeOverride;
    if (!prevKf) {
      const idx = project.scenes.findIndex((s) => s.id === scene.id);
      if (hasCast) {
        if (taggedIds.length > 0) {
          const targetSet = new Set(taggedIds);
          for (let i = idx - 1; i >= 0; i--) {
            const candidate = project.scenes[i];
            if (!candidate.keyframeImage) continue;
            const cIds = Array.isArray(candidate.characterIds) ? candidate.characterIds : [];
            if (cIds.some((id) => targetSet.has(id))) {
              prevKf = candidate.keyframeImage;
              break;
            }
          }
        }
      } else if (scene.referenceMode === 'style-only') {
        const immediatePrev = idx > 0 ? project.scenes[idx - 1] : undefined;
        if (
          immediatePrev?.keyframeImage &&
          (immediatePrev.referenceMode === 'style-only' ||
            immediatePrev.lastResolvedReferenceMode === 'style-only')
        ) {
          prevKf = immediatePrev.keyframeImage;
        }
      } else {
        for (let i = idx - 1; i >= 0; i--) {
          const candidate = project.scenes[i];
          if (
            candidate.keyframeImage &&
            candidate.referenceMode !== 'style-only' &&
            candidate.lastResolvedReferenceMode !== 'style-only'
          ) {
            prevKf = candidate.keyframeImage;
            break;
          }
        }
      }
    }

    try {
      const kfResult = await requestSceneKeyframe(
        hasCast
          ? {
              storyTitle: project.title,
              sceneTitle: scene.title,
              visualPrompt: scene.visualPrompt,
              backgroundTone: scene.backgroundTone,
              styleProfile: project.styleProfile,
              imageQuality: project.imageQuality,
              useCastMode: true,
              characterReferences: taggedIds
                .map((id) => characters.find((c) => c.id === id))
                .filter((c): c is NonNullable<typeof c> => Boolean(c))
                .map((c) => ({
                  id: c.id,
                  name: c.name,
                  description: c.description,
                  image: c.referenceSheetImage,
                })),
              previousKeyframeImage: prevKf,
              referenceMode: taggedIds.length > 0 ? 'full' : 'style-only',
            }
          : {
              storyTitle: project.title,
              sceneTitle: scene.title,
              visualPrompt: scene.visualPrompt,
              backgroundTone: scene.backgroundTone,
              styleProfile: project.styleProfile,
              imageQuality: project.imageQuality,
              referenceSheetImage: scene.referenceMode === 'style-only' ? undefined : effectiveReference,
              previousKeyframeImage: prevKf,
              referenceMode: scene.referenceMode || 'auto',
            },
        signal
      );
      updateScene(scene.id, {
        keyframeImage: kfResult.imageDataUrl,
        lastResolvedReferenceMode: kfResult.resolvedReferenceMode,
        keyframeStatus: 'ready',
        keyframeError: undefined,
      });
      return kfResult.imageDataUrl;
    } catch (err) {
      if (signal?.aborted) {
        updateScene(scene.id, { keyframeStatus: 'idle' });
        return null;
      }
      updateScene(scene.id, {
        keyframeStatus: 'error',
        keyframeError: err instanceof Error ? err.message : 'Failed to generate keyframe.',
      });
      return null;
    } finally {
      setSceneNote(scene.id, null);
    }
  };

  const renderSingleShotVideo = async (
    scene: StoryScene,
    keyframeImage: string,
    measuredVoiceSec: number | undefined,
    signal?: AbortSignal
  ) => {
    const targetDurationSec = computeTargetVideoDurationSec(
      {
        durationSec: scene.durationSec,
        narrationDurationSec: measuredVoiceSec,
        narrationText: scene.narrationText,
      },
      durationMode,
      project.language
    );

    const characters = project.characters ?? [];
    const taggedIds = Array.isArray(scene.characterIds) ? scene.characterIds : [];
    const characterReferences = taggedIds
      .map((id) => characters.find((c) => c.id === id))
      .filter((c): c is NonNullable<typeof c> => Boolean(c))
      .map((c) => ({
        id: c.id,
        name: c.name,
        description: c.description,
        image: c.referenceSheetImage,
      }));

    updateScene(scene.id, { videoStatus: 'generating', videoError: undefined });
    setSceneNote(scene.id, `Rendering ${targetDurationSec}s AI cutout animation...`);
    try {
      const result = await requestSceneVideo(
        {
          keyframeImage,
          motionPrompt: scene.motionPrompt,
          visualPrompt: scene.visualPrompt,
          narrationText: scene.narrationText,
          translationText: scene.translationText,
          language: project.language,
          styleProfile: project.styleProfile,
          characterReferences: characterReferences.length > 0 ? characterReferences : undefined,
          durationSec: targetDurationSec,
        },
        signal
      );
      const actualClipDuration =
        (await measureVideoDuration(result.videoDataUrl)) || result.durationSec || targetDurationSec;
      updateScene(scene.id, {
        videoClipUrl: result.videoDataUrl,
        videoDurationSec: actualClipDuration,
        videoRenderedNarrationText: scene.narrationText,
        videoInteractionId: result.interactionId,
        motionMode: 'ai-video',
        videoStatus: 'ready',
        videoError: undefined,
      });
    } catch (err) {
      if (signal?.aborted) {
        updateScene(scene.id, { videoStatus: scene.videoClipUrl ? 'ready' : 'idle' });
        return;
      }
      updateScene(scene.id, {
        videoStatus: 'error',
        videoError: err instanceof Error ? err.message : 'Failed to render AI video clip.',
      });
    } finally {
      setSceneNote(scene.id, null);
    }
  };

  /**
   * Automated Approach 1:
   * Whenever a beat's recorded voiceover exceeds the 15s single-shot video limit,
   * automatically break it into <=15s sub-beats and generate each sub-beat's
   * fresh voiceover, Nano Banana collage keyframe, and (when animating) exact-duration
   * single-shot Omni Flash clip—zero manual back-and-forth to Stage 3.
   */
  const autoSplitAndProduceSubBeats = async (
    scene: StoryScene,
    measuredSec: number,
    options: { alsoRenderVideo: boolean; signal?: AbortSignal; depth?: number }
  ) => {
    const { alsoRenderVideo, signal, depth = 0 } = options;
    const targetParts = Math.max(2, Math.min(6, Math.ceil(measuredSec / 10)));

    updateScene(scene.id, {
      narrationStatus: 'generating',
      videoStatus: alsoRenderVideo ? 'generating' : scene.videoStatus,
      narrationError: undefined,
      videoError: undefined,
    });
    setSceneNote(
      scene.id,
      `Voiceover measured ${measuredSec.toFixed(1)}s (>15s) — auto-splitting into ${targetParts} beats & generating illustrations...`
    );

    let splitScenes: StoryScene[];
    try {
      const splitResult = await requestSplitBeat(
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
        updateScene(scene.id, {
          narrationStatus: scene.narrationAudio ? 'ready' : 'idle',
          videoStatus: scene.videoClipUrl ? 'ready' : 'idle',
        });
        return;
      }

      const stamp = Date.now();
      splitScenes = splitResult.beats.map((b, i) => ({
        id: `${project.id}-auto-${stamp}-${i + 1}`,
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
        keyframeStatus: 'generating',
        videoStatus: alsoRenderVideo ? 'generating' : 'idle',
        motionMode: 'cutout-2d',
        narrationStatus: 'generating',
      }));

      // Replace the single over-length scene in-place with the new <=15s sub-beats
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
          narrationStatus: scene.narrationAudio ? 'ready' : 'error',
          videoStatus: scene.videoClipUrl ? 'ready' : 'idle',
          videoError: err instanceof Error ? err.message : 'Failed to auto-split beat.',
        });
      }
      return;
    }

    // Automatically produce voiceover, Nano Banana keyframe, and Omni Flash animation for each new sub-beat
    let lastSubKeyframe: string | undefined;
    for (const subScene of splitScenes) {
      if (signal?.aborted) break;

      // 1. Voiceover for sub-beat
      let subVoiceSec: number | undefined;
      setSceneNote(subScene.id, 'Recording sub-beat voiceover...');
      const subGuide = normalizePronunciationGuide(
        project.pronunciationGuide,
        subScene.pronunciationNotes
      );
      try {
        const narRes = await requestSceneNarration(
          {
            text: subScene.narrationText,
            language: project.language,
            voiceName: project.voiceName,
            mood: subScene.musicMood,
            pronunciationGuide: subGuide || undefined,
          },
          signal
        );
        subVoiceSec = await measureAudioDuration(narRes.audioDataUrl);
        updateScene(subScene.id, {
          narrationAudio: narRes.audioDataUrl,
          narrationDurationSec: subVoiceSec,
          recordedNarrationText: subScene.narrationText,
          recordedPronunciationGuide: subGuide,
          oneTakeTrackId: undefined,
          oneTakeStartSec: undefined,
          oneTakeEndSec: undefined,
          narrationStatus: 'ready',
          narrationError: undefined,
        });

        // Guard: if a sub-beat STILL exceeds 15s (e.g. massive pasted paragraph), split once more automatically
        if (subVoiceSec > MAX_SINGLE_SHOT_VOICE_SEC && depth < 1) {
          setSceneNote(subScene.id, null);
          await autoSplitAndProduceSubBeats(
            {
              ...subScene,
              narrationAudio: narRes.audioDataUrl,
              narrationDurationSec: subVoiceSec,
              recordedNarrationText: subScene.narrationText,
              recordedPronunciationGuide: subGuide,
              narrationStatus: 'ready',
            },
            subVoiceSec,
            { alsoRenderVideo, signal, depth: depth + 1 }
          );
          continue;
        }
      } catch (err) {
        if (signal?.aborted) {
          updateScene(subScene.id, {
            narrationStatus: 'idle',
            keyframeStatus: 'idle',
            videoStatus: 'idle',
          });
          setSceneNote(subScene.id, null);
          break;
        }
        updateScene(subScene.id, {
          narrationStatus: 'error',
          narrationError: err instanceof Error ? err.message : 'Failed to generate sub-beat voice.',
        });
      }

      if (signal?.aborted) break;

      // 2. Keyframe illustration (Nano Banana 2) right inside Stage 4
      const subKeyframe = await ensureSceneKeyframe(subScene, signal, lastSubKeyframe);
      if (subKeyframe && subScene.referenceMode !== 'style-only') {
        lastSubKeyframe = subKeyframe;
      }
      if (signal?.aborted) break;

      // 3. Exact-duration <=15s single-shot Omni Flash animation
      if (alsoRenderVideo && subKeyframe) {
        await renderSingleShotVideo(subScene, subKeyframe, subVoiceSec, signal);
      } else if (alsoRenderVideo && !subKeyframe) {
        updateScene(subScene.id, {
          videoStatus: 'error',
          videoError: 'Keyframe illustration failed before video render.',
        });
      }
    }
  };

  const generateVoiceForScene = async (
    scene: StoryScene,
    signal?: AbortSignal,
    options?: { alsoRenderVideo?: boolean }
  ): Promise<{ split: boolean; duration: number | null }> => {
    if (!scene.narrationText.trim()) return { split: false, duration: null };
    updateScene(scene.id, { narrationStatus: 'generating', narrationError: undefined });
    const effectiveGuide = normalizePronunciationGuide(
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
          pronunciationGuide: effectiveGuide || undefined,
        },
        signal
      );
      const duration = await measureAudioDuration(result.audioDataUrl);

      // Automatically split any beat whose voiceover exceeds the 15s single-shot limit
      if (duration > MAX_SINGLE_SHOT_VOICE_SEC) {
        const shouldAlsoAnimate =
          Boolean(options?.alsoRenderVideo) || Boolean(scene.videoClipUrl);
        await autoSplitAndProduceSubBeats(
          {
            ...scene,
            narrationAudio: result.audioDataUrl,
            narrationDurationSec: duration,
            recordedNarrationText: scene.narrationText,
            recordedPronunciationGuide: effectiveGuide,
          },
          duration,
          { alsoRenderVideo: shouldAlsoAnimate, signal }
        );
        return { split: true, duration };
      }

      updateScene(scene.id, {
        narrationAudio: result.audioDataUrl,
        narrationDurationSec: duration,
        recordedNarrationText: scene.narrationText,
        recordedPronunciationGuide: effectiveGuide,
        oneTakeTrackId: undefined,
        oneTakeStartSec: undefined,
        oneTakeEndSec: undefined,
        narrationStatus: 'ready',
        narrationError: undefined,
      });
      return { split: false, duration };
    } catch (err) {
      if (signal?.aborted) {
        updateScene(scene.id, { narrationStatus: scene.narrationAudio ? 'ready' : 'idle' });
        return { split: false, duration: null };
      }
      updateScene(scene.id, {
        narrationStatus: 'error',
        narrationError: err instanceof Error ? err.message : 'Failed to generate narration.',
      });
      return { split: false, duration: null };
    }
  };

  const renderVideoForScene = async (scene: StoryScene, signal?: AbortSignal) => {
    // Audio-First: in Auto mode, ensure voiceover is recorded first so we lock exact <=15s duration
    let measuredVoiceSec = scene.narrationDurationSec;
    const needsVoiceRecording =
      durationMode === 'auto' &&
      Boolean(scene.narrationText.trim()) &&
      (!scene.narrationAudio ||
        !scene.narrationDurationSec ||
        (scene.recordedNarrationText !== undefined &&
          scene.recordedNarrationText !== scene.narrationText));

    if (needsVoiceRecording) {
      const voiceRes = await generateVoiceForScene(scene, signal, { alsoRenderVideo: true });
      if (signal?.aborted || voiceRes.split) {
        // If it exceeded 15s, autoSplitAndProduceSubBeats already illustrated, voiced, & animated all sub-beats!
        return;
      }
      if (voiceRes.duration !== null) {
        measuredVoiceSec = voiceRes.duration;
      }
    } else if (measuredVoiceSec && measuredVoiceSec > MAX_SINGLE_SHOT_VOICE_SEC) {
      // Existing saved beat >15s: auto-split, illustrate, voice, & animate seamlessly in one click
      await autoSplitAndProduceSubBeats(scene, measuredVoiceSec, {
        alsoRenderVideo: true,
        signal,
      });
      return;
    }

    const keyframeImage = await ensureSceneKeyframe(scene, signal);
    if (!keyframeImage || signal?.aborted) return;

    await renderSingleShotVideo(scene, keyframeImage, measuredVoiceSec, signal);
  };

  const handleBatchVideos = async () => {
    const targets = project.scenes.filter((s) => !s.videoClipUrl);
    if (targets.length === 0) return;

    const controller = new AbortController();
    abortRef.current = controller;
    setIsBatchVideos(true);
    try {
      for (const scene of targets) {
        if (controller.signal.aborted) break;
        await renderVideoForScene(scene, controller.signal);
      }
    } finally {
      setIsBatchVideos(false);
      abortRef.current = null;
    }
  };

  const anyBatchRunning = isBatchVideos;
  const anyMissingVideos = project.scenes.some((s) => !s.videoClipUrl);

  return (
    <div className="space-y-8">
      <div className="flex flex-col gap-4 border-b border-[#E4E1DA] pb-6 sm:flex-row sm:items-end sm:justify-between">
        <div className="space-y-1">
          <p className="font-mono text-xs text-[#57534E] tabular-nums">
            Stage 04 · {videosReady}/{project.scenes.length} AI clips · {voicesReady}/
            {project.scenes.length} voiceovers locked
          </p>
          <h1 className="font-display text-3xl font-semibold tracking-tight text-[#18181B]">
            AI Cutout Animation
          </h1>
          <p className="text-sm text-[#57534E]">
            Render exact-duration (3–15s) single-shot Omni Flash animations matched to each beat’s locked Stage 1 voiceover.
          </p>
        </div>

        <button
          type="button"
          onClick={onNextStage}
          className="inline-flex items-center gap-2 rounded-lg bg-[#D63A2A] px-4 py-2 text-sm font-medium text-white hover:bg-[#B92E20] whitespace-nowrap shrink-0 cursor-pointer"
        >
          Next: Screening &amp; Mix
          <ArrowRight className="h-4 w-4" />
        </button>
      </div>

      {/* Studio Batch Controls */}
      <section className="rounded-2xl border border-[#E4E1DA] bg-white p-5 flex flex-wrap items-center justify-between gap-4">
        <div className="flex flex-wrap items-center gap-4">
          <div className="flex items-center gap-2">
            <span className="text-xs font-medium text-[#57534E]">AI Clip Length</span>
            <div className="inline-flex rounded-lg bg-[#F2F0EB] p-0.5">
              {DURATION_MODE_OPTIONS.map((opt) => (
                <button
                  key={opt.id}
                  type="button"
                  onClick={() =>
                    onUpdateProject((prev) => ({
                      ...prev,
                      videoClipDuration: opt.id,
                      updatedAt: Date.now(),
                    }))
                  }
                  className={`rounded-md px-2.5 py-1 font-mono text-xs tabular-nums whitespace-nowrap shrink-0 cursor-pointer ${
                    durationMode === opt.id
                      ? 'bg-white text-[#18181B] shadow-xs'
                      : 'text-[#57534E] hover:text-[#18181B]'
                  }`}
                >
                  {opt.label}
                </button>
              ))}
            </div>
          </div>

          {voicesReady < project.scenes.length && (
            <button
              type="button"
              onClick={onGoToStory}
              className="text-xs text-[#57534E] underline hover:text-[#18181B] cursor-pointer"
            >
              {project.scenes.length - voicesReady} voiceover(s) not recorded yet (Stage 1)
            </button>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          {anyBatchRunning ? (
            <button
              type="button"
              onClick={() => abortRef.current?.abort()}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[#D63A2A] bg-white px-4 py-2 text-xs font-medium text-[#D63A2A] cursor-pointer"
            >
              <Square className="h-3.5 w-3.5" />
              Stop Queue
            </button>
          ) : (
            <button
              type="button"
              disabled={!anyMissingVideos}
              onClick={handleBatchVideos}
              className="inline-flex items-center gap-1.5 rounded-lg bg-[#18181B] px-4 py-2 text-xs font-medium text-white hover:bg-[#D63A2A] disabled:opacity-40 whitespace-nowrap shrink-0 cursor-pointer"
            >
              <Film className="h-3.5 w-3.5" />
              Render Missing AI Videos ({project.scenes.filter((s) => !s.videoClipUrl).length})
            </button>
          )}
        </div>
      </section>

      {/* Per-Scene Motion & Narration Rows */}
      <section className="space-y-4">
        {project.scenes.map((scene) => {
          const isRenderingVideo = scene.videoStatus === 'generating';
          const isRenderingVoice = scene.narrationStatus === 'generating';
          const isRenderingKeyframe = scene.keyframeStatus === 'generating';
          const statusNote = sceneStatusNotes[scene.id];
          const isSceneBusy = isRenderingVideo || isRenderingKeyframe || Boolean(statusNote);
          const targetDurationSec = computeTargetVideoDurationSec(
            scene,
            durationMode,
            project.language
          );
          const voiceExceedsShotLimit = Boolean(
            scene.narrationDurationSec && scene.narrationDurationSec > MAX_SINGLE_SHOT_VOICE_SEC
          );
          const clipShorterThanVoice = Boolean(
            scene.videoClipUrl &&
              scene.videoDurationSec &&
              scene.narrationDurationSec &&
              scene.narrationDurationSec <= MAX_SINGLE_SHOT_VOICE_SEC &&
              scene.videoDurationSec < Math.ceil(scene.narrationDurationSec)
          );
          const clipScriptOutdated = Boolean(
            scene.videoClipUrl &&
              scene.videoRenderedNarrationText !== undefined &&
              scene.videoRenderedNarrationText !== scene.narrationText
          );

          return (
            <article
              key={scene.id}
              className="grid grid-cols-1 gap-6 rounded-2xl border border-[#E4E1DA] bg-white p-5 lg:grid-cols-12"
            >
              {/* Left 5 cols: Preview (AI video or keyframe) */}
              <div className="lg:col-span-5 space-y-3">
                <div className="relative aspect-video w-full overflow-hidden rounded-xl border border-[#E4E1DA] paper-matte flex items-center justify-center">
                  {scene.motionMode === 'ai-video' && scene.videoClipUrl ? (
                    <video
                      ref={(el) => {
                        if (el) {
                          el.defaultMuted = true;
                          el.muted = true;
                          el.volume = 0;
                        }
                      }}
                      src={scene.videoClipUrl}
                      controls
                      muted
                      playsInline
                      onLoadedMetadata={(e) => {
                        e.currentTarget.muted = true;
                        e.currentTarget.volume = 0;
                      }}
                      onPlay={(e) => {
                        e.currentTarget.muted = true;
                        e.currentTarget.volume = 0;
                      }}
                      onVolumeChange={(e) => {
                        if (!e.currentTarget.muted || e.currentTarget.volume !== 0) {
                          e.currentTarget.muted = true;
                          e.currentTarget.volume = 0;
                        }
                      }}
                      className="h-full w-full object-cover"
                    />
                  ) : scene.keyframeImage ? (
                    <img
                      src={scene.keyframeImage}
                      alt={scene.title}
                      referrerPolicy="no-referrer"
                      className="h-full w-full object-cover"
                    />
                  ) : (
                    <p className="px-6 text-center text-xs text-[#57534E]">
                      Keyframe will be illustrated automatically when rendering this beat.
                    </p>
                  )}

                  {isSceneBusy && (
                    <div className="absolute inset-0 flex flex-col items-center justify-center gap-2 bg-white/88 backdrop-blur-xs px-4 text-center">
                      <Loader2 className="h-6 w-6 animate-spin text-[#D63A2A]" />
                      <p className="text-xs font-medium text-[#18181B]">
                        {statusNote ||
                          (isRenderingKeyframe
                            ? 'Illustrating collage keyframe...'
                            : `Rendering ${targetDurationSec}s AI cutout animation...`)}
                      </p>
                      <p className="text-[11px] text-[#57534E]">
                        Audio-first single-shot pipeline (3–15s per beat).
                      </p>
                    </div>
                  )}
                </div>

                {/* Hybrid Motion Switch */}
                <div className="flex items-center justify-between gap-2">
                  <div className="inline-flex rounded-lg bg-[#F2F0EB] p-0.5">
                    {([
                      { id: 'cutout-2d', label: '2D Cutout Motion' },
                      { id: 'ai-video', label: 'AI Video Clip' },
                    ] as Array<{ id: MotionMode; label: string }>).map((mode) => (
                      <button
                        key={mode.id}
                        type="button"
                        disabled={mode.id === 'ai-video' && !scene.videoClipUrl}
                        onClick={() => updateScene(scene.id, { motionMode: mode.id })}
                        className={`rounded-md px-2.5 py-1 text-xs font-medium transition-colors disabled:opacity-40 cursor-pointer ${
                          scene.motionMode === mode.id
                            ? 'bg-white text-[#18181B] shadow-xs'
                            : 'text-[#57534E]'
                        }`}
                      >
                        {mode.label}
                      </button>
                    ))}
                  </div>

                  <button
                    type="button"
                    disabled={isSceneBusy || isRenderingVoice || anyBatchRunning}
                    onClick={() => renderVideoForScene(scene)}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-[#18181B] px-3 py-1.5 text-xs font-medium text-white hover:bg-[#D63A2A] disabled:opacity-40 whitespace-nowrap shrink-0 cursor-pointer"
                  >
                    <Film className="h-3.5 w-3.5" />
                    {voiceExceedsShotLimit
                      ? 'Auto-Split & Render'
                      : scene.videoClipUrl
                        ? `Re-render ${targetDurationSec}s Clip`
                        : `Render ${targetDurationSec}s Video`}
                  </button>
                </div>

                {(clipShorterThanVoice || clipScriptOutdated) && (
                  <p className="text-[11px] font-medium text-[#D63A2A]">
                    {clipShorterThanVoice
                      ? `AI clip (${scene.videoDurationSec}s) is shorter than voiceover (${scene.narrationDurationSec?.toFixed(1)}s) — re-render for ${targetDurationSec}s to prevent end-frame hold.`
                      : 'Voiceover script changed since this AI clip was rendered — re-render to match narration.'}
                  </p>
                )}

                {scene.keyframeError && (
                  <p className="text-xs text-[#D63A2A]">{scene.keyframeError}</p>
                )}
                {scene.videoError && <p className="text-xs text-[#D63A2A]">{scene.videoError}</p>}
              </div>

              {/* Right 7 cols: Motion Prompt + Narration TTS */}
              <div className="lg:col-span-7 flex flex-col justify-between space-y-4">
                <div className="space-y-3">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2 min-w-0">
                      <span className="font-mono text-xs text-[#D63A2A] tabular-nums">
                        {String(scene.index).padStart(2, '0')}
                      </span>
                      <h3 className="font-display text-lg font-semibold text-[#18181B] truncate">
                        {scene.title}
                      </h3>
                    </div>
                    <span className="font-mono text-xs text-[#57534E] tabular-nums shrink-0">
                      {scene.narrationDurationSec
                        ? `${scene.narrationDurationSec.toFixed(1)}s voice`
                        : `${scene.durationSec}s target`}
                      {scene.videoDurationSec
                        ? ` · ${scene.videoDurationSec}s AI clip`
                        : ` · ${targetDurationSec}s shot`}
                    </span>
                  </div>

                  {voiceExceedsShotLimit && !isSceneBusy && (
                    <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-[#E4E1DA] bg-[#FAFAF8] px-3 py-2 text-xs text-[#18181B]">
                      <span>
                        Voiceover ({scene.narrationDurationSec?.toFixed(1)}s) is over 15s. Rendering will automatically split it into &le;15s beats and generate each illustration &amp; animation.
                      </span>
                      <button
                        type="button"
                        disabled={anyBatchRunning}
                        onClick={() => renderVideoForScene(scene)}
                        className="inline-flex items-center gap-1 rounded-md bg-[#18181B] px-2.5 py-1 text-[11px] font-medium text-white hover:bg-[#D63A2A] transition-colors whitespace-nowrap shrink-0 cursor-pointer"
                      >
                        <Scissors className="h-3 w-3" />
                        Auto-Split, Illustrate &amp; Animate
                      </button>
                    </div>
                  )}

                  <div className="space-y-1">
                    <div className="flex items-center justify-between gap-2">
                      <label className="block text-[11px] font-medium text-[#57534E]">
                        Voiceover & Caption Script ({project.language === 'zh' ? 'Mandarin Chinese' : 'English'})
                      </label>
                      {scene.narrationAudio &&
                        scene.recordedNarrationText !== undefined &&
                        scene.recordedNarrationText !== scene.narrationText && (
                          <span className="text-[11px] font-medium text-[#D63A2A]">
                            Script edited — re-record voice to match
                          </span>
                        )}
                    </div>
                    <textarea
                      rows={2}
                      value={scene.narrationText}
                      onChange={(e) => updateScene(scene.id, { narrationText: e.target.value })}
                      className="w-full rounded-lg border border-[#E4E1DA] bg-[#FAFAF8] px-3 py-2 text-sm text-[#18181B] focus:border-[#18181B] focus:bg-white focus:outline-none"
                    />
                  </div>

                  <div className="space-y-1">
                    <label className="block text-[11px] font-medium text-[#57534E]">
                      Cutout Motion Prompt (silent visual animation — voiceover plays from the audio bar below)
                    </label>
                    <input
                      type="text"
                      value={scene.motionPrompt}
                      onChange={(e) => updateScene(scene.id, { motionPrompt: e.target.value })}
                      className="w-full rounded-lg border border-[#E4E1DA] bg-[#FAFAF8] px-3 py-2 text-xs text-[#18181B] focus:border-[#18181B] focus:bg-white focus:outline-none"
                    />
                  </div>
                </div>

                {/* Audio track controls */}
                <div className="flex flex-wrap items-center justify-between gap-3 pt-3 border-t border-[#E4E1DA]">
                  <div className="flex-1 min-w-[200px]">
                    {scene.narrationAudio ? (
                      <audio
                        key={`${scene.id}-${scene.narrationAudio.length}-${scene.narrationAudio.slice(-24)}`}
                        controls
                        src={scene.narrationAudio}
                        className="h-9 w-full"
                      />
                    ) : (
                      <span className="text-xs text-[#57534E]">
                        Record voiceover first (or Auto mode will record it before rendering video).
                      </span>
                    )}
                  </div>

                  <button
                    type="button"
                    disabled={isRenderingVoice || isSceneBusy || !scene.narrationText.trim() || anyBatchRunning}
                    onClick={() => generateVoiceForScene(scene)}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-[#E4E1DA] bg-white px-3.5 py-2 text-xs font-medium text-[#18181B] hover:bg-[#F2F0EB] disabled:opacity-40 whitespace-nowrap shrink-0 cursor-pointer"
                  >
                    {isRenderingVoice ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin text-[#D63A2A]" />
                    ) : (
                      <Mic className="h-3.5 w-3.5" />
                    )}
                    {scene.narrationAudio ? 'Re-record Voice' : 'Generate Voiceover'}
                  </button>
                </div>

                {scene.narrationError && (
                  <p className="text-xs text-[#D63A2A]">{scene.narrationError}</p>
                )}
              </div>
            </article>
          );
        })}
      </section>
    </div>
  );
}
