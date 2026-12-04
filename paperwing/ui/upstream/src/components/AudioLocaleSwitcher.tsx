import { Check, Languages, Loader2, Lock, Mic, Square } from 'lucide-react';
import { useRef, useState } from 'react';
import type { StoryLanguage, StoryProject, VoiceName } from '../types/studio';
import { measureAudioDuration, requestOneTakeNarrationSession } from '../utils/apiClient';
import {
  countLocaleRecordedBeats,
  getProjectAudioLocale,
  snapshotCurrentAudioLocale,
  switchProjectAudioLocale,
} from '../utils/audioLocales';
import { normalizePronunciationGuide } from '../utils/pronunciationGuide';

interface AudioLocaleSwitcherProps {
  project: StoryProject;
  onUpdateProject: (updater: (prev: StoryProject) => StoryProject) => void;
  compact?: boolean;
}

const VOICE_OPTIONS: Array<{ id: VoiceName; label: string }> = [
  { id: 'Kore', label: 'Kore — Warm' },
  { id: 'Zephyr', label: 'Zephyr — Bright' },
  { id: 'Puck', label: 'Puck — Playful' },
  { id: 'Charon', label: 'Charon — Deep' },
  { id: 'Fenrir', label: 'Fenrir — Rich' },
];

export function AudioLocaleSwitcher({
  project,
  onUpdateProject,
  compact = false,
}: AudioLocaleSwitcherProps) {
  const [isRecordingDub, setIsRecordingDub] = useState(false);
  const [dubStatus, setDubStatus] = useState<string | null>(null);
  const [dubError, setDubError] = useState<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const activeLocale = getProjectAudioLocale(project);
  const totalScenes = project.scenes.length;
  const zhCount = countLocaleRecordedBeats(project, 'zh');
  const enCount = countLocaleRecordedBeats(project, 'en');
  const activeCount = activeLocale === 'zh' ? zhCount : enCount;

  const hasLockedVisuals = project.scenes.some(
    (s) => Boolean(s.keyframeImage) || Boolean(s.videoClipUrl)
  );

  const handleSelectLocale = (targetLocale: StoryLanguage) => {
    if (isRecordingDub || targetLocale === activeLocale) return;
    setDubError(null);
    setDubStatus(null);
    onUpdateProject((prev) => switchProjectAudioLocale(prev, targetLocale));
  };

  const handleRecordOneTakeDub = async () => {
    if (isRecordingDub || project.scenes.length === 0) return;
    const controller = new AbortController();
    abortRef.current = controller;
    setIsRecordingDub(true);
    setDubError(null);
    setDubStatus(
      `Recording ${activeLocale === 'en' ? 'English' : 'Mandarin Chinese'} One-Take dub while preserving all locked visuals...`
    );

    try {
      const result = await requestOneTakeNarrationSession(
        {
          scenes: project.scenes.map((s) => ({
            id: s.id,
            title: s.title,
            narrationText: s.narrationText,
            musicMood: s.musicMood,
            pronunciationNotes: s.pronunciationNotes,
          })),
          language: activeLocale,
          voiceName: project.voiceName,
          pronunciationGuide: project.pronunciationGuide,
        },
        controller.signal
      );

      if (controller.signal.aborted) return;

      const segmentBySceneId = new Map(result.segments.map((seg) => [seg.sceneId, seg]));
      const measuredDurations = new Map<string, number>();
      for (const seg of result.segments) {
        if (seg.durationSec && seg.durationSec > 0) {
          measuredDurations.set(seg.sceneId, seg.durationSec);
        } else if (seg.audioDataUrl) {
          measuredDurations.set(seg.sceneId, await measureAudioDuration(seg.audioDataUrl));
        }
      }

      const masterTrackMap: Record<string, string> = {};
      for (const track of result.masterTracks || []) {
        masterTrackMap[track.id] = track.audioDataUrl;
      }

      onUpdateProject((prev) => {
        const nextProject: StoryProject = {
          ...prev,
          activeAudioLocale: activeLocale,
          language: activeLocale,
          masterNarrationTracks:
            Object.keys(masterTrackMap).length > 0 ? masterTrackMap : undefined,
          scenes: prev.scenes.map((scene) => {
            const seg = segmentBySceneId.get(scene.id);
            if (!seg) return scene;
            const dur = measuredDurations.get(scene.id) ?? seg.durationSec;
            const currentGuide = normalizePronunciationGuide(
              prev.pronunciationGuide,
              scene.pronunciationNotes
            );
            return {
              ...scene,
              narrationAudio: seg.audioDataUrl,
              narrationDurationSec: dur,
              recordedNarrationText: scene.narrationText,
              recordedPronunciationGuide: currentGuide,
              oneTakeTrackId: seg.masterTrackId,
              oneTakeStartSec: seg.masterStartSec,
              oneTakeEndSec: seg.masterEndSec,
              pauseAfterSec: seg.pauseAfterSec,
              narrationStatus: 'ready' as const,
              narrationError: undefined,
            };
          }),
          updatedAt: Date.now(),
        };
        return snapshotCurrentAudioLocale(nextProject);
      });

      setDubStatus(
        `${activeLocale === 'en' ? 'English' : 'Mandarin Chinese'} dub locked (${result.segments.length}/${project.scenes.length} beats). All visuals preserved untouched.`
      );
    } catch (err) {
      if (!controller.signal.aborted) {
        setDubError(err instanceof Error ? err.message : 'Failed to record dub track.');
      }
    } finally {
      setIsRecordingDub(false);
      abortRef.current = null;
    }
  };

  return (
    <div
      className={`rounded-2xl border border-[#E4E1DA] bg-white ${
        compact ? 'px-5 py-4' : 'p-5'
      } space-y-3`}
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1 min-w-0">
          <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#18181B]">
            <Languages className="h-3.5 w-3.5 text-[#D63A2A]" />
            Audio Track &amp; Dubbing
          </span>
          {hasLockedVisuals && (
            <span className="inline-flex items-center gap-1 font-mono text-[11px] text-[#2B7A4B]">
              <Lock className="h-3 w-3" />
              Visuals locked (sheets, keyframes &amp; clips untouched)
            </span>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <div
            className="inline-flex rounded-lg bg-[#F2F0EB] p-1"
            role="group"
            aria-label="Active audio dub locale"
          >
            {(
              [
                { id: 'zh' as const, label: '中文 (ZH)', count: zhCount },
                { id: 'en' as const, label: 'English (EN)', count: enCount },
              ] as const
            ).map((opt) => (
              <button
                key={opt.id}
                type="button"
                disabled={isRecordingDub}
                onClick={() => handleSelectLocale(opt.id)}
                className={`rounded-md px-3 py-1 text-xs font-medium transition-colors whitespace-nowrap shrink-0 cursor-pointer disabled:opacity-50 ${
                  activeLocale === opt.id
                    ? 'bg-white text-[#18181B] shadow-xs'
                    : 'text-[#57534E] hover:text-[#18181B]'
                }`}
              >
                {opt.label}
                <span className="ml-1.5 font-mono text-[10px] text-[#57534E] tabular-nums">
                  {opt.count}/{totalScenes}
                </span>
              </button>
            ))}
          </div>

          <select
            aria-label="Dub narrator voice"
            value={project.voiceName}
            disabled={isRecordingDub}
            onChange={(e) =>
              onUpdateProject((prev) =>
                snapshotCurrentAudioLocale({
                  ...prev,
                  voiceName: e.target.value as VoiceName,
                  updatedAt: Date.now(),
                })
              )
            }
            className="rounded-lg border border-[#E4E1DA] bg-[#FAFAF8] px-2.5 py-1.5 text-xs font-medium text-[#18181B] focus:border-[#18181B] focus:outline-none cursor-pointer"
          >
            {VOICE_OPTIONS.map((v) => (
              <option key={v.id} value={v.id}>
                {v.label}
              </option>
            ))}
          </select>

          {isRecordingDub ? (
            <button
              type="button"
              onClick={() => abortRef.current?.abort()}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[#D63A2A] bg-white px-3 py-1.5 text-xs font-medium text-[#D63A2A] whitespace-nowrap shrink-0 cursor-pointer"
            >
              <Square className="h-3.5 w-3.5" />
              Stop Dub
            </button>
          ) : (
            <button
              type="button"
              disabled={totalScenes === 0}
              onClick={handleRecordOneTakeDub}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-xs font-medium whitespace-nowrap shrink-0 cursor-pointer disabled:opacity-50 ${
                activeCount < totalScenes
                  ? 'bg-[#D63A2A] text-white hover:bg-[#B92E20]'
                  : 'border border-[#E4E1DA] bg-[#FAFAF8] text-[#18181B] hover:bg-[#F2F0EB]'
              }`}
            >
              <Mic className="h-3.5 w-3.5" />
              {activeCount < totalScenes
                ? `Record ${activeLocale === 'en' ? 'English' : 'Chinese'} Dub`
                : `Re-record ${activeLocale === 'en' ? 'EN' : 'ZH'} Dub`}
            </button>
          )}
        </div>
      </div>

      {isRecordingDub && (
        <div className="flex items-center gap-2 text-xs text-[#57534E]">
          <Loader2 className="h-3.5 w-3.5 animate-spin text-[#D63A2A]" />
          <span>{dubStatus}</span>
        </div>
      )}

      {!isRecordingDub && dubStatus && (
        <div className="flex items-center gap-1.5 text-xs text-[#2B7A4B]">
          <Check className="h-3.5 w-3.5 shrink-0" />
          <span>{dubStatus}</span>
        </div>
      )}

      {dubError && <p className="text-xs text-[#D63A2A]">{dubError}</p>}
    </div>
  );
}
