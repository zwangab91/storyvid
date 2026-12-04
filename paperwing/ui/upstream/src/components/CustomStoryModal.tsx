import { Lock, Users, X } from 'lucide-react';
import { useEffect, useMemo, useState, type FormEvent } from 'react';
import type { CharacterProfile, StoryLanguage, StoryProject, StyleProfile } from '../types/studio';
import { requestCastLibrary, type CastLibraryEntry } from '../utils/apiClient';
import { getDefaultArchiveRef, sanitizeArchiveSegment } from '../utils/audioLocales';

export interface CustomStoryCreateInput {
  title: string;
  nativeTitle: string;
  language: StoryLanguage;
  sourceText: string;
  archiveSeries?: string;
  archiveProject?: string;
  inheritedCharacters?: CharacterProfile[];
  inheritedStyleProfile?: StyleProfile;
  castSourceArchive?: string;
}

interface CustomStoryModalProps {
  isOpen: boolean;
  existingProjects: StoryProject[];
  onClose: () => void;
  onCreate: (input: CustomStoryCreateInput) => void;
}

interface CastSourceOption {
  key: string;
  label: string;
  series: string;
  styleProfile: StyleProfile;
  characters: Array<{
    id: string;
    name: string;
    role: string;
    description: string;
    referenceSheetImage?: string;
  }>;
}

