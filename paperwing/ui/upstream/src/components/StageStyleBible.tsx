import {
  ArrowRight,
  Download,
  Loader2,
  Plus,
  RefreshCw,
  Sparkles,
  Square,
  Trash2,
  Users,
} from 'lucide-react';
import { useRef, useState } from 'react';
import type {
  CharacterProfile,
  ImageQualityTier,
  StoryProject,
  StyleProfile,
} from '../types/studio';
import { requestExtractCast, requestStyleSheet } from '../utils/apiClient';

interface StageStyleBibleProps {
  project: StoryProject;
  onUpdateProject: (updater: (prev: StoryProject) => StoryProject) => void;
  onNextStage: () => void;
}

export function StageStyleBible({ project, onUpdateProject, onNextStage }: StageStyleBibleProps) {
  const [isExtractingCast, setIsExtractingCast] = useState(false);
  const [extractError, setExtractError] = useState<string | null>(null);
  const [isBatchGenerating, setIsBatchGenerating] = useState(false);
  const abortRef = useRef<AbortController | null>(null);

  const characters = project.characters ?? [];
  const hasCast = characters.length > 0;
  const readySheetsCount = characters.filter((c) => Boolean(c.referenceSheetImage)).length;
  const missingSheetsCount = characters.length - readySheetsCount;
  const isLegacyGenerating = project.referenceSheetStatus === 'generating';

  const updateStyle = (patch: Partial<StyleProfile>) => {
    onUpdateProject((prev) => ({
      ...prev,
      styleProfile: { ...prev.styleProfile, ...patch },
      updatedAt: Date.now(),
    }));
  };

  const updateSwatch = (index: number, field: 'name' | 'hex' | 'usage', value: string) => {
    const nextPalette = project.styleProfile.palette.map((item, i) =>
      i === index ? { ...item, [field]: value } : item
    );
    updateStyle({ palette: nextPalette });
  };

  const updateCharacter = (charId: string, patch: Partial<CharacterProfile>) => {
    onUpdateProject((prev) => {
      const nextChars = (prev.characters ?? []).map((c) =>
        c.id === charId ? { ...c, ...patch } : c
      );
      const primarySheet = nextChars.find((c) => c.referenceSheetImage)?.referenceSheetImage;
      return {
        ...prev,
        characters: nextChars,
        referenceSheetImage: primarySheet ?? prev.referenceSheetImage,
        referenceSheetStatus: primarySheet ? 'ready' : prev.referenceSheetStatus,
        updatedAt: Date.now(),
      };
    });
  };

  const handleAddCharacter = () => {
    const nextNum = characters.length + 1;
    const newChar: CharacterProfile = {
      id: `character-${Date.now()}-${nextNum}`,
      name: `Character ${nextNum}`,
      role: 'Supporting character or alternate form',
      description:
        'Describe exact species or apparent age, silhouette, facial features, colors and markings, attire, and signature props in flat hand-painted acrylic tissue-paper collage.',
      referenceSheetStatus: 'idle',
    };
    onUpdateProject((prev) => ({
      ...prev,
      characters: [...(prev.characters ?? []), newChar],
      updatedAt: Date.now(),
    }));
  };

  const handleRemoveCharacter = (charId: string) => {
    onUpdateProject((prev) => {
      const nextChars = (prev.characters ?? []).filter((c) => c.id !== charId);
      const nextScenes = prev.scenes.map((scene) => {
        if (!Array.isArray(scene.characterIds)) return scene;
        const filtered = scene.characterIds.filter((id) => id !== charId);
        return {
          ...scene,
          characterIds: filtered,
          referenceMode: filtered.length > 0 ? ('full' as const) : ('style-only' as const),
        };
      });
      return {
        ...prev,
        characters: nextChars,
        scenes: nextScenes,
        updatedAt: Date.now(),
      };
    });
  };

  const handleExtractCast = async () => {
    setExtractError(null);
    setIsExtractingCast(true);
    try {
      const result = await requestExtractCast({
        storyTitle: project.title,
        characterBible: project.styleProfile.characterBible,
        scenes: project.scenes.map((s) => ({
          id: s.id,
          title: s.title,
          narrationText: s.narrationText,
          visualPrompt: s.visualPrompt,
        })),
      });

      onUpdateProject((prev) => {
        const existingById = new Map((prev.characters ?? []).map((c) => [c.id, c]));
        const nextChars: CharacterProfile[] = result.characters.map((c) => {
          const prevChar = existingById.get(c.id);
          return {
            id: c.id,
            name: c.name,
            role: c.role,
            description: c.description,
            referenceSheetImage: prevChar?.referenceSheetImage,
            referenceSheetStatus: prevChar?.referenceSheetImage ? 'ready' : 'idle',
          };
        });

        const nextScenes = prev.scenes.map((scene) => {
          const tagged = result.sceneTags[scene.id];
          if (!Array.isArray(tagged)) return scene;
          return {
            ...scene,
            characterIds: tagged,
            referenceMode: tagged.length > 0 ? ('full' as const) : ('style-only' as const),
          };
        });

        return {
          ...prev,
          characters: nextChars,
          scenes: nextScenes,
          updatedAt: Date.now(),
        };
      });
    } catch (err) {
      setExtractError(err instanceof Error ? err.message : 'Failed to detect cast from storyboard.');
    } finally {
      setIsExtractingCast(false);
    }
  };

  const handleGenerateCharacterSheet = async (
    char: CharacterProfile,
    signal?: AbortSignal,
    styleAnchorOverride?: string
  ): Promise<string | null> => {
    updateCharacter(char.id, {
      referenceSheetStatus: 'generating',
      referenceSheetError: undefined,
    });

    // Use another already-generated cast sheet from this same story as a paper-craft-only anchor
    // so every character shares identical acrylic brushwork and cream paper tone.
    const styleAnchorImage =
      styleAnchorOverride ??
      characters.find((c) => c.id !== char.id && Boolean(c.referenceSheetImage))?.referenceSheetImage;

    try {
      const result = await requestStyleSheet(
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
          styleAnchorImage,
        },
        signal
      );

      updateCharacter(char.id, {
        referenceSheetImage: result.imageDataUrl,
        referenceSheetStatus: 'ready',
        referenceSheetError: undefined,
      });
      return result.imageDataUrl;
    } catch (err) {
      if (signal?.aborted) {
        updateCharacter(char.id, {
          referenceSheetStatus: char.referenceSheetImage ? 'ready' : 'idle',
        });
        return null;
      }
      const msg = err instanceof Error ? err.message : 'Failed to generate character sheet.';
      updateCharacter(char.id, {
        referenceSheetStatus: 'error',
        referenceSheetError: msg,
      });
      return null;
    }
  };

  const handleBatchGenerateCastSheets = async (onlyMissing: boolean) => {
    const targets = onlyMissing
      ? characters.filter((c) => !c.referenceSheetImage)
      : characters;
    if (targets.length === 0) return;

    const controller = new AbortController();
    abortRef.current = controller;
    setIsBatchGenerating(true);

    try {
      let craftAnchor = characters.find((c) => Boolean(c.referenceSheetImage))?.referenceSheetImage;
      for (const char of targets) {
        if (controller.signal.aborted) break;
        const generated = await handleGenerateCharacterSheet(
          char,
          controller.signal,
          craftAnchor && craftAnchor !== char.referenceSheetImage ? craftAnchor : undefined
        );
        if (generated && !craftAnchor) {
          craftAnchor = generated;
        }
      }
    } finally {
      setIsBatchGenerating(false);
      abortRef.current = null;
    }
  };

  const handleGenerateLegacyReferenceSheet = async () => {
    onUpdateProject((prev) => ({
      ...prev,
      referenceSheetStatus: 'generating',
      referenceSheetError: undefined,
    }));

    try {
      const result = await requestStyleSheet({
        title: project.title,
        styleProfile: project.styleProfile,
        imageQuality: project.imageQuality,
      });

      onUpdateProject((prev) => ({
        ...prev,
        referenceSheetImage: result.imageDataUrl,
        referenceSheetStatus: 'ready',
        referenceSheetError: undefined,
        updatedAt: Date.now(),
      }));
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Failed to generate reference sheet.';
      onUpdateProject((prev) => ({
        ...prev,
        referenceSheetStatus: 'error',
        referenceSheetError: msg,
      }));
    }
  };

  const getTaggedSceneIndexes = (charId: string): number[] =>
    project.scenes
      .filter((s) => Array.isArray(s.characterIds) && s.characterIds.includes(charId))
      .map((s) => s.index);

  return (
    <div className="space-y-8">
      <div className="flex flex-col gap-4 border-b border-[#E4E1DA] pb-6 sm:flex-row sm:items-end sm:justify-between">
        <div className="space-y-1">
          <p className="font-mono text-xs text-[#57534E] tabular-nums">
            Stage 02 · {hasCast ? `${readySheetsCount}/${characters.length} cast sheets locked` : 'Style Bible'}
          </p>
          <h1 className="font-display text-3xl font-semibold tracking-tight text-[#18181B]">
            Paper Collage Style &amp; Cast Sheets
          </h1>
          <p className="text-sm text-[#57534E]">
            Give every recurring character or transformation form its own Eric Carle tissue-paper reference sheet so Stage 3 locks exact identities across cutaways and scene gaps.
          </p>
        </div>

        <button
          type="button"
          onClick={onNextStage}
          className="inline-flex items-center gap-2 rounded-lg border border-[#E4E1DA] bg-white px-4 py-2 text-sm font-medium text-[#18181B] hover:bg-[#F2F0EB] whitespace-nowrap shrink-0 cursor-pointer"
        >
          Next: Scene Keyframes
          <ArrowRight className="h-4 w-4" />
        </button>
      </div>

      {/* Cast Reference Sheets Toolbar */}
      <section className="rounded-2xl border border-[#E4E1DA] bg-white p-5 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-4 border-b border-[#E4E1DA] pb-4">
          <div className="space-y-0.5">
            <div className="flex items-center gap-2">
              <Users className="h-4 w-4 text-[#D63A2A]" />
              <h2 className="font-display text-lg font-semibold text-[#18181B]">
                Character Cast Reference Sheets
              </h2>
            </div>
            <p className="text-xs text-[#57534E]">
              Each cast sheet locks one character’s face, age, hair ornaments, and outfit. Subsequent sheets inherit the same painted tissue-paper craft automatically.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <div className="inline-flex rounded-lg bg-[#F2F0EB] p-0.5">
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

            <button
              type="button"
              disabled={isExtractingCast || isBatchGenerating || project.scenes.length === 0}
              onClick={handleExtractCast}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[#E4E1DA] bg-white px-3 py-1.5 text-xs font-medium text-[#18181B] hover:bg-[#F2F0EB] disabled:opacity-50 whitespace-nowrap shrink-0 cursor-pointer"
            >
              {isExtractingCast ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin text-[#D63A2A]" />
              ) : (
                <Sparkles className="h-3.5 w-3.5 text-[#D63A2A]" />
              )}
              {isExtractingCast
                ? 'Detecting Cast...'
                : hasCast
                  ? 'Re-detect Cast & Tag Scenes'
                  : 'Detect Cast & Tag Scenes'}
            </button>

            <button
              type="button"
              disabled={isBatchGenerating}
              onClick={handleAddCharacter}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[#E4E1DA] bg-white px-3 py-1.5 text-xs font-medium text-[#18181B] hover:bg-[#F2F0EB] disabled:opacity-50 whitespace-nowrap shrink-0 cursor-pointer"
            >
              <Plus className="h-3.5 w-3.5" />
              Add Character
            </button>

            {hasCast &&
              (isBatchGenerating ? (
                <button
                  type="button"
                  onClick={() => abortRef.current?.abort()}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-[#D63A2A] bg-white px-3.5 py-1.5 text-xs font-medium text-[#D63A2A] cursor-pointer"
                >
                  <Square className="h-3.5 w-3.5" />
                  Stop
                </button>
              ) : (
                <button
                  type="button"
                  onClick={() => handleBatchGenerateCastSheets(missingSheetsCount > 0)}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-[#D63A2A] px-3.5 py-1.5 text-xs font-medium text-white hover:bg-[#B92E20] whitespace-nowrap shrink-0 cursor-pointer"
                >
                  <RefreshCw className="h-3.5 w-3.5" />
                  {missingSheetsCount > 0
                    ? `Generate Missing Sheets (${missingSheetsCount})`
                    : 'Regenerate All Sheets'}
                </button>
              ))}
          </div>
        </div>

        {extractError && (
          <div className="rounded-lg border border-[#D63A2A]/30 bg-[#D63A2A]/5 px-4 py-3 text-xs text-[#D63A2A]">
            {extractError}
          </div>
        )}

        {hasCast ? (
          <div
            className={`grid grid-cols-1 gap-6 ${
              characters.length > 1 ? 'lg:grid-cols-2' : 'lg:grid-cols-1'
            }`}
          >
            {characters.map((char) => {
              const isWorking = char.referenceSheetStatus === 'generating';
              const taggedScenes = getTaggedSceneIndexes(char.id);
              return (
                <article
                  key={char.id}
                  className="overflow-hidden rounded-xl border border-[#E4E1DA] bg-[#FAFAF8] flex flex-col"
                >
                  {/* 16:9 Character Sheet Plate */}
                  <div className="relative aspect-video w-full border-b border-[#E4E1DA] paper-matte flex items-center justify-center overflow-hidden">
                    {char.referenceSheetImage ? (
                      <img
                        src={char.referenceSheetImage}
                        alt={`${char.name} hand-painted tissue-paper character reference sheet`}
                        referrerPolicy="no-referrer"
                        className="h-full w-full object-cover"
                      />
                    ) : (
                      <div className="max-w-sm px-6 text-center space-y-1.5">
                        <p className="font-display text-lg font-medium text-[#18181B]">
                          {char.name}
                        </p>
                        <p className="text-xs text-[#57534E]">
                          Generate a dedicated 16:9 portrait, full-body cutout, and paper swatch plate strictly for this character.
                        </p>
                      </div>
                    )}

                    {isWorking && (
                      <div className="absolute inset-0 flex flex-col items-center justify-center gap-2.5 bg-white/85 backdrop-blur-xs">
                        <Loader2 className="h-6 w-6 animate-spin text-[#D63A2A]" />
                        <p className="text-xs font-medium text-[#18181B]">
                          Painting tissue-paper sheet for {char.name}...
                        </p>
                      </div>
                    )}
                  </div>

                  {/* Character Details & Actions */}
                  <div className="flex flex-1 flex-col justify-between p-4 space-y-3 bg-white">
                    <div className="space-y-3">
                      <div className="flex items-start justify-between gap-2">
                        <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 flex-1">
                          <div>
                            <label className="block text-[11px] font-medium text-[#57534E]">
                              Character Name
                            </label>
                            <input
                              type="text"
                              value={char.name}
                              onChange={(e) => updateCharacter(char.id, { name: e.target.value })}
                              className="mt-0.5 w-full rounded-md border border-[#E4E1DA] bg-[#FAFAF8] px-2.5 py-1 text-xs font-semibold text-[#18181B] focus:border-[#18181B] focus:bg-white focus:outline-none"
                            />
                          </div>
                          <div>
                            <label className="block text-[11px] font-medium text-[#57534E]">
                              Role / Form
                            </label>
                            <input
                              type="text"
                              value={char.role}
                              onChange={(e) => updateCharacter(char.id, { role: e.target.value })}
                              className="mt-0.5 w-full rounded-md border border-[#E4E1DA] bg-[#FAFAF8] px-2.5 py-1 text-xs text-[#18181B] focus:border-[#18181B] focus:bg-white focus:outline-none"
                            />
                          </div>
                        </div>

                        {characters.length > 1 && (
                          <button
                            type="button"
                            disabled={isWorking || isBatchGenerating}
                            onClick={() => handleRemoveCharacter(char.id)}
                            className="mt-4 p-1.5 text-[#57534E] hover:text-[#D63A2A] disabled:opacity-40 cursor-pointer"
                            aria-label={`Remove ${char.name}`}
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        )}
                      </div>

                      <div className="space-y-1">
                        <label className="block text-[11px] font-medium text-[#57534E]">
                          Cut-Paper Construction Spec (silhouette, colors, markings, attire, props)
                        </label>
                        <textarea
                          rows={3}
                          value={char.description}
                          onChange={(e) =>
                            updateCharacter(char.id, { description: e.target.value })
                          }
                          className="w-full rounded-lg border border-[#E4E1DA] bg-[#FAFAF8] px-3 py-2 text-xs leading-relaxed text-[#18181B] focus:border-[#18181B] focus:bg-white focus:outline-none"
                        />
                      </div>

                      {char.referenceSheetError && (
                        <p className="text-xs text-[#D63A2A]">{char.referenceSheetError}</p>
                      )}
                    </div>

                    <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[#E4E1DA] pt-3">
                      <span className="font-mono text-[11px] text-[#57534E] tabular-nums">
                        {taggedScenes.length > 0
                          ? `Tagged in Scene${taggedScenes.length > 1 ? 's' : ''} ${taggedScenes
                              .map((n) => String(n).padStart(2, '0'))
                              .join(', ')}`
                          : 'Not tagged in any scene yet'}
                      </span>

                      <div className="flex items-center gap-2">
                        {char.referenceSheetImage && (
                          <a
                            href={char.referenceSheetImage}
                            download={`${project.slug}-${char.id}-sheet.png`}
                            className="inline-flex items-center gap-1 rounded-lg border border-[#E4E1DA] bg-white px-2.5 py-1.5 text-xs font-medium text-[#18181B] hover:bg-[#F2F0EB]"
                          >
                            <Download className="h-3.5 w-3.5" />
                            Save
                          </a>
                        )}
                        <button
                          type="button"
                          disabled={isWorking || isBatchGenerating}
                          onClick={() => handleGenerateCharacterSheet(char)}
                          className="inline-flex items-center gap-1.5 rounded-lg bg-[#18181B] px-3 py-1.5 text-xs font-medium text-white hover:bg-[#D63A2A] disabled:opacity-50 whitespace-nowrap shrink-0 cursor-pointer"
                        >
                          <RefreshCw className={`h-3.5 w-3.5 ${isWorking ? 'animate-spin' : ''}`} />
                          {char.referenceSheetImage ? 'Regenerate Sheet' : 'Generate Sheet'}
                        </button>
                      </div>
                    </div>
                  </div>
                </article>
              );
            })}
          </div>
        ) : (
          /* Fallback for older saved projects predating per-character cast sheets */
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-12 items-center">
            <div className="lg:col-span-7 overflow-hidden rounded-xl border border-[#E4E1DA]">
              <div className="aspect-video w-full paper-matte flex items-center justify-center relative">
                {project.referenceSheetImage ? (
                  <img
                    src={project.referenceSheetImage}
                    alt={`${project.title} hand-painted tissue-paper character reference sheet`}
                    referrerPolicy="no-referrer"
                    className="h-full w-full object-cover"
                  />
                ) : (
                  <div className="max-w-md px-8 text-center space-y-2">
                    <p className="font-display text-lg font-medium text-[#18181B]">
                      No Cast Sheets Defined Yet
                    </p>
                    <p className="text-xs text-[#57534E]">
                      Click <strong>Detect Cast &amp; Tag Scenes</strong> above to split every recurring character or transformation form (e.g., separate cast members or pre- and post-transformation forms) into dedicated Stage 2 sheets without losing your recorded voiceovers.
                    </p>
                  </div>
                )}

                {isLegacyGenerating && (
                  <div className="absolute inset-0 flex flex-col items-center justify-center gap-3 bg-white/85 backdrop-blur-xs">
                    <Loader2 className="h-6 w-6 animate-spin text-[#D63A2A]" />
                    <p className="text-sm font-medium text-[#18181B]">
                      Painting tissue-paper character &amp; swatch sheet...
                    </p>
                  </div>
                )}
              </div>
            </div>

            <div className="lg:col-span-5 space-y-3">
              <p className="text-sm font-medium text-[#18181B]">
                Upgrade this saved story to Per-Character Reference Sheets
              </p>
              <p className="text-xs leading-relaxed text-[#57534E]">
                Extracting the cast gives each character their own dedicated reference sheet and tags every scene automatically so characters stay consistent even across cutaways and non-adjacent scenes.
              </p>
              <div className="flex flex-wrap items-center gap-2.5 pt-1">
                <button
                  type="button"
                  disabled={isExtractingCast || project.scenes.length === 0}
                  onClick={handleExtractCast}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-[#D63A2A] px-4 py-2 text-xs font-medium text-white hover:bg-[#B92E20] disabled:opacity-50 cursor-pointer"
                >
                  <Sparkles className="h-3.5 w-3.5" />
                  {isExtractingCast ? 'Detecting Cast...' : 'Detect Cast & Tag Scenes'}
                </button>
                <button
                  type="button"
                  disabled={isLegacyGenerating}
                  onClick={handleGenerateLegacyReferenceSheet}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-[#E4E1DA] bg-white px-3.5 py-2 text-xs font-medium text-[#18181B] hover:bg-[#F2F0EB] disabled:opacity-50 cursor-pointer"
                >
                  <RefreshCw className={`h-3.5 w-3.5 ${isLegacyGenerating ? 'animate-spin' : ''}`} />
                  {project.referenceSheetImage ? 'Regenerate Single Sheet' : 'Generate Single Sheet'}
                </button>
              </div>
              {project.referenceSheetError && (
                <p className="text-xs text-[#D63A2A]">{project.referenceSheetError}</p>
              )}
            </div>
          </div>
        )}
      </section>

      {/* Materiality & Art Direction Controls */}
      <section className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="lg:col-span-6 rounded-2xl border border-[#E4E1DA] bg-white p-6 space-y-5">
          <h2 className="font-display text-lg font-semibold text-[#18181B]">
            Eric Carle Collage Craft
          </h2>

          <div className="space-y-2">
            <span className="block text-xs font-medium text-[#57534E]">Painted Paper Texture</span>
            <div className="grid grid-cols-3 gap-1 rounded-lg bg-[#F2F0EB] p-1">
              {([
                { id: 'delicate', label: 'Delicate Wash' },
                { id: 'rich-acrylic', label: 'Rich Acrylic' },
                { id: 'heavy-impasto', label: 'Heavy Sponge' },
              ] as const).map((opt) => (
                <button
                  key={opt.id}
                  type="button"
                  onClick={() => updateStyle({ paperTexture: opt.id })}
                  className={`rounded-md py-1.5 text-xs font-medium transition-colors cursor-pointer ${
                    project.styleProfile.paperTexture === opt.id
                      ? 'bg-white text-[#18181B] shadow-xs'
                      : 'text-[#57534E]'
                  }`}
                >
                  {opt.label}
                </button>
              ))}
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <span className="block text-xs font-medium text-[#57534E]">Cutout Edge Style</span>
              <div className="grid grid-cols-2 gap-1 rounded-lg bg-[#F2F0EB] p-1">
                {([
                  { id: 'crisp-scissor', label: 'Scissor-Cut' },
                  { id: 'hand-torn-deckle', label: 'Hand-Torn' },
                ] as const).map((opt) => (
                  <button
                    key={opt.id}
                    type="button"
                    onClick={() => updateStyle({ edgeStyle: opt.id })}
                    className={`rounded-md py-1.5 text-xs font-medium transition-colors cursor-pointer ${
                      project.styleProfile.edgeStyle === opt.id
                        ? 'bg-white text-[#18181B] shadow-xs'
                        : 'text-[#57534E]'
                    }`}
                  >
                    {opt.label}
                  </button>
                ))}
              </div>
            </div>

            <div className="space-y-1.5">
              <span className="block text-xs font-medium text-[#57534E]">Backdrop Board</span>
              <select
                value={project.styleProfile.backdropStyle}
                onChange={(e) =>
                  updateStyle({ backdropStyle: e.target.value as StyleProfile['backdropStyle'] })
                }
                className="w-full rounded-lg border border-[#E4E1DA] bg-[#FAFAF8] px-3 py-2 text-xs text-[#18181B]"
              >
                <option value="archival-cream">Archival Cream-White</option>
                <option value="painted-wash">Full Painted Sky Wash</option>
                <option value="storybook-mixed">Mixed Daylight &amp; Night</option>
              </select>
            </div>
          </div>
        </div>

        <div className="lg:col-span-6 rounded-2xl border border-[#E4E1DA] bg-white p-6 space-y-4">
          <h2 className="font-display text-lg font-semibold text-[#18181B]">
            Art Direction &amp; Combined Bible
          </h2>

          <div className="space-y-1.5">
            <label htmlFor="style-notes" className="block text-xs font-medium text-[#57534E]">
              Art Direction Notes (backdrops, lighting, landscape motifs)
            </label>
            <textarea
              id="style-notes"
              rows={2}
              value={project.styleProfile.styleNotes}
              onChange={(e) => updateStyle({ styleNotes: e.target.value })}
              className="w-full rounded-lg border border-[#E4E1DA] bg-[#FAFAF8] px-3 py-2 text-xs leading-relaxed text-[#18181B] focus:border-[#18181B] focus:bg-white focus:outline-none"
            />
          </div>

          <div className="space-y-1.5">
            <label htmlFor="character-bible" className="block text-xs font-medium text-[#57534E]">
              Overall Character Bible Summary
            </label>
            <textarea
              id="character-bible"
              rows={3}
              value={project.styleProfile.characterBible}
              onChange={(e) => updateStyle({ characterBible: e.target.value })}
              className="w-full rounded-lg border border-[#E4E1DA] bg-[#FAFAF8] px-3 py-2 text-xs leading-relaxed text-[#18181B] focus:border-[#18181B] focus:bg-white focus:outline-none"
            />
          </div>
        </div>
      </section>

      {/* Painted Paper Color Swatches */}
      <section className="rounded-2xl border border-[#E4E1DA] bg-white p-6 space-y-4">
        <div>
          <h2 className="font-display text-lg font-semibold text-[#18181B]">
            Painted Tissue-Paper Swatches
          </h2>
          <p className="text-xs text-[#57534E]">
            These five pigment roles are compiled directly into every cast sheet and scene prompt to preserve book-wide visual harmony.
          </p>
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
          {project.styleProfile.palette.map((swatch, idx) => (
            <div key={idx} className="space-y-2 border-t border-[#E4E1DA] pt-3">
              <div className="flex items-center gap-2.5">
                <input
                  type="color"
                  value={swatch.hex}
                  onChange={(e) => updateSwatch(idx, 'hex', e.target.value)}
                  aria-label={`Color for ${swatch.name}`}
                  className="h-7 w-7 shrink-0 cursor-pointer rounded border border-[#E4E1DA] bg-transparent p-0.5"
                />
                <input
                  type="text"
                  value={swatch.name}
                  onChange={(e) => updateSwatch(idx, 'name', e.target.value)}
                  className="w-full bg-transparent text-xs font-semibold text-[#18181B] focus:outline-none"
                />
              </div>
              <input
                type="text"
                value={swatch.usage}
                onChange={(e) => updateSwatch(idx, 'usage', e.target.value)}
                className="w-full rounded border border-transparent bg-[#FAFAF8] px-2 py-1 text-[11px] text-[#57534E] focus:border-[#E4E1DA] focus:bg-white focus:outline-none"
              />
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
