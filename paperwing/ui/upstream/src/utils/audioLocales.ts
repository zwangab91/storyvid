import type {
  ArchiveRef,
  LocaleAudioBundle,
  LocaleSceneAudio,
  StoryLanguage,
  StoryProject,
  VoiceName,
} from '../types/studio';

export function sanitizeArchiveSegment(raw: string, fallback: string): string {
  const cleaned = String(raw || '')
    .toLowerCase()
    .replace(/[^a-z0-9-_]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 64);
  return cleaned || fallback;
}

export function getDefaultArchiveRef(project: Pick<StoryProject, 'id' | 'slug' | 'archiveRef'>): ArchiveRef {
  if (project.archiveRef?.series && project.archiveRef?.project) {
    const locked = Boolean(project.archiveRef.locked);
    return {
      series: sanitizeArchiveSegment(project.archiveRef.series, 'custom'),
      project: sanitizeArchiveSegment(project.archiveRef.project, 'story'),
      autoSave: false,
      locked,
      lastSyncedAt: project.archiveRef.lastSyncedAt,
    };
  }

  if (project.id === 'pilot-kuafu' || project.slug === 'kuafu-chases-the-sun') {
    return { series: 'shanhaijing', project: 'kuafu', autoSave: false };
  }
  if (project.id === 'pilot-jingwei' || project.slug === 'jingwei-fills-the-sea') {
    return { series: 'shanhaijing', project: 'jingwei', autoSave: false };
  }
  if (project.id === 'pilot-caterpillar' || project.slug === 'very-hungry-caterpillar') {
    return { series: 'fables', project: 'very-hungry-caterpillar', autoSave: false };
  }
  if (project.id === 'pilot-red-riding-hood' || project.slug === 'little-red-riding-hood') {
    return { series: 'fables', project: 'little-red-riding-hood', autoSave: false };
  }

  return {
    series: 'custom',
    project: sanitizeArchiveSegment(project.slug || project.id, 'story'),
    autoSave: false,
  };
}

export function getProjectAudioLocale(project: Pick<StoryProject, 'language' | 'activeAudioLocale'>): StoryLanguage {
  return project.activeAudioLocale === 'en' || project.activeAudioLocale === 'zh'
    ? project.activeAudioLocale
    : project.language;
}

export function buildLocaleBundleFromActive(project: StoryProject): LocaleAudioBundle {
  const locale = getProjectAudioLocale(project);
  const scenesMap: Record<string, LocaleSceneAudio> = {};
  for (const scene of project.scenes) {
    scenesMap[scene.id] = {
      narrationText: scene.narrationText,
      translationText: scene.translationText,
      narrationAudio: scene.narrationAudio,
      narrationDurationSec: scene.narrationDurationSec,
      recordedNarrationText: scene.recordedNarrationText,
      recordedPronunciationGuide: scene.recordedPronunciationGuide,
      oneTakeTrackId: scene.oneTakeTrackId,
      oneTakeStartSec: scene.oneTakeStartSec,
      oneTakeEndSec: scene.oneTakeEndSec,
      pauseAfterSec: scene.pauseAfterSec,
      pronunciationNotes: scene.pronunciationNotes,
    };
  }

  return {
    language: locale,
    voiceName: project.voiceName,
    pronunciationGuide: project.pronunciationGuide,
    masterNarrationTracks: project.masterNarrationTracks
      ? { ...project.masterNarrationTracks }
      : undefined,
    scenes: scenesMap,
    updatedAt: Date.now(),
  };
}

export function snapshotCurrentAudioLocale(project: StoryProject): StoryProject {
  const locale = getProjectAudioLocale(project);
  const bundle = buildLocaleBundleFromActive(project);
  return {
    ...project,
    activeAudioLocale: locale,
    audioLocales: {
      ...(project.audioLocales || {}),
      [locale]: bundle,
    },
  };
}