export function CustomStoryModal({
  isOpen,
  existingProjects,
  onClose,
  onCreate,
}: CustomStoryModalProps) {
  const [title, setTitle] = useState('');
  const [nativeTitle, setNativeTitle] = useState('');
  const [language, setLanguage] = useState<StoryLanguage>('en');
  const [sourceText, setSourceText] = useState('');
  const [archiveSeries, setArchiveSeries] = useState('shanhaijing');
  const [archiveProject, setArchiveProject] = useState('');
  const [archiveCastEntries, setArchiveCastEntries] = useState<CastLibraryEntry[]>([]);
  const [selectedSourceKey, setSelectedSourceKey] = useState<string>('');
  const [selectedCharIds, setSelectedCharIds] = useState<string[]>([]);
  const [inheritStyleBible, setInheritStyleBible] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!isOpen) return;
    let cancelled = false;
    requestCastLibrary()
      .then((res) => {
        if (!cancelled) setArchiveCastEntries(res.entries || []);
      })
      .catch(() => {
        // Non-fatal; workspace projects remain selectable
      });
    return () => {
      cancelled = true;
    };
  }, [isOpen]);

  const castSources = useMemo<CastSourceOption[]>(() => {
    const map = new Map<string, CastSourceOption>();

    // Live workspace projects (may hold browser-generated character sheets not yet saved to disk)
    for (const proj of existingProjects) {
      if (!proj.characters || proj.characters.length === 0) continue;
      const ref = getDefaultArchiveRef(proj);
      const key = `${ref.series}/${ref.project}`;
      map.set(key, {
        key,
        label: `${proj.nativeTitle} (${key})`,
        series: ref.series,
        styleProfile: proj.styleProfile,
        characters: proj.characters.map((c) => ({
          id: c.id,
          name: c.name,
          role: c.role,
          description: c.description,
          referenceSheetImage: c.referenceSheetImage,
        })),
      });
    }

    // Disk studio archives (merge or add, filling in any disk reference sheets if live lacks them)
    for (const entry of archiveCastEntries) {
      const existing = map.get(entry.archiveKey);
      if (!existing) {
        map.set(entry.archiveKey, {
          key: entry.archiveKey,
          label: `${entry.nativeTitle} (${entry.archiveKey} · disk)`,
          series: entry.series,
          styleProfile: entry.styleProfile,
          characters: entry.characters,
        });
      } else {
        const diskSheetById = new Map(
          entry.characters.map((c) => [c.id, c.referenceSheetImage])
        );
        existing.characters = existing.characters.map((c) => ({
          ...c,
          referenceSheetImage: c.referenceSheetImage || diskSheetById.get(c.id),
        }));
      }
    }

    return Array.from(map.values());
  }, [existingProjects, archiveCastEntries]);

  const selectedSource = useMemo(
    () => castSources.find((s) => s.key === selectedSourceKey) || null,
    [castSources, selectedSourceKey]
  );

  const handlePickCastSource = (key: string) => {
    setSelectedSourceKey(key);
    const found = castSources.find((s) => s.key === key);
    if (found) {
      setSelectedCharIds(found.characters.map((c) => c.id));
      setArchiveSeries(found.series);
    } else {
      setSelectedCharIds([]);
    }
  };

  const toggleCharId = (id: string) => {
    setSelectedCharIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]
    );
  };

  if (!isOpen) return null;

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (!title.trim()) {
      setError('Please enter a story title.');
      return;
    }
    if (!sourceText.trim() || sourceText.trim().length < 20) {
      setError('Please write or paste at least a short paragraph for the story.');
      return;
    }

    const inheritedCharacters: CharacterProfile[] | undefined =
      selectedSource && selectedCharIds.length > 0
        ? selectedSource.characters
            .filter((c) => selectedCharIds.includes(c.id))
            .map((c) => ({
              id: c.id,
              name: c.name,
              role: c.role,
              description: c.description,
              referenceSheetImage: c.referenceSheetImage,
              referenceSheetStatus: c.referenceSheetImage ? 'ready' : 'idle',
            }))
        : undefined;

    const cleanSeries = sanitizeArchiveSegment(
      archiveSeries,
      selectedSource?.series || 'custom'
    );
    const cleanProject = sanitizeArchiveSegment(
      archiveProject || title,
      'custom-story'
    );

    onCreate({
      title: title.trim(),
      nativeTitle: nativeTitle.trim() || title.trim(),
      language,
      sourceText: sourceText.trim(),
      archiveSeries: cleanSeries,
      archiveProject: cleanProject,
      inheritedCharacters,
      inheritedStyleProfile:
        selectedSource && inheritStyleBible ? selectedSource.styleProfile : undefined,
      castSourceArchive: inheritedCharacters ? selectedSource?.key : undefined,
    });

    setTitle('');
    setNativeTitle('');
    setSourceText('');
    setArchiveProject('');
    setSelectedSourceKey('');
    setSelectedCharIds([]);
    setError('');
    onClose();
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4 backdrop-blur-[2px]"
      role="dialog"
      aria-modal="true"
      aria-labelledby="custom-story-heading"
    >
      <div className="flex max-h-[90vh] w-full max-w-2xl flex-col rounded-2xl border border-[#E4E1DA] bg-[#FAFAF8] shadow-xl">
        <div className="flex items-center justify-between border-b border-[#E4E1DA] px-6 py-4">
          <h2 id="custom-story-heading" className="font-display text-xl font-semibold text-[#18181B]">
            New Custom Story
          </h2>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-[#57534E] hover:bg-[#F2F0EB] hover:text-[#18181B] cursor-pointer"
            aria-label="Close modal"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="flex-1 overflow-y-auto space-y-5 p-6">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <label htmlFor="story-title" className="block text-xs font-medium text-[#57534E]">
                Story Title (English)
              </label>
              <input
                id="story-title"
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="e.g. Kuafu and the Peach Blossom Festival"
                className="w-full rounded-lg border border-[#E4E1DA] bg-white px-3 py-2 text-sm text-[#18181B] focus:border-[#18181B] focus:outline-none"
              />
            </div>

            <div className="space-y-1.5">
              <label htmlFor="story-native-title" className="block text-xs font-medium text-[#57534E]">
                Original / Native Title (Optional)
              </label>
              <input
                id="story-native-title"
                type="text"
                value={nativeTitle}
                onChange={(e) => setNativeTitle(e.target.value)}
                placeholder="e.g. 夸父与桃林奇遇"
                className="w-full rounded-lg border border-[#E4E1DA] bg-white px-3 py-2 text-sm text-[#18181B] focus:border-[#18181B] focus:outline-none"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <span className="block text-xs font-medium text-[#57534E]">Narration Language</span>
              <div className="grid grid-cols-2 gap-1 rounded-lg bg-[#F2F0EB] p-1">
                <button
                  type="button"
                  onClick={() => setLanguage('en')}
                  className={`rounded-md py-1.5 text-xs font-medium transition-colors cursor-pointer ${
                    language === 'en' ? 'bg-white text-[#18181B] shadow-xs' : 'text-[#57534E]'
                  }`}
                >
                  English
                </button>
                <button
                  type="button"
                  onClick={() => setLanguage('zh')}
                  className={`rounded-md py-1.5 text-xs font-medium transition-colors cursor-pointer ${
                    language === 'zh' ? 'bg-white text-[#18181B] shadow-xs' : 'text-[#57534E]'
                  }`}
                >
                  中文 (Mandarin)
                </button>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-2">
              <div className="space-y-1.5">
                <label htmlFor="new-archive-series" className="block text-xs font-medium text-[#57534E]">
                  Series Folder
                </label>
                <input
                  id="new-archive-series"
                  type="text"
                  value={archiveSeries}
                  onChange={(e) => setArchiveSeries(e.target.value)}
                  placeholder="shanhaijing"
                  className="w-full rounded-lg border border-[#E4E1DA] bg-white px-2.5 py-2 font-mono text-xs text-[#18181B] focus:border-[#18181B] focus:outline-none"
                />
              </div>
              <div className="space-y-1.5">
                <label htmlFor="new-archive-project" className="block text-xs font-medium text-[#57534E]">
                  Story Folder
                </label>
                <input
                  id="new-archive-project"
                  type="text"
                  value={archiveProject}
                  onChange={(e) => setArchiveProject(e.target.value)}
                  placeholder="auto-from-title"
                  className="w-full rounded-lg border border-[#E4E1DA] bg-white px-2.5 py-2 font-mono text-xs text-[#18181B] focus:border-[#18181B] focus:outline-none"
                />
              </div>
            </div>
          </div>

          {/* Reuse Locked Characters & Style Bible */}
          <div className="space-y-3 border-y border-[#E4E1DA] py-4">
            <div className="flex items-center justify-between gap-2">
              <label
                htmlFor="reuse-cast-select"
                className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#18181B]"
              >
                <Users className="h-3.5 w-3.5 text-[#D63A2A]" />
                Reuse Locked Cast &amp; Visual Identities (Optional)
              </label>
              {selectedSource && selectedCharIds.length > 0 && (
                <span className="inline-flex items-center gap-1 font-mono text-[11px] text-[#2B7A4B]">
                  <Lock className="h-3 w-3" />
                  {selectedCharIds.length} cast locked
                </span>
              )}
            </div>

            <select
              id="reuse-cast-select"
              value={selectedSourceKey}
              onChange={(e) => handlePickCastSource(e.target.value)}
              className="w-full rounded-lg border border-[#E4E1DA] bg-white px-3 py-2 text-xs font-medium text-[#18181B] focus:border-[#18181B] focus:outline-none cursor-pointer"
            >
              <option value="">Start with fresh characters &amp; style bible</option>
              {castSources.map((src) => (
                <option key={src.key} value={src.key}>
                  {src.label} — {src.characters.length} character
                  {src.characters.length === 1 ? '' : 's'}
                </option>
              ))}
            </select>

            {selectedSource && (
              <div className="space-y-3 pt-1">
                <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                  {selectedSource.characters.map((ch) => {
                    const checked = selectedCharIds.includes(ch.id);
                    return (
                      <label
                        key={ch.id}
                        className={`flex items-start gap-2.5 rounded-lg border p-2.5 cursor-pointer transition-colors ${
                          checked
                            ? 'border-[#18181B] bg-white'
                            : 'border-[#E4E1DA] bg-[#FAFAF8] opacity-70'
                        }`}
                      >
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={() => toggleCharId(ch.id)}
                          className="mt-0.5 h-3.5 w-3.5 rounded accent-[#D63A2A] cursor-pointer"
                        />
                        {ch.referenceSheetImage && (
                          <img
                            src={ch.referenceSheetImage}
                            alt={ch.name}
                            referrerPolicy="no-referrer"
                            className="h-10 w-16 shrink-0 rounded border border-[#E4E1DA] object-cover"
                          />
                        )}
                        <div className="min-w-0">
                          <p className="text-xs font-semibold text-[#18181B] truncate">
                            {ch.name}
                          </p>
                          <p className="font-mono text-[10px] text-[#57534E] truncate">
                            {ch.id} · {ch.referenceSheetImage ? 'Sheet ready' : 'Profile only'}
                          </p>
                        </div>
                      </label>
                    );
                  })}
                </div>

                <label className="inline-flex items-center gap-2 text-xs text-[#57534E] cursor-pointer select-none">
                  <input
                    type="checkbox"
                    checked={inheritStyleBible}
                    onChange={(e) => setInheritStyleBible(e.target.checked)}
                    className="h-3.5 w-3.5 rounded accent-[#D63A2A] cursor-pointer"
                  />
                  <span>Also inherit paper texture, palette swatches, and art direction bible</span>
                </label>
              </div>
            )}
          </div>

          <div className="space-y-1.5">
            <label htmlFor="story-source" className="block text-xs font-medium text-[#57534E]">
              Story Text (New or Modified Manuscript)
            </label>
            <textarea
              id="story-source"
              rows={5}
              value={sourceText}
              onChange={(e) => setSourceText(e.target.value)}
              placeholder="Write or paste your fable, sequel, or modified retelling here..."
              className="w-full rounded-lg border border-[#E4E1DA] bg-white px-3 py-2.5 text-sm leading-relaxed text-[#18181B] focus:border-[#18181B] focus:outline-none"
            />
          </div>

          {error && <p className="text-xs font-medium text-[#D63A2A]">{error}</p>}

          <div className="flex items-center justify-end gap-3 pt-2 border-t border-[#E4E1DA]">
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg border border-[#E4E1DA] bg-white px-4 py-2 text-sm font-medium text-[#18181B] hover:bg-[#F2F0EB] cursor-pointer"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="rounded-lg bg-[#D63A2A] px-5 py-2 text-sm font-medium text-white hover:bg-[#B92E20] cursor-pointer"
            >
              Create Story Pipeline
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
