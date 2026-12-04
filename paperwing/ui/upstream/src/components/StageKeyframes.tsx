import {
  ArrowRight,
  Check,
  Expand,
  Image as ImageIcon,
  Loader2,
  RefreshCw,
  Square,
  Users,
  X,
} from 'lucide-react';
import { useRef, useState } from 'react';
import type {
  CharacterProfile,
  ImageQualityTier,
  ReferenceMode,
  StoryProject,
  StoryScene,
} from '../types/studio';
import { requestSceneKeyframe, requestStyleSheet } from '../utils/apiClient';

interface StageKeyframesProps {
  project: StoryProject;
  onUpdateProject: (updater: (prev: StoryProject) => StoryProject) => void;
  onGoToStory: () => void;
  onGoToStyle: () => void;
  onNextStage: () => void;
}

export function StageKeyframes({
  project,
  onUpdateProject,
  onGoToStory,
  onGoToStyle,
  onNextStage,
}: StageKeyframesProps) {
  const [isBatchRunning, setIsBatchRunning] = useState(false);
  const [batchNote, setBatchNote] = useState<string | null>(null);
  const [lightboxScene, setLightboxScene] = useState<StoryScene | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const characters = project.characters ?? [];
  const hasCast = characters.length > 0;
  const readyCastSheets = characters.filter((c) => Boolean(c.referenceSheetImage));

  const readyCount = project.scenes.filter((s) => Boolean(s.keyframeImage)).length;
  const voicesReady = project.scenes.filter((s) => Boolean(s.narrationAudio)).length;
  // Never fall back to a pre-grounded pilot cover image once Search Grounding has rewritten the Character Bible
  const canUsePilotCoverFallback = Boolean(
    project.isPilot && !project.groundingTrace && project.coverImage
  );
  const effectiveLegacyReference =
    project.referenceSheetImage || (canUsePilotCoverFallback ? project.coverImage : undefined);

  const updateScene = (sceneId: string, patch: Partial<StoryScene>) => {
    onUpdateProject((prev) => ({
      ...prev,
      scenes: prev.scenes.map((s) => (s.id === sceneId ? { ...s, ...patch } : s)),
      updatedAt: Date.now(),
    }));
  };

  const updateCharacterSheet = (charId: string, patch: Partial<CharacterProfile>) => {
    onUpdateProject((prev) => {
      const nextChars = (prev.characters ?? []).map((c) =>
        c.id === charId ? { ...c, ...patch } : c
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
  };

  const toggleSceneCharacter = (scene: StoryScene, charId: string) => {
    const current = Array.isArray(scene.characterIds) ? scene.characterIds : [];
    const nextIds = current.includes(charId)
      ? current.filter((id) => id !== charId)
      : [...current, charId];
    updateScene(scene.id, {
      characterIds: nextIds,
      referenceMode: nextIds.length > 0 ? 'full' : 'style-only',
    });
  };

  const clearSceneCharacters = (scene: StoryScene) => {
    updateScene(scene.id, {
      characterIds: [],
      referenceMode: 'style-only',
    });
  };

  /**
   * Ensure dedicated Stage 2 reference sheets exist for the requested character IDs.
   * Returns a Map of charId -> generated or existing sheet imageDataUrl.
   */
  const ensureCastSheets = async (
    neededCharIds: string[],
    signal?: AbortSignal,
    existingSheetCache?: Map<string, string>
  ): Promise<Map<string, string>> => {
    const sheetMap = new Map<string, string>(existingSheetCache);
    for (const c of characters) {
      if (c.referenceSheetImage && !sheetMap.has(c.id)) {
        sheetMap.set(c.id, c.referenceSheetImage);
      }
    }

    let craftAnchor: string | undefined =
      Array.from(sheetMap.values())[0] ??
      characters.find((c) => Boolean(c.referenceSheetImage))?.referenceSheetImage;

    const uniqueNeeded = Array.from(new Set(neededCharIds));
    for (const charId of uniqueNeeded) {
      if (signal?.aborted) break;
      if (sheetMap.has(charId)) continue;
      const char = characters.find((c) => c.id === charId);
      if (!char) continue;

      setBatchNote(`Locking Stage 2 reference sheet for ${char.name}...`);
      updateCharacterSheet(char.id, {
        referenceSheetStatus: 'generating',
        referenceSheetError: undefined,
      });

      try {
        const res = await requestStyleSheet(
          {
            title: project.title,
            styleProfile: project.styleProfile,
            imageQuality: project.imageQuality,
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
        if (signal?.aborted) break;
        sheetMap.set(char.id, res.imageDataUrl);
        if (!craftAnchor) craftAnchor = res.imageDataUrl;
        updateCharacterSheet(char.id, {
          referenceSheetImage: res.imageDataUrl,
          referenceSheetStatus: 'ready',
          referenceSheetError: undefined,
        });
      } catch (err) {
        if (signal?.aborted) break;
        updateCharacterSheet(char.id, {
          referenceSheetStatus: 'error',
          referenceSheetError:
            err instanceof Error ? err.message : `Failed to generate sheet for ${char.name}.`,
        });
      }
    }
    return sheetMap;
  };

  /**
   * In cast mode: find the most recent earlier scene sharing at least one tagged character ID
   * (skipping intervening cutaways, scenery scenes, or scenes with completely different characters).
   */
  const findPreviousSharedCastKeyframe = (
    sceneId: string,
    taggedIds: string[],
    generatedKeyframesBySceneId?: Map<string, string>
  ): string | undefined => {
    if (taggedIds.length === 0) return undefined;
    const idx = project.scenes.findIndex((s) => s.id === sceneId);
    if (idx <= 0) return undefined;
    const targetSet = new Set(taggedIds);

    for (let i = idx - 1; i >= 0; i--) {
      const candidate = project.scenes[i];
      const candidateImg = generatedKeyframesBySceneId?.get(candidate.id) ?? candidate.keyframeImage;
      if (!candidateImg) continue;
      const candidateIds = Array.isArray(candidate.characterIds) ? candidate.characterIds : [];
      if (candidateIds.some((id) => targetSet.has(id))) {
        return candidateImg;
      }
    }
    return undefined;
  };

  /** Legacy fallback lookup for projects without structured characters[] */
  const findPreviousLegacyMatchingKeyframe = (
    sceneId: string,
    targetMode: ReferenceMode
  ): string | undefined => {
    const idx = project.scenes.findIndex((s) => s.id === sceneId);
    if (idx <= 0) return undefined;

    if (targetMode === 'style-only') {
      const immediatePrev = project.scenes[idx - 1];
      if (
        immediatePrev?.keyframeImage &&
        (immediatePrev.referenceMode === 'style-only' ||
          immediatePrev.lastResolvedReferenceMode === 'style-only')
      ) {
        return immediatePrev.keyframeImage;
      }
      return undefined;
    }

    for (let i = idx - 1; i >= 0; i--) {
      const prevScene = project.scenes[i];
      if (
        prevScene.keyframeImage &&
        prevScene.referenceMode !== 'style-only' &&
        prevScene.lastResolvedReferenceMode !== 'style-only'
      ) {
        return prevScene.keyframeImage;
      }
    }
    return undefined;
  };

  const generateSingleKeyframe = async (
    scene: StoryScene,
    signal?: AbortSignal,
    overrides?: {
      castSheetMap?: Map<string, string>;
      generatedKeyframesBySceneId?: Map<string, string>;
      referenceSheetImage?: string;
      previousKeyframeImage?: string;
    }
  ): Promise<{ imageDataUrl: string; resolvedReferenceMode: 'full' | 'style-only' } | null> => {
    updateScene(scene.id, { keyframeStatus: 'generating', keyframeError: undefined });

    try {
      if (hasCast) {
        const taggedIds = Array.isArray(scene.characterIds) ? scene.characterIds : [];
        let sheetMap = overrides?.castSheetMap;
        if (!sheetMap && taggedIds.length > 0) {
          sheetMap = await ensureCastSheets(taggedIds, signal);
          setBatchNote(null);
          if (signal?.aborted) {
            updateScene(scene.id, { keyframeStatus: scene.keyframeImage ? 'ready' : 'idle' });
            return null;
          }
        }

        const characterReferences = taggedIds
          .map((id) => characters.find((c) => c.id === id))
          .filter((c): c is CharacterProfile => Boolean(c))
          .map((c) => ({
            id: c.id,
            name: c.name,
            description: c.description,
            image: sheetMap?.get(c.id) ?? c.referenceSheetImage,
          }));

        const prevKf =
          overrides?.previousKeyframeImage !== undefined
            ? overrides.previousKeyframeImage
            : findPreviousSharedCastKeyframe(
                scene.id,
                taggedIds,
                overrides?.generatedKeyframesBySceneId
              );

        const result = await requestSceneKeyframe(
          {
            storyTitle: project.title,
            sceneTitle: scene.title,
            visualPrompt: scene.visualPrompt,
            backgroundTone: scene.backgroundTone,
            styleProfile: project.styleProfile,
            imageQuality: project.imageQuality,
            useCastMode: true,
            characterReferences,
            previousKeyframeImage: prevKf,
            referenceMode: taggedIds.length > 0 ? 'full' : 'style-only',
          },
          signal
        );

        updateScene(scene.id, {
          keyframeImage: result.imageDataUrl,
          lastResolvedReferenceMode: result.resolvedReferenceMode,
          keyframeStatus: 'ready',
          keyframeError: undefined,
        });
        return {
          imageDataUrl: result.imageDataUrl,
          resolvedReferenceMode: result.resolvedReferenceMode,
        };
      }

      // Legacy single-sheet fallback
      const activeReferenceMode: ReferenceMode =
        scene.referenceMode === 'style-only' || scene.referenceMode === 'full'
          ? scene.referenceMode
          : 'auto';
      const refImage = overrides?.referenceSheetImage ?? effectiveLegacyReference;
      const prevKf =
        overrides?.previousKeyframeImage !== undefined
          ? overrides.previousKeyframeImage
          : findPreviousLegacyMatchingKeyframe(scene.id, activeReferenceMode);

      const result = await requestSceneKeyframe(
        {
          storyTitle: project.title,
          sceneTitle: scene.title,
          visualPrompt: scene.visualPrompt,
          backgroundTone: scene.backgroundTone,
          styleProfile: project.styleProfile,
          imageQuality: project.imageQuality,
          referenceSheetImage: activeReferenceMode === 'style-only' ? undefined : refImage,
          previousKeyframeImage: prevKf,
          referenceMode: activeReferenceMode,
        },
        signal
      );

      updateScene(scene.id, {
        keyframeImage: result.imageDataUrl,
        lastResolvedReferenceMode: result.resolvedReferenceMode,
        keyframeStatus: 'ready',
        keyframeError: undefined,
      });
      return {
        imageDataUrl: result.imageDataUrl,
        resolvedReferenceMode: result.resolvedReferenceMode,
      };
    } catch (err) {
      if (signal?.aborted) {
        updateScene(scene.id, { keyframeStatus: scene.keyframeImage ? 'ready' : 'idle' });
        return null;
      }
      const msg = err instanceof Error ? err.message : 'Failed to illustrate scene.';
      updateScene(scene.id, { keyframeStatus: 'error', keyframeError: msg });
      return null;
    }
  };

  const handleBatchGenerate = async (onlyMissing: boolean) => {
    const targets = onlyMissing
      ? project.scenes.filter((s) => !s.keyframeImage)
      : project.scenes;
    if (targets.length === 0) return;

    const controller = new AbortController();
    abortRef.current = controller;
    setIsBatchRunning(true);

    try {
      if (hasCast) {
        // 1. Auto-generate any missing Stage 2 cast sheets required by the target scenes
        const neededIds = targets.flatMap((s) => (Array.isArray(s.characterIds) ? s.characterIds : []));
        const castSheetMap = await ensureCastSheets(neededIds, controller.signal);
        setBatchNote(null);
        if (controller.signal.aborted) return;

        // 2. Generate scenes sequentially while tracking each rendered keyframe for shared-cast lookup
        const generatedKeyframesBySceneId = new Map<string, string>();
        for (const s of project.scenes) {
          if (s.keyframeImage && onlyMissing) {
            generatedKeyframesBySceneId.set(s.id, s.keyframeImage);
          }
        }

        for (const scene of project.scenes) {
          if (controller.signal.aborted) break;
          const shouldGenerate = !onlyMissing || !scene.keyframeImage;
          if (!shouldGenerate) continue;

          const res = await generateSingleKeyframe(scene, controller.signal, {
            castSheetMap,
            generatedKeyframesBySceneId,
          });
          if (res) {
            generatedKeyframesBySceneId.set(scene.id, res.imageDataUrl);
          }
        }
        return;
      }

      // Legacy single-sheet batch flow
      let activeRefSheet = effectiveLegacyReference;
      if (!activeRefSheet) {
        setBatchNote('Locking Stage 2 Character Reference Sheet before drawing scenes...');
        onUpdateProject((prev) => ({
          ...prev,
          referenceSheetStatus: 'generating',
          referenceSheetError: undefined,
        }));
        try {
          const sheetResult = await requestStyleSheet(
            {
              title: project.title,
              styleProfile: project.styleProfile,
              imageQuality: project.imageQuality,
            },
            controller.signal
          );
          if (controller.signal.aborted) return;
          activeRefSheet = sheetResult.imageDataUrl;
          onUpdateProject((prev) => ({
            ...prev,
            referenceSheetImage: sheetResult.imageDataUrl,
            referenceSheetStatus: 'ready',
            referenceSheetError: undefined,
            updatedAt: Date.now(),
          }));
        } catch (err) {
          if (controller.signal.aborted) return;
          onUpdateProject((prev) => ({
            ...prev,
            referenceSheetStatus: 'error',
            referenceSheetError:
              err instanceof Error ? err.message : 'Failed to generate reference sheet.',
          }));
        } finally {
          setBatchNote(null);
        }
      }

      let lastFullKeyframe: string | undefined;
      let lastContiguousStyleOnlyKeyframe: string | undefined;

      for (const scene of project.scenes) {
        if (controller.signal.aborted) break;
        const sceneMode: ReferenceMode =
          scene.referenceMode === 'style-only' || scene.referenceMode === 'full'
            ? scene.referenceMode
            : 'auto';
        const shouldGenerate = !onlyMissing || !scene.keyframeImage;

        if (!shouldGenerate) {
          if (scene.keyframeImage) {
            const isSceneStyleOnly =
              sceneMode === 'style-only' || scene.lastResolvedReferenceMode === 'style-only';
            if (isSceneStyleOnly) {
              lastContiguousStyleOnlyKeyframe = scene.keyframeImage;
            } else {
              lastFullKeyframe = scene.keyframeImage;
              lastContiguousStyleOnlyKeyframe = undefined;
            }
          }
          continue;
        }

        const prevKfForScene =
          sceneMode === 'style-only' ? lastContiguousStyleOnlyKeyframe : lastFullKeyframe;

        const res = await generateSingleKeyframe(scene, controller.signal, {
          referenceSheetImage: activeRefSheet,
          previousKeyframeImage: prevKfForScene,
        });
        if (res) {
          if (res.resolvedReferenceMode === 'style-only') {
            lastContiguousStyleOnlyKeyframe = res.imageDataUrl;
          } else {
            lastFullKeyframe = res.imageDataUrl;
            lastContiguousStyleOnlyKeyframe = undefined;
          }
        }
      }
    } finally {
      setBatchNote(null);
      setIsBatchRunning(false);
      abortRef.current = null;
    }
  };

  const handleCancelBatch = () => {
    abortRef.current?.abort();
  };

  return (
    <div className="space-y-8">
      <div className="flex flex-col gap-4 border-b border-[#E4E1DA] pb-6 sm:flex-row sm:items-end sm:justify-between">
        <div className="space-y-1">
          <p className="font-mono text-xs text-[#57534E] tabular-nums">
            Stage 03 · {readyCount}/{project.scenes.length} plates illustrated · {voicesReady}/
            {project.scenes.length} voiceovers locked
          </p>
          <h1 className="font-display text-3xl font-semibold tracking-tight text-[#18181B]">
            Scene Collage Keyframes
          </h1>
          <p className="text-sm text-[#57534E]">
            Generate consistent 16:9 Eric Carle tissue-paper illustrations for each locked &le;15s story beat.
            {voicesReady < project.scenes.length && (
              <>
                {' '}
                <button
                  type="button"
                  onClick={onGoToStory}
                  className="underline text-[#18181B] hover:text-[#D63A2A] cursor-pointer"
                >
                  Record remaining voiceovers in Stage 1 first
                </button>{' '}
                to lock beat lengths before illustrating.
              </>
            )}
          </p>
        </div>

        <button
          type="button"
          onClick={onNextStage}
          className="inline-flex items-center gap-2 rounded-lg border border-[#E4E1DA] bg-white px-4 py-2 text-sm font-medium text-[#18181B] hover:bg-[#F2F0EB] whitespace-nowrap shrink-0 cursor-pointer"
        >
          Next: AI Animation
          <ArrowRight className="h-4 w-4" />
        </button>
      </div>

      {/* Continuity Bar & Batch Actions */}
      <section className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-[#E4E1DA] bg-white px-5 py-4">
        <div className="flex items-center gap-4 min-w-0">
          {hasCast ? (
            <div className="flex items-center -space-x-2 shrink-0">
              {characters.slice(0, 3).map((char) =>
                char.referenceSheetImage ? (
                  <img
                    key={char.id}
                    src={char.referenceSheetImage}
                    alt={`${char.name} sheet`}
                    title={char.name}
                    referrerPolicy="no-referrer"
                    className="h-12 w-20 rounded-md border-2 border-white shadow-xs object-cover"
                  />
                ) : (
                  <div
                    key={char.id}
                    title={`${char.name} (sheet pending)`}
                    className="flex h-12 w-20 items-center justify-center rounded-md border border-dashed border-[#E4E1DA] bg-[#FAFAF8] text-[#57534E]"
                  >
                    <Users className="h-4 w-4" />
                  </div>
                )
              )}
            </div>
          ) : effectiveLegacyReference ? (
            <img
              src={effectiveLegacyReference}
              alt="Active collage style anchor"
              referrerPolicy="no-referrer"
              className="h-12 w-20 rounded-md border border-[#E4E1DA] object-cover shrink-0"
            />
          ) : (
            <div className="flex h-12 w-20 items-center justify-center rounded-md border border-dashed border-[#E4E1DA] bg-[#FAFAF8] text-[#57534E] shrink-0">
              <ImageIcon className="h-4 w-4" />
            </div>
          )}

          <div className="space-y-0.5 min-w-0">
            <p className="text-sm font-medium text-[#18181B]">
              {batchNote
                ? batchNote
                : hasCast
                  ? `Per-Character Cast Lock (${readyCastSheets.length}/${characters.length} sheets ready)`
                  : project.referenceSheetImage
                    ? 'Anchored to Stage 2 Character Sheet + Previous Scene Continuity'
                    : canUsePilotCoverFallback
                      ? 'Anchored to Pilot Collage Reference Artwork'
                      : 'Character Sheet Will Auto-Generate Before Drawing'}
            </p>
            <p className="text-xs text-[#57534E]">
              {hasCast ? (
                <>
                  Each scene automatically attaches only its tagged character sheet(s) plus the most recent scene sharing that character.{' '}
                  <button
                    type="button"
                    onClick={onGoToStyle}
                    className="underline hover:text-[#18181B] cursor-pointer"
                  >
                    Edit cast sheets in Stage 2
                  </button>
                  .
                </>
              ) : (
                <>
                  For multi-character or transformation stories,{' '}
                  <button
                    type="button"
                    onClick={onGoToStyle}
                    className="underline text-[#18181B] hover:text-[#D63A2A] cursor-pointer"
                  >
                    detect per-character cast sheets in Stage 2
                  </button>{' '}
                  so each character gets their own locked reference sheet.
                </>
              )}
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <div className="inline-flex rounded-lg bg-[#F2F0EB] p-1">
            {([
              { id: 'standard', label: 'Flash Lite' },
              { id: 'high', label: 'Nano Banana 2.1' },
            ] as Array<{ id: ImageQualityTier; label: string }>).map((tier) => (
              <button
                key={tier.id}
                type="button"
                onClick={() =>
                  onUpdateProject((prev) => ({
                    ...prev,
                    imageQuality: tier.id,
                    updatedAt: Date.now(),
                  }))
                }
                className={`rounded-md px-2.5 py-1 text-xs font-medium transition-colors cursor-pointer ${
                  project.imageQuality === tier.id
                    ? 'bg-white text-[#18181B] shadow-xs'
                    : 'text-[#57534E]'
                }`}
              >
                {tier.label}
              </button>
            ))}
          </div>

          {isBatchRunning ? (
            <button
              type="button"
              onClick={handleCancelBatch}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[#D63A2A] bg-white px-4 py-2 text-xs font-medium text-[#D63A2A] hover:bg-[#D63A2A]/5 whitespace-nowrap shrink-0 cursor-pointer"
            >
              <Square className="h-3.5 w-3.5" />
              Stop Batch
            </button>
          ) : (
            <>
              {readyCount < project.scenes.length && (
                <button
                  type="button"
                  onClick={() => handleBatchGenerate(true)}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-[#D63A2A] px-4 py-2 text-xs font-medium text-white hover:bg-[#B92E20] whitespace-nowrap shrink-0 cursor-pointer"
                >
                  Generate Missing ({project.scenes.length - readyCount})
                </button>
              )}
              <button
                type="button"
                onClick={() => handleBatchGenerate(false)}
                className="inline-flex items-center gap-1.5 rounded-lg border border-[#E4E1DA] bg-white px-3.5 py-2 text-xs font-medium text-[#18181B] hover:bg-[#F2F0EB] whitespace-nowrap shrink-0 cursor-pointer"
              >
                <RefreshCw className="h-3.5 w-3.5" />
                Regenerate All
              </button>
            </>
          )}
        </div>
      </section>

      {/* Scene Keyframe Cards */}
      <section className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {project.scenes.map((scene) => {
          const isWorking = scene.keyframeStatus === 'generating';
          const sceneCharIds = Array.isArray(scene.characterIds) ? scene.characterIds : [];
          const taggedCharacters = sceneCharIds
            .map((id) => characters.find((c) => c.id === id))
            .filter((c): c is CharacterProfile => Boolean(c));

          return (
            <article
              key={scene.id}
              className="overflow-hidden rounded-2xl border border-[#E4E1DA] bg-white flex flex-col"
            >
              {/* 16:9 Artwork Frame */}
              <div className="relative aspect-video w-full border-b border-[#E4E1DA] paper-matte flex items-center justify-center overflow-hidden">
                {scene.keyframeImage ? (
                  <>
                    <img
                      src={scene.keyframeImage}
                      alt={`Scene ${scene.index}: ${scene.title}`}
                      referrerPolicy="no-referrer"
                      className="h-full w-full object-cover"
                    />
                    <button
                      type="button"
                      onClick={() => setLightboxScene(scene)}
                      className="absolute right-3 top-3 rounded-lg bg-black/60 p-2 text-white transition-opacity hover:bg-black/80 cursor-pointer"
                      aria-label={`Inspect scene ${scene.index} fullscreen`}
                    >
                      <Expand className="h-4 w-4" />
                    </button>
                  </>
                ) : (
                  <div className="px-8 text-center space-y-1.5">
                    <p className="font-mono text-xs text-[#57534E] tabular-nums">
                      Plate {String(scene.index).padStart(2, '0')} · 16:9
                    </p>
                    <p className="font-display text-lg font-medium text-[#18181B]">
                      {scene.title}
                    </p>
                    <p className="text-xs text-[#57534E]">
                      Ready to paint tissue-paper collage illustration
                    </p>
                  </div>
                )}

                {isWorking && (
                  <div className="absolute inset-0 flex flex-col items-center justify-center gap-2.5 bg-white/85 backdrop-blur-xs">
                    <Loader2 className="h-6 w-6 animate-spin text-[#D63A2A]" />
                    <p className="text-xs font-medium text-[#18181B]">
                      Cutting and layering painted tissue paper...
                    </p>
                  </div>
                )}
              </div>

              {/* Card Body */}
              <div className="flex flex-1 flex-col justify-between p-5 space-y-4">
                <div className="space-y-3">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2 min-w-0">
                      <span className="font-mono text-xs text-[#D63A2A] tabular-nums">
                        {String(scene.index).padStart(2, '0')}
                      </span>
                      <h3 className="font-display text-base font-semibold text-[#18181B] truncate">
                        {scene.title}
                      </h3>
                    </div>

                    {scene.keyframeImage && !isWorking && (
                      <span className="inline-flex items-center gap-1 text-xs font-medium text-[#2B7A4B] shrink-0">
                        <Check className="h-3.5 w-3.5" />
                        Ready
                      </span>
                    )}
                  </div>

                  <p className="text-xs text-[#57534E] line-clamp-2">{scene.narrationText}</p>

                  <div className="space-y-1">
                    <label className="block text-[11px] font-medium text-[#57534E]">
                      Collage Visual Prompt
                    </label>
                    <textarea
                      rows={3}
                      value={scene.visualPrompt}
                      onChange={(e) => updateScene(scene.id, { visualPrompt: e.target.value })}
                      className="w-full rounded-lg border border-[#E4E1DA] bg-[#FAFAF8] px-3 py-2 text-xs leading-relaxed text-[#18181B] focus:border-[#18181B] focus:bg-white focus:outline-none"
                    />
                  </div>

                  {hasCast ? (
                    <div className="space-y-1.5">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="text-[11px] font-medium text-[#57534E]">
                          Scene Cast Reference Sheets
                        </span>
                        <div className="flex flex-wrap items-center gap-1.5">
                          {characters.map((char) => {
                            const selected = sceneCharIds.includes(char.id);
                            return (
                              <button
                                key={char.id}
                                type="button"
                                disabled={isWorking || isBatchRunning}
                                onClick={() => toggleSceneCharacter(scene, char.id)}
                                className={`inline-flex items-center gap-1 rounded-md border px-2.5 py-1 text-[11px] font-medium transition-colors whitespace-nowrap shrink-0 cursor-pointer disabled:opacity-50 ${
                                  selected
                                    ? 'border-[#18181B] bg-[#18181B] text-white'
                                    : 'border-[#E4E1DA] bg-[#FAFAF8] text-[#57534E] hover:border-[#18181B]/40 hover:text-[#18181B]'
                                }`}
                              >
                                {selected && <Check className="h-3 w-3" />}
                                {char.name}
                              </button>
                            );
                          })}
                          <button
                            type="button"
                            disabled={isWorking || isBatchRunning}
                            onClick={() => clearSceneCharacters(scene)}
                            className={`rounded-md border px-2.5 py-1 text-[11px] font-medium transition-colors whitespace-nowrap shrink-0 cursor-pointer disabled:opacity-50 ${
                              sceneCharIds.length === 0
                                ? 'border-[#18181B] bg-white text-[#18181B]'
                                : 'border-[#E4E1DA] bg-[#FAFAF8] text-[#57534E] hover:text-[#18181B]'
                            }`}
                          >
                            Scenery Only
                          </button>
                        </div>
                      </div>
                      <p className="text-[11px] text-[#57534E]">
                        {taggedCharacters.length > 0
                          ? `Locks onto ${taggedCharacters.map((c) => c.name).join(' & ')} Stage 2 sheet${
                              taggedCharacters.length > 1 ? 's' : ''
                            } (omits untagged cast).`
                          : 'Scenery only — uses paper texture & palette without attaching any character sheets.'}
                      </p>
                    </div>
                  ) : (
                    <div className="space-y-1.5">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="text-[11px] font-medium text-[#57534E]">
                          Reference Mode
                        </span>
                        <div className="inline-flex rounded-lg bg-[#F2F0EB] p-0.5">
                          {(
                            [
                              { id: 'auto', label: 'Auto' },
                              { id: 'full', label: 'Style & Characters' },
                              { id: 'style-only', label: 'Paper Texture Only' },
                            ] as Array<{ id: ReferenceMode; label: string }>
                          ).map((opt) => {
                            const currentMode: ReferenceMode =
                              scene.referenceMode === 'style-only' || scene.referenceMode === 'full'
                                ? scene.referenceMode
                                : 'auto';
                            return (
                              <button
                                key={opt.id}
                                type="button"
                                disabled={isWorking || isBatchRunning}
                                onClick={() => updateScene(scene.id, { referenceMode: opt.id })}
                                className={`rounded-md px-2.5 py-1 text-[11px] font-medium transition-colors whitespace-nowrap shrink-0 cursor-pointer disabled:opacity-50 ${
                                  currentMode === opt.id
                                    ? 'bg-white text-[#18181B] shadow-xs'
                                    : 'text-[#57534E] hover:text-[#18181B]'
                                }`}
                              >
                                {opt.label}
                              </button>
                            );
                          })}
                        </div>
                      </div>
                      <p className="text-[11px] text-[#57534E]">
                        {scene.referenceMode === 'style-only'
                          ? 'Omits the Stage 2 character sheet (chains previous style-only scene).'
                          : scene.referenceMode === 'full'
                            ? 'Locks onto the Stage 2 character sheet and previous character scene frame.'
                            : 'Automatically inspects this prompt against the reference sheet before drawing.'}
                      </p>
                    </div>
                  )}

                  {scene.keyframeError && (
                    <p className="text-xs text-[#D63A2A]">{scene.keyframeError}</p>
                  )}
                </div>

                <div className="flex items-center justify-between pt-2 border-t border-[#E4E1DA]">
                  <span className="font-mono text-[11px] text-[#57534E] tabular-nums">
                    {scene.backgroundTone === 'moonlit-indigo'
                      ? 'Moonlit Indigo'
                      : scene.backgroundTone === 'warm-dusk'
                        ? 'Warm Dusk'
                        : 'Archival Cream'}
                    {scene.narrationDurationSec
                      ? ` · ${scene.narrationDurationSec.toFixed(1)}s voice`
                      : ` · ${scene.durationSec}s target`}
                  </span>

                  <button
                    type="button"
                    disabled={isWorking || isBatchRunning}
                    onClick={() => generateSingleKeyframe(scene)}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-[#18181B] px-3.5 py-1.5 text-xs font-medium text-white transition-colors hover:bg-[#D63A2A] disabled:opacity-50 whitespace-nowrap shrink-0 cursor-pointer"
                  >
                    <RefreshCw className={`h-3.5 w-3.5 ${isWorking ? 'animate-spin' : ''}`} />
                    {scene.keyframeImage ? 'Regenerate Plate' : 'Generate Plate'}
                  </button>
                </div>
              </div>
            </article>
          );
        })}
      </section>

      {/* Fullscreen Lightbox */}
      {lightboxScene && lightboxScene.keyframeImage && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 p-6 backdrop-blur-xs"
          onClick={() => setLightboxScene(null)}
          role="dialog"
          aria-modal="true"
        >
          <div
            className="max-w-5xl w-full space-y-3"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between text-white">
              <div>
                <p className="font-mono text-xs text-white/70 tabular-nums">
                  Scene {String(lightboxScene.index).padStart(2, '0')}
                </p>
                <h3 className="font-display text-xl font-semibold">{lightboxScene.title}</h3>
              </div>
              <button
                type="button"
                onClick={() => setLightboxScene(null)}
                className="rounded-lg bg-white/10 p-2 text-white hover:bg-white/20 cursor-pointer"
                aria-label="Close preview"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="overflow-hidden rounded-xl border border-white/15 bg-white">
              <img
                src={lightboxScene.keyframeImage}
                alt={lightboxScene.title}
                referrerPolicy="no-referrer"
                className="w-full h-auto max-h-[78vh] object-contain"
              />
            </div>
            <p className="text-sm text-white/85">{lightboxScene.narrationText}</p>
          </div>
        </div>
      )}
    </div>
  );
}
