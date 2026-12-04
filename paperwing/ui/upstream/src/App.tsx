import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import type { User as FirebaseUser } from 'firebase/auth';
import { ArchiveBrowserModal } from './components/ArchiveBrowserModal';
import { CustomStoryModal, type CustomStoryCreateInput } from './components/CustomStoryModal';
import {
  DriveConfirmModal,
  type DriveConfirmationRequest,
} from './components/DriveConfirmModal';
import { PilotGallery } from './components/PilotGallery';
import {
  PipelineRail,
  type DriveSyncUiState,
} from './components/PipelineRail';
import { StageAutoProduce } from './components/StageAutoProduce';
import { StageKeyframes } from './components/StageKeyframes';
import { StageMotionAudio } from './components/StageMotionAudio';
import { StageScreeningRoom } from './components/StageScreeningRoom';
import { StageStoryBeats } from './components/StageStoryBeats';
import { StageStyleBible } from './components/StageStyleBible';
import { TopBar } from './components/TopBar';
import { createInitialPilotProjects } from './data/pilotStories';
import type { StageId, StoryLanguage, StoryProject } from './types/studio';
import { getDefaultArchiveRef, sanitizeArchiveSegment } from './utils/audioLocales';
import {
  runAutoEndToEndPipeline,
  type AutoPipelineMode,
  type AutoPipelineRunState,
} from './utils/autoPipelineRunner';
import {
  clearCachedAccessToken,
  googleSignIn,
  initAuth,
  logoutGoogle,
} from './utils/googleAuth';
import {
  DriveAuthExpiredError,
  executeDriveArchiveSync,
  planDriveArchiveSync,
} from './utils/googleDriveArchive';
import {
  deleteProjectFromDb,
  loadSavedProjects,
  saveProjectToDb,
} from './utils/projectStorage';