export function hasLocaleAudioRecorded(
  project: StoryProject,
  locale: StoryLanguage
): boolean {
  const activeLocale = getProjectAudioLocale(project);
  if (activeLocale === locale) {
    return (
      project.scenes.some((s) => Boolean(s.narrationAudio)) ||
      Boolean(project.masterNarrationTracks && Object.keys(project.masterNarrationTracks).length > 0)
    );
  }
  const bundle = project.audioLocales?.[locale];
  if (!bundle) return false;
  if (bundle.masterNarrationTracks && Object.keys(bundle.masterNarrationTracks).length > 0) {
    return true;
  }
  return Object.values(bundle.scenes || {}).some((s) => Boolean(s?.narrationAudio));
}

export function countLocaleRecordedBeats(
  project: StoryProject,
  locale: StoryLanguage
): number {
  const activeLocale = getProjectAudioLocale(project);
  if (activeLocale === locale) {
    return project.scenes.filter((s) => Boolean(s.narrationAudio)).length;
  }
  const bundle = project.audioLocales?.[locale];
  if (!bundle) return 0;
  return project.scenes.filter((s) => Boolean(bundle.scenes?.[s.id]?.narrationAudio)).length;
}

/**
 * Picture-locked audio locale switch:
 * Preserves 100% of visual assets (character sheets, keyframes, AI video clips, scene order),
 * snapshots the outgoing locale audio bundle, and activates the target locale's script & audio.
 */
export function switchProjectAudioLocale(
  project: StoryProject,
  targetLocale: StoryLanguage,
  options?: { defaultVoiceForNewLocale?: VoiceName }
): StoryProject {
  const currentLocale = getProjectAudioLocale(project);
  if (currentLocale === targetLocale) {
    return snapshotCurrentAudioLocale(project);
  }

  const snapshotted = snapshotCurrentAudioLocale(project);
  const existingTarget = snapshotted.audioLocales?.[targetLocale];
  const fallbackVoice: VoiceName =
    options?.defaultVoiceForNewLocale ||
    (targetLocale === 'en' ? 'Zephyr' : 'Kore');

  const nextScenes = snapshotted.scenes.map((scene) => {
    const saved = existingTarget?.scenes?.[scene.id];
    if (saved) {
      return {
        ...scene,
        narrationText: saved.narrationText,
        translationText:
          saved.translationText !== undefined ? saved.translationText : scene.narrationText,
        narrationAudio: saved.narrationAudio,
        narrationDurationSec: saved.narrationDurationSec,
        recordedNarrationText: saved.recordedNarrationText,
        recordedPronunciationGuide: saved.recordedPronunciationGuide,
        oneTakeTrackId: saved.oneTakeTrackId,
        oneTakeStartSec: saved.oneTakeStartSec,
        oneTakeEndSec: saved.oneTakeEndSec,
        pauseAfterSec: saved.pauseAfterSec,
        pronunciationNotes: saved.pronunciationNotes,
        narrationStatus: saved.narrationAudio ? ('ready' as const) : ('idle' as const),
        narrationError: undefined,
      };
    }

    // First time entering this dub locale: seed dubbing line from existing translationText
    // and move original narrationText to translationText so bilingual captions stay intact.
    const nextNarration = (scene.translationText || '').trim() || scene.narrationText;
    const nextTranslation = scene.narrationText;
    return {
      ...scene,
      narrationText: nextNarration,
      translationText: nextTranslation,
      narrationAudio: undefined,
      narrationDurationSec: undefined,
      recordedNarrationText: undefined,
      recordedPronunciationGuide: undefined,
      oneTakeTrackId: undefined,
      oneTakeStartSec: undefined,
      oneTakeEndSec: undefined,
      pauseAfterSec: undefined,
      pronunciationNotes: undefined,
      narrationStatus: 'idle' as const,
      narrationError: undefined,
    };
  });

  const nextProject: StoryProject = {
    ...snapshotted,
    language: targetLocale,
    activeAudioLocale: targetLocale,
    voiceName: existingTarget?.voiceName || fallbackVoice,
    pronunciationGuide: existingTarget?.pronunciationGuide ?? '',
    masterNarrationTracks: existingTarget?.masterNarrationTracks
      ? { ...existingTarget.masterNarrationTracks }
      : undefined,
    scenes: nextScenes,
    updatedAt: Date.now(),
  };

  return snapshotCurrentAudioLocale(nextProject);
}