function formatMegabytes(bytes: number): string {
  if (bytes >= 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  if (bytes >= 1024) return `${Math.round(bytes / 1024)} KB`;
  return `${bytes} B`;
}

export default function App() {
  const [projects, setProjects] = useState<StoryProject[]>(() => createInitialPilotProjects());
  const [activeProjectId, setActiveProjectId] = useState<string>('pilot-caterpillar');
  const [activeView, setActiveView] = useState<'gallery' | 'workspace'>('gallery');
  const [activeStage, setActiveStage] = useState<StageId>('story');
  const [isNewModalOpen, setIsNewModalOpen] = useState(false);
  const [isArchiveModalOpen, setIsArchiveModalOpen] = useState(false);
  const [autoRunState, setAutoRunState] = useState<AutoPipelineRunState | null>(null);
  const [openScreeningOnComplete, setOpenScreeningOnComplete] = useState(true);

  // Google Drive Auth & Sync state (access token is kept strictly in memory)
  const [googleUser, setGoogleUser] = useState<FirebaseUser | null>(null);
  const [googleAccessToken, setGoogleAccessToken] = useState<string | null>(null);
  const [isGoogleSigningIn, setIsGoogleSigningIn] = useState(false);
  const [googleAuthError, setGoogleAuthError] = useState<string | null>(null);
  const [driveSyncByProject, setDriveSyncByProject] = useState<Record<string, DriveSyncUiState>>(
    {}
  );
  const [driveRefreshTrigger, setDriveRefreshTrigger] = useState(0);
  const [pendingDriveConfirm, setPendingDriveConfirm] = useState<{
    request: DriveConfirmationRequest;
    onConfirm: () => Promise<void>;
  } | null>(null);
  const [isDriveActionRunning, setIsDriveActionRunning] = useState(false);
  const [driveActionProgress, setDriveActionProgress] = useState<string>('');

  const autoAbortRef = useRef<AbortController | null>(null);
  const projectsRef = useRef<StoryProject[]>(projects);
  projectsRef.current = projects;
  const activeProjectIdRef = useRef<string>(activeProjectId);
  activeProjectIdRef.current = activeProjectId;
  const activeStageRef = useRef<StageId>(activeStage);
  activeStageRef.current = activeStage;
  const openScreeningRef = useRef<boolean>(openScreeningOnComplete);
  openScreeningRef.current = openScreeningOnComplete;

  // Hydrate persisted projects from IndexedDB on mount
  useEffect(() => {
    let mounted = true;
    loadSavedProjects().then((saved) => {
      if (!mounted || saved.length === 0) return;
      setProjects((defaults) => {
        const savedById = new Map(saved.map((p) => [p.id, p]));
        const normalizeLegacyScene = (
          scene: StoryProject['scenes'][number] & { captionEn?: string; captionZh?: string },
          language: StoryLanguage,
          fallbackMode?: StoryProject['scenes'][number]['referenceMode'],
          fallbackMood?: StoryProject['scenes'][number]['musicMood'],
          fallbackCharacterIds?: string[]
        ) => {
          const translationText =
            typeof scene.translationText === 'string'
              ? scene.translationText
              : language === 'zh'
                ? scene.captionEn || ''
                : scene.captionZh || '';
          const { captionEn: _cEn, captionZh: _cZh, ...rest } = scene;
          return {
            ...rest,
            translationText,
            characterIds:
              Array.isArray(rest.characterIds)
                ? rest.characterIds
                : fallbackCharacterIds,
            referenceMode: rest.referenceMode ?? fallbackMode ?? 'auto',
            musicMood: rest.musicMood ?? fallbackMood ?? 'heroic-warm',
          };
        };

        const mergedPilots = defaults.map((def) => {
          const existing = savedById.get(def.id);
          if (!existing) return def;
          const defaultSceneById = new Map(def.scenes.map((s) => [s.id, s]));

          // Migrate legacy cached pilot-jingwei that had the pre-fix red-beak / non-crow description
          const isStaleJingwei =
            def.id === 'pilot-jingwei' &&
            (existing.sourceText.includes('红色的尖喙') ||
              existing.styleProfile.characterBible.includes('cinnabar-red pointed beak') ||
              existing.scenes.some((s) => s.keyframeImage?.includes('pilot_jingwei_collage_')));

          if (isStaleJingwei) {
            const migrated: StoryProject = {
              ...existing,
              subtitle: def.subtitle,
              coverImage: def.coverImage,
              sourceText: def.sourceText,
              styleProfile: def.styleProfile,
              characters: def.characters,
              musicCues: existing.musicCues ?? def.musicCues,
              referenceSheetImage: undefined,
              referenceSheetStatus: 'idle',
              referenceSheetError: undefined,
              scenes: existing.scenes.map((rawScene) => {
                const freshScene = defaultSceneById.get(rawScene.id);
                const scene = normalizeLegacyScene(
                  rawScene,
                  existing.language,
                  freshScene?.referenceMode,
                  freshScene?.musicMood,
                  freshScene?.characterIds
                );
                if (!freshScene) return scene;
                if (scene.id === 'jw-s3' || scene.id === 'jw-s4' || scene.id === 'jw-s5') {
                  const narrationChanged = scene.narrationText !== freshScene.narrationText;
                  return {
                    ...scene,
                    narrationText: freshScene.narrationText,
                    translationText: freshScene.translationText,
                    visualPrompt: freshScene.visualPrompt,
                    motionPrompt: freshScene.motionPrompt,
                    characterIds: freshScene.characterIds,
                    referenceMode: freshScene.referenceMode,
                    musicMood: freshScene.musicMood,
                    narrationAudio: narrationChanged ? undefined : scene.narrationAudio,
                    narrationDurationSec: narrationChanged ? undefined : scene.narrationDurationSec,
                    recordedNarrationText: narrationChanged ? undefined : scene.recordedNarrationText,
                    narrationStatus: narrationChanged ? 'idle' : scene.narrationStatus,
                    keyframeImage:
                      scene.id === 'jw-s5'
                        ? def.coverImage
                        : scene.keyframeImage?.includes('pilot_jingwei_collage_')
                          ? undefined
                          : scene.keyframeImage,
                    keyframeStatus:
                      scene.id === 'jw-s5'
                        ? 'ready'
                        : scene.keyframeImage?.includes('pilot_jingwei_collage_')
                          ? 'idle'
                          : scene.keyframeStatus,
                  };
                }
                return scene;
              }),
              updatedAt: Date.now(),
            };
            void saveProjectToDb(migrated);
            return migrated;
          }

          const hasAnyRenderedVideo = existing.scenes.some((s) => Boolean(s.videoClipUrl));
          // Backfill default pilot cast if saved project predates per-character sheets and matches default template
          const shouldSeedPilotCast =
            (!existing.characters || existing.characters.length === 0) &&
            Boolean(def.characters && def.characters.length > 0) &&
            !existing.groundingTrace;

          const hydratedCharacters = shouldSeedPilotCast
            ? def.characters!.map((ch, idx) => {
                // Preserve any previously generated single referenceSheetImage on the primary icon character
                const isLegacyTarget =
                  def.id === 'pilot-jingwei' ? ch.id === 'jingwei-bird' : idx === 0;
                if (isLegacyTarget && existing.referenceSheetImage) {
                  return {
                    ...ch,
                    referenceSheetImage: existing.referenceSheetImage,
                    referenceSheetStatus: 'ready' as const,
                  };
                }
                return ch;
              })
            : existing.characters;

          return {
            ...existing,
            characters: hydratedCharacters,
            musicCues: existing.musicCues ?? def.musicCues,
            videoClipDuration:
              !existing.videoClipDuration || (!hasAnyRenderedVideo && existing.videoClipDuration === '5s')
                ? 'auto'
                : existing.videoClipDuration,
            coverImage: def.coverImage,
            scenes: existing.scenes.map((rawScene) => {
              const freshScene = defaultSceneById.get(rawScene.id);
              return normalizeLegacyScene(
                rawScene,
                existing.language,
                freshScene?.referenceMode,
                freshScene?.musicMood,
                shouldSeedPilotCast ? freshScene?.characterIds : undefined
              );
            }),
          };
        });
        const customSaved = saved
          .filter((p) => !p.isPilot)
          .map((proj) => {
            const hasAnyRenderedVideo = proj.scenes.some((s) => Boolean(s.videoClipUrl));
            return {
              ...proj,
              videoClipDuration:
                !proj.videoClipDuration || (!hasAnyRenderedVideo && proj.videoClipDuration === '5s')
                  ? 'auto'
                  : proj.videoClipDuration,
              scenes: proj.scenes.map((rawScene) => normalizeLegacyScene(rawScene, proj.language)),
            };
          })
          .sort((a, b) => b.updatedAt - a.updatedAt);
        return [...mergedPilots, ...customSaved];
      });
    });
    return () => {
      mounted = false;
    };
  }, []);

  // Subscribe to Firebase Auth state (strictly in-memory Drive OAuth access token)
  useEffect(() => {
    const unsubscribe = initAuth(
      (user, token) => {
        setGoogleUser(user);
        setGoogleAccessToken(token);
        setGoogleAuthError(null);
      },
      (user) => {
        setGoogleUser(user);
        setGoogleAccessToken(null);
      }
    );
    return () => unsubscribe();
  }, []);

  const activeProject = useMemo(
    () => projects.find((p) => p.id === activeProjectId) || projects[0],
    [projects, activeProjectId]
  );

  const updateProjectById = (
    projectId: string,
    updater: (prev: StoryProject) => StoryProject
  ) => {
    setProjects((prevList) =>
      prevList.map((proj) => {
        if (proj.id !== projectId) return proj;
        const updated = updater(proj);
        void saveProjectToDb(updated);
        return updated;
      })
    );
  };

  const handleUpdateActiveProject = (updater: (prev: StoryProject) => StoryProject) => {
    updateProjectById(activeProject.id, updater);
  };

  const handleUpdateArchiveTarget = (series: string, projectSlug: string) => {
    handleUpdateActiveProject((prev) => {
      const ref = getDefaultArchiveRef(prev);
      return {
        ...prev,
        archiveRef: {
          ...ref,
          series: sanitizeArchiveSegment(series, 'custom'),
          project: sanitizeArchiveSegment(projectSlug, 'story'),
          autoSave: false,
          locked: false,
        },
      };
    });
  };

  const handleDriveAuthExpired = useCallback((message?: string) => {
    clearCachedAccessToken();
    setGoogleAccessToken(null);
    setGoogleAuthError(
      message || 'Google Drive session expired. Please sign in with Google again.'
    );
  }, []);

  const handleGoogleSignIn = async (): Promise<string | null> => {
    setIsGoogleSigningIn(true);
    setGoogleAuthError(null);
    try {
      const { user, accessToken } = await googleSignIn();
      setGoogleUser(user);
      setGoogleAccessToken(accessToken);
      return accessToken;
    } catch (err) {
      const msg =
        err instanceof Error ? err.message : 'Google Sign-In failed. Please try again.';
      setGoogleAuthError(msg);
      return null;
    } finally {
      setIsGoogleSigningIn(false);
    }
  };

  const handleGoogleSignOut = async () => {
    try {
      await logoutGoogle();
    } finally {
      setGoogleUser(null);
      setGoogleAccessToken(null);
      setGoogleAuthError(null);
    }
  };

  const handleRequestDriveConfirm = useCallback(
    (request: DriveConfirmationRequest, action: () => Promise<void>) => {
      setPendingDriveConfirm({ request, onConfirm: action });
    },
    []
  );

  const handleConfirmPendingDriveAction = async () => {
    if (!pendingDriveConfirm || isDriveActionRunning) return;
    setIsDriveActionRunning(true);
    setDriveActionProgress('Working on Google Drive...');
    try {
      await pendingDriveConfirm.onConfirm();
      setPendingDriveConfirm(null);
    } catch (err) {
      if (err instanceof DriveAuthExpiredError) {
        handleDriveAuthExpired(err.message);
      }
      setDriveSyncByProject((prev) => ({
        ...prev,
        [activeProject.id]: {
          ...prev[activeProject.id],
          status: 'error',
          message: err instanceof Error ? err.message : 'Google Drive action failed.',
        },
      }));
      setPendingDriveConfirm(null);
    } finally {
      setIsDriveActionRunning(false);
      setDriveActionProgress('');
    }
  };

  const handleRequestSyncToDrive = async (overrideSeries?: string, overrideProject?: string) => {
    const latest = projectsRef.current.find((p) => p.id === activeProject.id) || activeProject;
    let token = googleAccessToken;
    if (!token) {
      token = await handleGoogleSignIn();
      if (!token) return;
    }

    const baseRef = getDefaultArchiveRef(latest);
    const series = sanitizeArchiveSegment(overrideSeries || baseRef.series, 'custom');
    const projectSlug = sanitizeArchiveSegment(overrideProject || baseRef.project, 'story');

    setDriveSyncByProject((prev) => ({
      ...prev,
      [latest.id]: {
        ...prev[latest.id],
        status: 'planning',
        progressText: 'Preparing sync plan...',
        message: undefined,
      },
    }));

    try {
      const plan = await planDriveArchiveSync({
        token,
        project: latest,
        series,
        projectSlug,
        onProgress: (text) => {
          setDriveSyncByProject((prev) => ({
            ...prev,
            [latest.id]: {
              ...prev[latest.id],
              status: 'planning',
              progressText: text,
            },
          }));
        },
      });

      if (plan.isLockedInDrive) {
        setDriveSyncByProject((prev) => ({
          ...prev,
          [latest.id]: {
            ...prev[latest.id],
            status: 'error',
            message: `Google Drive folder "${plan.archiveKey}" is locked as Golden Master. Unlock it in Browse or change the destination folder above.`,
            folderUrl: plan.existingProjectFolderId
              ? `https://drive.google.com/drive/folders/${plan.existingProjectFolderId}`
              : prev[latest.id]?.folderUrl,
          },
        }));
        return;
      }

      if (plan.toCreate.length === 0 && plan.toUpdate.length === 0) {
        const now = Date.now();
        const renderHint =
          plan.renderNotices.length > 0
            ? ` · ${plan.renderNotices.length} film(s) not staged in Stage 05`
            : '';
        setDriveSyncByProject((prev) => ({
          ...prev,
          [latest.id]: {
            status: 'synced',
            message: `Up to date · ${plan.unchangedCount} files match${renderHint}`,
            lastSyncedAt: now,
            folderUrl: plan.existingProjectFolderId
              ? `https://drive.google.com/drive/folders/${plan.existingProjectFolderId}`
              : prev[latest.id]?.folderUrl,
          },
        }));
        setProjects((prevList) =>
          prevList.map((p) => {
            if (p.id !== latest.id) return p;
            const next: StoryProject = {
              ...p,
              archiveRef: {
                ...getDefaultArchiveRef(p),
                series: plan.series,
                project: plan.project,
                autoSave: false,
                lastSyncedAt: now,
              },
            };
            void saveProjectToDb(next);
            return next;
          })
        );
        setDriveRefreshTrigger((n) => n + 1);
        return;
      }

      // Reset rail back to idle while waiting for explicit user confirmation
      setDriveSyncByProject((prev) => ({
        ...prev,
        [latest.id]: {
          ...prev[latest.id],
          status: prev[latest.id]?.lastSyncedAt ? 'synced' : 'idle',
          progressText: undefined,
        },
      }));

      const affectedFiles = [
        ...plan.toUpdate.map((u) => `Update: ${u.file.relPath}`),
        ...plan.toCreate.map((f) => `Create: ${f.relPath}`),
      ];
      const details: string[] = [
        `New files to upload: ${plan.toCreate.length}`,
        `Existing files to update: ${plan.toUpdate.length}${
          plan.toUpdate.length > 0
            ? ' (previous takes backed up to _history/ first)'
            : ''
        }`,
        `Unchanged files skipped (SHA-256 match): ${plan.unchangedCount}`,
        `Total upload size: ${formatMegabytes(plan.totalUploadBytes)}`,
      ];

      const confirmedToken = token;
      handleRequestDriveConfirm(
        {
          title: 'Sync Studio Archive to Google Drive',
          destinationPath: plan.folderDisplayPath,
          description:
            plan.toUpdate.length > 0
              ? 'Review and confirm updating this production archive in your Google Drive.'
              : 'Review and confirm creating this studio production archive inside your Google Drive. All 6 departments (story, lookdev, scenes, audio, subtitles, and renders) will be preserved.',
          policyNote:
            'Unchanged files are skipped by SHA-256 hash. Whenever an existing keyframe, clip, voice track, render, or manuscript is updated in the same folder, its prior take is copied into a sibling _history/ folder in Drive first (accumulating v001, v002, ...).',
          details,
          warnings: plan.renderNotices.length > 0 ? plan.renderNotices : undefined,
          affectedFiles,
          confirmLabel: 'Confirm & Upload to Drive',
          tone: plan.toUpdate.length > 0 || plan.renderNotices.length > 0 ? 'caution' : 'primary',
        },
        async () => {
          setDriveSyncByProject((prev) => ({
            ...prev,
            [latest.id]: {
              ...prev[latest.id],
              status: 'syncing',
              progressText: 'Starting Google Drive upload...',
            },
          }));
          const result = await executeDriveArchiveSync({
            token: confirmedToken,
            plan,
            onProgress: (text) => {
              setDriveActionProgress(text);
              setDriveSyncByProject((prev) => ({
                ...prev,
                [latest.id]: {
                  ...prev[latest.id],
                  status: 'syncing',
                  progressText: text,
                },
              }));
            },
          });
          setDriveSyncByProject((prev) => ({
            ...prev,
            [latest.id]: {
              status: 'synced',
              lastSyncedAt: result.syncedAt,
              folderUrl: result.folderUrl,
              message: `Synced ${result.createdCount + result.updatedCount} files`,
            },
          }));
          setProjects((prevList) =>
            prevList.map((p) => {
              if (p.id !== latest.id) return p;
              const next: StoryProject = {
                ...p,
                archiveRef: {
                  ...getDefaultArchiveRef(p),
                  series: result.series,
                  project: result.project,
                  autoSave: false,
                  lastSyncedAt: result.syncedAt,
                },
              };
              void saveProjectToDb(next);
              return next;
            })
          );
          setDriveRefreshTrigger((n) => n + 1);
        }
      );
    } catch (err) {
      if (err instanceof DriveAuthExpiredError) {
        handleDriveAuthExpired(err.message);
      }
      setDriveSyncByProject((prev) => ({
        ...prev,
        [latest.id]: {
          ...prev[latest.id],
          status: 'error',
          message: err instanceof Error ? err.message : 'Failed to inspect Google Drive archive.',
        },
      }));
    }
  };

  const handleLoadedArchiveProject = (loaded: StoryProject) => {
    setProjects((prev) => {
      const exists = prev.some((p) => p.id === loaded.id);
      if (exists) {
        return prev.map((p) => (p.id === loaded.id ? loaded : p));
      }
      return [...prev, loaded];
    });
    void saveProjectToDb(loaded);
    setActiveProjectId(loaded.id);
    setActiveView('workspace');
    setDriveSyncByProject((prev) => ({
      ...prev,
      [loaded.id]: {
        ...prev[loaded.id],
        status: 'synced',
        lastSyncedAt: loaded.archiveRef?.lastSyncedAt || Date.now(),
      },
    }));
  };

  const handleStopAutoPipeline = () => {
    autoAbortRef.current?.abort();
  };

  const handleStartAutoPipeline = (mode: AutoPipelineMode) => {
    if (autoRunState?.status === 'running') return;
    const targetProject =
      projectsRef.current.find((p) => p.id === activeProject.id) || activeProject;
    const controller = new AbortController();
    autoAbortRef.current = controller;

    void runAutoEndToEndPipeline({
      initialProject: targetProject,
      mode,
      signal: controller.signal,
      updateProject: (updater) => updateProjectById(targetProject.id, updater),
      onProgress: (nextState) => {
        setAutoRunState(nextState);
      },
    }).then((finalState) => {
      if (autoAbortRef.current === controller) {
        autoAbortRef.current = null;
      }
      if (
        finalState.status === 'completed' &&
        !finalState.hadWarnings &&
        openScreeningRef.current &&
        activeProjectIdRef.current === targetProject.id &&
        activeStageRef.current === 'auto'
      ) {
        setActiveStage('screening');
      }
    });
  };

  const handleOpenProject = (projectId: string, stage: StageId = 'story') => {
    setActiveProjectId(projectId);
    setActiveStage(stage);
    setActiveView('workspace');
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const handleCreateCustomStory = (input: CustomStoryCreateInput) => {
    const id = `custom-${Date.now()}`;
    const slug =
      input.archiveProject ||
      input.title
        .toLowerCase()
        .replace(/[^a-z0-9]+/g, '-')
        .replace(/^-|-$/g, '') ||
      'custom-story';

    const hasInheritedCast = Boolean(
      input.inheritedCharacters && input.inheritedCharacters.length > 0
    );

    const newProject: StoryProject = {
      id,
      slug,
      title: input.title,
      nativeTitle: input.nativeTitle,
      subtitle: hasInheritedCast
        ? `Reusing locked cast from ${input.castSourceArchive || 'studio archive'}`
        : 'Custom story pipeline',
      language: input.language,
      activeAudioLocale: input.language,
      archiveRef: {
        series: sanitizeArchiveSegment(input.archiveSeries || 'custom', 'custom'),
        project: sanitizeArchiveSegment(slug, 'custom-story'),
        autoSave: false,
      },
      castLocked: hasInheritedCast,
      castSourceArchive: input.castSourceArchive,
      isPilot: false,
      coverImage: '',
      sourceText: input.sourceText,
      voiceName: input.language === 'zh' ? 'Kore' : 'Zephyr',
      imageQuality: 'high',
      videoClipDuration: 'auto',
      styleProfile: input.inheritedStyleProfile
        ? {
            ...input.inheritedStyleProfile,
            palette: input.inheritedStyleProfile.palette.map((p) => ({ ...p })),
          }
        : {
            paperTexture: 'rich-acrylic',
            edgeStyle: 'crisp-scissor',
            backdropStyle: 'archival-cream',
            characterBible:
              'Characters constructed from bold, overlapping hand-painted acrylic tissue-paper cutouts with visible brush grain, sponge mottling, and crisp scissor-cut paper silhouettes.',
            palette: [
              { name: 'Cinnabar Red', hex: '#D63A2A', usage: 'Hero focal accents' },
              { name: 'Meadow Green', hex: '#2E8B57', usage: 'Foliage and organic forms' },
              { name: 'Sunburst Ochre', hex: '#F2B705', usage: 'Warm light and highlights' },
              { name: 'Indigo Wash', hex: '#1E3A5F', usage: 'Sky, water, and night shadows' },
              { name: 'Warm Sienna', hex: '#A95C32', usage: 'Earth, wood, and pathways' },
            ],
            styleNotes:
              'Use clean archival cream-white paper backgrounds with luminous translucent tissue overlaps and zero 3D CGI rendering.',
          },
      characters: input.inheritedCharacters,
      referenceSheetStatus: 'idle',
      musicPrompt:
        input.language === 'zh'
          ? 'Gentle poetic storybook chamber music with soft Chinese guzheng, warm flute, and wooden glockenspiel, no vocals, 30 seconds loopable.'
          : 'Gentle acoustic children storybook chamber score with wooden glockenspiel, warm clarinet, and soft pizzicato strings, no vocals, 30 seconds loopable.',
      musicStatus: 'idle',
      musicVolume: 0.28,
      captionMode: 'bilingual',
      updatedAt: Date.now(),
      scenes: [
        {
          id: `${id}-s1`,
          index: 1,
          title: 'Opening Scene',
          narrationText: input.sourceText.slice(0, 140),
          translationText: '',
          visualPrompt: `Opening picture-book collage scene introducing "${input.title}" in hand-painted acrylic tissue-paper cutouts on clean archival cream paper.`,
          motionPrompt: 'Gentle 2D paper-cutout stop-motion animation.',
          backgroundTone: 'daylight-paper',
          musicMood: 'heroic-warm',
          characterIds: input.inheritedCharacters?.map((c) => c.id),
          referenceMode: hasInheritedCast ? 'full' : 'auto',
          durationSec: 6,
          keyframeStatus: 'idle',
          videoStatus: 'idle',
          motionMode: 'cutout-2d',
          narrationStatus: 'idle',
        },
      ],
    };

    setProjects((prev) => [...prev, newProject]);
    void saveProjectToDb(newProject);
    handleOpenProject(id, 'story');
  };

  const handleDeleteCustomProject = (projectId: string) => {
    if (autoRunState?.projectId === projectId) {
      autoAbortRef.current?.abort();
      setAutoRunState(null);
    }
    setProjects((prev) => prev.filter((p) => p.id !== projectId));
    void deleteProjectFromDb(projectId);
    if (activeProjectId === projectId) {
      setActiveProjectId('pilot-caterpillar');
    }
  };

  const handleResetPilot = (projectId: string) => {
    if (autoRunState?.projectId === projectId) {
      autoAbortRef.current?.abort();
      setAutoRunState(null);
    }
    const freshPilots = createInitialPilotProjects();
    const fresh = freshPilots.find((p) => p.id === projectId);
    if (!fresh) return;
    setProjects((prev) => prev.map((p) => (p.id === projectId ? fresh : p)));
    void deleteProjectFromDb(projectId);
  };

  return (
    <div className="min-h-screen bg-[#FAFAF8] text-[#18181B] flex flex-col">
      <TopBar
        activeView={activeView}
        activeStage={activeStage}
        onSelectGallery={() => setActiveView('gallery')}
        onSelectStage={(stage) => {
          setActiveStage(stage);
          setActiveView('workspace');
        }}
        onOpenNewStory={() => setIsNewModalOpen(true)}
      />

      {activeView === 'gallery' ? (
        <PilotGallery
          projects={projects}
          activeProjectId={activeProject.id}
          onOpenProject={(id) => handleOpenProject(id, 'story')}
          onOpenScreening={(id) => handleOpenProject(id, 'screening')}
          onOpenNewStory={() => setIsNewModalOpen(true)}
          onDeleteCustomProject={handleDeleteCustomProject}
        />
      ) : (
        <div className="mx-auto flex w-full max-w-[1440px] flex-1 flex-col lg:flex-row">
          <PipelineRail
            projects={projects}
            activeProject={activeProject}
            activeStage={activeStage}
            isAutoRunning={
              autoRunState?.status === 'running' && autoRunState.projectId === activeProject.id
            }
            hasUnsavedChanges={(() => {
              const ref = getDefaultArchiveRef(activeProject);
              const syncedAt =
                driveSyncByProject[activeProject.id]?.lastSyncedAt ?? ref.lastSyncedAt ?? 0;
              const hasAnyGeneratedMedia =
                Boolean(activeProject.referenceSheetImage) ||
                Boolean(activeProject.characters?.some((c) => Boolean(c.referenceSheetImage))) ||
                activeProject.scenes.some(
                  (s) =>
                    Boolean(s.keyframeImage) ||
                    Boolean(s.videoClipUrl) ||
                    Boolean(s.narrationAudio)
                );
              return syncedAt > 0
                ? activeProject.updatedAt > syncedAt + 1000
                : hasAnyGeneratedMedia;
            })()}
            onSelectProject={(id) => setActiveProjectId(id)}
            onSelectStage={(stage) => setActiveStage(stage)}
            onResetPilot={handleResetPilot}
            onUpdateArchiveTarget={handleUpdateArchiveTarget}
            onOpenArchiveModal={() => setIsArchiveModalOpen(true)}
            googleUser={googleUser}
            isGoogleConnected={Boolean(googleAccessToken)}
            isGoogleSigningIn={isGoogleSigningIn}
            googleAuthError={googleAuthError}
            driveSyncState={driveSyncByProject[activeProject.id]}
            onGoogleSignIn={() => {
              void handleGoogleSignIn();
            }}
            onGoogleSignOut={() => {
              void handleGoogleSignOut();
            }}
            onSyncToDrive={() => {
              void handleRequestSyncToDrive();
            }}
          />

          <main className="flex-1 min-w-0 px-6 py-8 lg:px-10 lg:py-10">
            {activeStage === 'auto' && (
              <StageAutoProduce
                project={activeProject}
                runState={autoRunState}
                openScreeningOnComplete={openScreeningOnComplete}
                onToggleOpenScreening={setOpenScreeningOnComplete}
                onUpdateProject={handleUpdateActiveProject}
                onStartPipeline={handleStartAutoPipeline}
                onStopPipeline={handleStopAutoPipeline}
                onJumpToStage={(stage) => setActiveStage(stage)}
                onSelectProject={(projectId) => setActiveProjectId(projectId)}
              />
            )}

            {activeStage === 'story' && (
              <StageStoryBeats
                project={activeProject}
                onUpdateProject={handleUpdateActiveProject}
                onNextStage={() => setActiveStage('style')}
              />
            )}

            {activeStage === 'style' && (
              <StageStyleBible
                project={activeProject}
                onUpdateProject={handleUpdateActiveProject}
                onNextStage={() => setActiveStage('keyframes')}
              />
            )}

            {activeStage === 'keyframes' && (
              <StageKeyframes
                project={activeProject}
                onUpdateProject={handleUpdateActiveProject}
                onGoToStory={() => setActiveStage('story')}
                onGoToStyle={() => setActiveStage('style')}
                onNextStage={() => setActiveStage('motion')}
              />
            )}

            {activeStage === 'motion' && (
              <StageMotionAudio
                project={activeProject}
                onUpdateProject={handleUpdateActiveProject}
                onGoToStory={() => setActiveStage('story')}
                onNextStage={() => setActiveStage('screening')}
              />
            )}

            {activeStage === 'screening' && (
              <StageScreeningRoom
                project={activeProject}
                onUpdateProject={handleUpdateActiveProject}
                onJumpToStage={(stage) => setActiveStage(stage)}
              />
            )}
          </main>
        </div>
      )}

      <CustomStoryModal
        isOpen={isNewModalOpen}
        existingProjects={projects}
        onClose={() => setIsNewModalOpen(false)}
        onCreate={handleCreateCustomStory}
      />

      <ArchiveBrowserModal
        isOpen={isArchiveModalOpen}
        isGoogleConnected={Boolean(googleAccessToken)}
        googleUserEmail={googleUser?.email}
        googleAccessToken={googleAccessToken}
        isGoogleSigningIn={isGoogleSigningIn}
        googleAuthError={googleAuthError}
        driveRefreshTrigger={driveRefreshTrigger}
        onClose={() => setIsArchiveModalOpen(false)}
        onLoadedProject={handleLoadedArchiveProject}
        onGoogleSignIn={() => {
          void handleGoogleSignIn();
        }}
        onGoogleSignOut={() => {
          void handleGoogleSignOut();
        }}
        onRequestDriveConfirm={handleRequestDriveConfirm}
        onDriveAuthExpired={handleDriveAuthExpired}
      />

      <DriveConfirmModal
        request={pendingDriveConfirm?.request ?? null}
        isRunning={isDriveActionRunning}
        progressText={driveActionProgress}
        onConfirm={() => {
          void handleConfirmPendingDriveAction();
        }}
        onCancel={() => {
          if (!isDriveActionRunning) {
            setPendingDriveConfirm(null);
          }
        }}
      />
    </div>
  );
}
