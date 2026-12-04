import {
  Check,
  Download,
  Film,
  Loader2,
  Music,
  Pause,
  Play,
  RefreshCw,
  SkipBack,
  SkipForward,
  Square,
  Volume2,
  VolumeX,
} from 'lucide-react';
import { useEffect, useMemo, useRef, useState } from 'react';
import type { CaptionMode, SceneMusicMood, StoryProject } from '../types/studio';
import { requestAcousticMusic } from '../utils/apiClient';
import { getProjectAudioLocale } from '../utils/audioLocales';
import { AudioLocaleSwitcher } from './AudioLocaleSwitcher';
import {
  CANVAS_HEIGHT,
  CANVAS_WIDTH,
  CROSSFADE_DURATION_SEC,
  END_CARD_CROSSFADE_SEC,
  END_CARD_DURATION_SEC,
  NARRATION_PREROLL_SEC,
  TITLE_CARD_DURATION_SEC,
  computeLocaleRenderFingerprint,
  drawEndCardFrame,
  drawStoryFrame,
  drawTitleCardFrame,
  exportStoryFilmMp4,
  exportStoryFilmWebm,
  getEffectiveSceneDuration,
  getSceneOneTakeSpan,
  isContiguousOneTakePair,
  loadImageElement,
  loadVideoElement,
} from '../utils/cinemaEngine';
import {
  loadProjectRendersFromDb,
  makeRenderStorageKey,
  saveProjectRenderToDb,
  type StoredProjectRender,
} from '../utils/projectStorage';
import {
  MUSIC_MOOD_META,
  computeMusicTransitionProfile,
  countReadyActiveMoodCues,
  getActiveProjectMoods,
  getMoodCueTrack,
  getSceneMusicMood,
  resolveAudioForMood,
} from '../utils/musicMoods';

interface StageScreeningRoomProps {
  project: StoryProject;
  onUpdateProject: (updater: (prev: StoryProject) => StoryProject) => void;
  onJumpToStage: (stage: 'story' | 'keyframes' | 'motion') => void;
}

const CAPTION_OPTIONS: Array<{ id: CaptionMode; label: string }> = [
  { id: 'bilingual', label: 'Bilingual' },
  { id: 'native', label: 'Native' },
  { id: 'en', label: 'English' },
  { id: 'zh', label: '中文' },
  { id: 'off', label: 'Off' },
];

function formatTimecode(sec: number): string {
  const safe = Math.max(0, Math.floor(sec));
  const m = Math.floor(safe / 60);
  const s = safe % 60;
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
}

function getMediaCacheKey(prefix: 'img' | 'video', sceneId: string, url: string): string {
  const mid = Math.floor(url.length / 2);
  return `${prefix}:${sceneId}:${url.length}:${url.slice(0, 48)}:${url.slice(mid, mid + 32)}:${url.slice(-32)}`;
}

export function StageScreeningRoom({
  project,
  onUpdateProject,
  onJumpToStage,
}: StageScreeningRoomProps) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const narrationAudioRef = useRef<HTMLAudioElement | null>(null);
  const musicPoolRef = useRef<Map<string, HTMLAudioElement>>(new Map());
  const musicTargetRef = useRef<{
    isPlaying: boolean;
    isMuted: boolean;
    desiredVolumes: Record<string, number>;
  }>({
    isPlaying: false,
    isMuted: false,
    desiredVolumes: {},
  });
  const mediaCacheRef = useRef<Map<string, HTMLImageElement | HTMLVideoElement>>(new Map());
  const exportAbortRef = useRef<AbortController | null>(null);
  const musicAbortRef = useRef<AbortController | null>(null);
  const narrationTimerRef = useRef<number | null>(null);
  const narrationSourceKeyRef = useRef<string | null>(null);

  const [isPlaying, setIsPlaying] = useState(false);
  const [isMuted, setIsMuted] = useState(false);
  const [currentTime, setCurrentTime] = useState(0);
  const [isExporting, setIsExporting] = useState(false);
  const [exportPercent, setExportPercent] = useState(0);
  const [exportLabel, setExportLabel] = useState('');
  const [exportError, setExportError] = useState<string | null>(null);
  const [exportArchiveNote, setExportArchiveNote] = useState<string | null>(null);
  const [exportFormat, setExportFormat] = useState<'mp4' | 'webm'>('mp4');
  const [stagedRender, setStagedRender] = useState<StoredProjectRender | null>(null);
  const [isBatchMusic, setIsBatchMusic] = useState(false);
  const [mediaVersion, setMediaVersion] = useState(0);

  const activeLocale = getProjectAudioLocale(project);

  // Check IndexedDB for an already-staged render matching the current project, locale, and format
  useEffect(() => {
    let cancelled = false;
    const expectedKey = makeRenderStorageKey(project.id, activeLocale, exportFormat);
    void loadProjectRendersFromDb(project.id).then((list) => {
      if (cancelled) return;
      const match = list.find((r) => r.key === expectedKey) || null;
      setStagedRender(match);
    });
    return () => {
      cancelled = true;
    };
  }, [project.id, activeLocale, exportFormat, project.exportedRenders]);

  // Build full picture-book timeline: Opening Title Card -> Scenes -> Closing End Plate
  const timeline = useMemo(() => {
    const titleCardDuration = project.scenes.length > 0 ? TITLE_CARD_DURATION_SEC : 0;
    let cursor = titleCardDuration;
    const segments = project.scenes.map((scene, idx) => {
      const duration = getEffectiveSceneDuration(
        scene,
        idx === project.scenes.length - 1,
        project.scenes[idx + 1] ?? null,
        project.masterNarrationTracks
      );
      const start = cursor;
      cursor += duration;
      return { scene, start, end: cursor, duration };
    });
    const endCardStart = cursor;
    const totalDuration =
      segments.length > 0 ? Math.max(1, cursor + END_CARD_DURATION_SEC) : 1;
    return { titleCardDuration, segments, endCardStart, totalDuration };
  }, [project.scenes, project.masterNarrationTracks]);

  const isInTitleCard =
    timeline.segments.length > 0 && currentTime < timeline.titleCardDuration;
  const isInEndCard =
    timeline.segments.length > 0 && currentTime >= timeline.endCardStart;

  // Active segment lookup
  const activeSegmentIndex = useMemo(() => {
    if (isInTitleCard) return 0;
    if (isInEndCard) return Math.max(0, timeline.segments.length - 1);
    const idx = timeline.segments.findIndex(
      (seg) => currentTime >= seg.start && currentTime < seg.end
    );
    if (idx !== -1) return idx;
    return Math.max(0, timeline.segments.length - 1);
  }, [timeline.segments, currentTime, isInTitleCard, isInEndCard]);

  const activeSegment = timeline.segments[activeSegmentIndex];
  const previousSegment =
    !isInTitleCard && activeSegmentIndex > 0 ? timeline.segments[activeSegmentIndex - 1] : null;

  const activeMoods = useMemo(() => getActiveProjectMoods(project), [project.scenes]);
  const moodCueCounts = useMemo(() => countReadyActiveMoodCues(project), [project]);

  // Keep a small reusable pool of looping <audio> elements for all composed mood cues + legacy track
  useEffect(() => {
    const desiredUrls = new Map<string, string>();
    if (project.musicAudio) {
      desiredUrls.set('legacy-default', project.musicAudio);
    }
    for (const mood of activeMoods) {
      const audio = project.musicCues?.[mood]?.audio;
      if (audio) {
        desiredUrls.set(mood, audio);
      }
    }

    const pool = musicPoolRef.current;
    // Remove stale tracks
    for (const [key, audioEl] of pool.entries()) {
      if (!desiredUrls.has(key)) {
        audioEl.pause();
        audioEl.src = '';
        pool.delete(key);
      }
    }
    // Add or update active tracks
    for (const [key, url] of desiredUrls.entries()) {
      let el = pool.get(key);
      if (!el) {
        el = new Audio();
        el.loop = true;
        el.preload = 'auto';
        el.volume = 0;
        el.src = url;
        pool.set(key, el);
      } else if (el.src !== url) {
        el.pause();
        el.volume = 0;
        el.src = url;
      }
    }
  }, [project.musicAudio, project.musicCues, activeMoods]);

  // Preload visual media elements into cache
  useEffect(() => {
    let cancelled = false;
    const loadAll = async () => {
      for (const scene of project.scenes) {
        if (scene.motionMode === 'ai-video' && scene.videoClipUrl) {
          const key = getMediaCacheKey('video', scene.id, scene.videoClipUrl);
          if (mediaCacheRef.current.has(key)) continue;
          try {
            const vid = await loadVideoElement(scene.videoClipUrl);
            if (!cancelled) {
              mediaCacheRef.current.set(key, vid);
              setMediaVersion((v) => v + 1);
            }
          } catch {
            // Fallback handled gracefully by drawStoryFrame
          }
        } else if (scene.keyframeImage) {
          const key = getMediaCacheKey('img', scene.id, scene.keyframeImage);
          if (mediaCacheRef.current.has(key)) continue;
          try {
            const img = await loadImageElement(scene.keyframeImage);
            if (!cancelled) {
              mediaCacheRef.current.set(key, img);
              setMediaVersion((v) => v + 1);
            }
          } catch {
            // Fallback handled gracefully by drawStoryFrame
          }
        }
      }
    };
    loadAll();
    return () => {
      cancelled = true;
    };
  }, [project.scenes]);

  // Helper to get active cached visual element for a scene
  const getSceneVisual = (sceneId: string): HTMLImageElement | HTMLVideoElement | null => {
    const scene = project.scenes.find((s) => s.id === sceneId);
    if (!scene) return null;
    if (scene.motionMode === 'ai-video' && scene.videoClipUrl) {
      const k = getMediaCacheKey('video', scene.id, scene.videoClipUrl);
      const vid = mediaCacheRef.current.get(k);
      if (vid) return vid;
    }
    if (scene.keyframeImage) {
      const k = getMediaCacheKey('img', scene.id, scene.keyframeImage);
      return mediaCacheRef.current.get(k) || null;
    }
    return null;
  };

  // Draw current frame to canvas (Opening Plate -> Cross-dissolved Scenes -> Closing Plate)
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || !activeSegment) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    if (isInTitleCard) {
      const firstSeg = timeline.segments[0];
      const firstVisual = firstSeg ? getSceneVisual(firstSeg.scene.id) : null;
      const titleProgress =
        timeline.titleCardDuration > 0
          ? Math.max(0, Math.min(1, currentTime / timeline.titleCardDuration))
          : 1;

      drawTitleCardFrame({
        ctx,
        storyTitle: project.title,
        nativeTitle: project.nativeTitle,
        language: project.language,
        captionMode: project.captionMode,
        titleProgress,
        firstScene: firstSeg?.scene ?? null,
        firstMediaElement: firstVisual,
        isPlaying,
      });
      return;
    }

    if (isInEndCard) {
      const endOffsetSec = Math.max(0, currentTime - timeline.endCardStart);
      const endCardProgress = Math.max(0, Math.min(1, endOffsetSec / END_CARD_DURATION_SEC));
      const crossfadeProgress = Math.max(0, Math.min(1, endOffsetSec / END_CARD_CROSSFADE_SEC));
      const lastSeg = timeline.segments[timeline.segments.length - 1];
      const lastVisual = lastSeg ? getSceneVisual(lastSeg.scene.id) : null;

      drawEndCardFrame({
        ctx,
        storyTitle: project.title,
        nativeTitle: project.nativeTitle,
        language: project.language,
        captionMode: project.captionMode,
        endCardProgress,
        outgoingScene: lastSeg?.scene ?? null,
        outgoingMediaElement: lastVisual,
        crossfadeProgress,
      });
      return;
    }

    const sceneOffsetSec = Math.max(0, currentTime - activeSegment.start);
    const sceneProgress = Math.max(0, Math.min(1, sceneOffsetSec / activeSegment.duration));
    const visual = getSceneVisual(activeSegment.scene.id);
    const prevVisual = previousSegment ? getSceneVisual(previousSegment.scene.id) : null;
    const crossfadeWindow = Math.min(CROSSFADE_DURATION_SEC, activeSegment.duration * 0.35);
    const crossfadeProgress =
      previousSegment && crossfadeWindow > 0
        ? Math.max(0, Math.min(1, sceneOffsetSec / crossfadeWindow))
        : 1;

    drawStoryFrame({
      ctx,
      scene: activeSegment.scene,
      sceneProgress,
      mediaElement: visual,
      captionMode: project.captionMode,
      language: project.language,
      storyTitle: project.title,
      outgoingScene: previousSegment?.scene ?? null,
      outgoingMediaElement: prevVisual,
      outgoingSceneProgress: 1 + (sceneOffsetSec / Math.max(1, activeSegment.duration)) * 0.12,
      crossfadeProgress,
      isFirstScene: activeSegmentIndex === 0,
      isFinalScene: activeSegmentIndex === timeline.segments.length - 1,
      isPlaying,
    });
  }, [
    currentTime,
    isPlaying,
    isInTitleCard,
    isInEndCard,
    timeline.titleCardDuration,
    timeline.endCardStart,
    activeSegment,
    previousSegment,
    activeSegmentIndex,
    timeline.segments,
    project.captionMode,
    project.language,
    project.title,
    project.nativeTitle,
    mediaVersion,
  ]);

  // Playback animation loop
  useEffect(() => {
    if (!isPlaying) return;
    let rafId = 0;
    let lastTimestamp = performance.now();

    const step = (now: number) => {
      const deltaSec = (now - lastTimestamp) / 1000;
      lastTimestamp = now;
      setCurrentTime((prev) => {
        const next = prev + deltaSec;
        if (next >= timeline.totalDuration) {
          setIsPlaying(false);
          return timeline.totalDuration;
        }
        return next;
      });
      rafId = requestAnimationFrame(step);
    };

    rafId = requestAnimationFrame(step);
    return () => cancelAnimationFrame(rafId);
  }, [isPlaying, timeline.totalDuration]);

  // Reset playback state cleanly when switching to a different story
  useEffect(() => {
    if (narrationTimerRef.current !== null) {
      window.clearTimeout(narrationTimerRef.current);
      narrationTimerRef.current = null;
    }
    setIsPlaying(false);
    setCurrentTime(0);
    narrationAudioRef.current?.pause();
    musicPoolRef.current.forEach((el) => {
      el.pause();
      el.volume = 0;
    });
  }, [project.id]);

  // Synchronize AI video playback (keeping outgoing clips live during dissolves!) & Narration
  useEffect(() => {
    if (narrationTimerRef.current !== null) {
      window.clearTimeout(narrationTimerRef.current);
      narrationTimerRef.current = null;
    }

    const activeVisual =
      !isInTitleCard && !isInEndCard && activeSegment
        ? getSceneVisual(activeSegment.scene.id)
        : null;
    const sceneOffset = Math.max(0, currentTime - (activeSegment?.start || 0));
    const crossfadeWindow = activeSegment
      ? Math.min(CROSSFADE_DURATION_SEC, activeSegment.duration * 0.35)
      : 0;
    const isActivelyDissolvingScene =
      isPlaying && !isInTitleCard && !isInEndCard && Boolean(previousSegment) && sceneOffset < crossfadeWindow;
    const outgoingVisual = isActivelyDissolvingScene && previousSegment
      ? getSceneVisual(previousSegment.scene.id)
      : null;

    const endOffset = isInEndCard ? Math.max(0, currentTime - timeline.endCardStart) : 0;
    const lastSeg = timeline.segments[timeline.segments.length - 1];
    const endDissolveVisual =
      isPlaying && isInEndCard && endOffset < END_CARD_CROSSFADE_SEC && lastSeg
        ? getSceneVisual(lastSeg.scene.id)
        : null;

    // Keep active + actively-dissolving outgoing video alive; pause all other cached videos
    mediaCacheRef.current.forEach((el) => {
      if (el instanceof HTMLVideoElement) {
        if (el !== activeVisual && el !== outgoingVisual && el !== endDissolveVisual) {
          el.pause();
        }
      }
    });

    // Park Scene 1 at Frame 0 cleanly during Opening Title Card
    if (isInTitleCard && timeline.segments[0]) {
      const firstVis = getSceneVisual(timeline.segments[0].scene.id);
      if (firstVis instanceof HTMLVideoElement) {
        firstVis.pause();
        if (firstVis.currentTime > 0.05) {
          firstVis.currentTime = 0;
        }
      }
    }

    if (activeVisual instanceof HTMLVideoElement) {
      activeVisual.loop = false;
      const clipDuration =
        Number.isFinite(activeVisual.duration) && activeVisual.duration > 0
          ? activeVisual.duration
          : activeSegment?.scene.videoDurationSec || 5;
      const maxPlayableTime = Math.max(0, clipDuration - 0.04);
      const clampedOffset = Math.min(sceneOffset, maxPlayableTime);

      if (Math.abs(activeVisual.currentTime - clampedOffset) > 0.35) {
        activeVisual.currentTime = clampedOffset;
      }
      if (isPlaying && sceneOffset < maxPlayableTime) {
        activeVisual.play().catch(() => {});
      } else {
        activeVisual.pause();
      }
    }

    // Continuous narration playback: keep unbroken One-Take master track flowing across contiguous scenes
    // without stopping/restarting, and seamlessly switch to standalone clips for single-beat pickups
    const narEl = narrationAudioRef.current;
    if (narEl) {
      const activeScene = !isInTitleCard && !isInEndCard ? activeSegment?.scene : undefined;
      const masterSpan = activeScene
        ? getSceneOneTakeSpan(activeScene, project.masterNarrationTracks)
        : null;

      if (isPlaying && activeScene && masterSpan) {
        const expectedMasterTime = masterSpan.startSec + sceneOffset;
        const targetKey = `master:${masterSpan.trackId}`;
        narEl.muted = isMuted;

        if (expectedMasterTime >= masterSpan.endSec) {
          narEl.pause();
        } else if (
          narrationSourceKeyRef.current === targetKey &&
          !narEl.paused &&
          Math.abs(narEl.currentTime - expectedMasterTime) < 0.35
        ) {
          // Already playing this exact unbroken master track in sync — keep flowing with zero glitch!
        } else {
          if (narrationSourceKeyRef.current !== targetKey) {
            narEl.src = masterSpan.trackUrl;
            narrationSourceKeyRef.current = targetKey;
          }
          narEl.currentTime = Math.max(0, expectedMasterTime);
          narEl.play().catch(() => {});
        }
      } else if (isPlaying && activeScene && activeScene.narrationAudio) {
        const sceneAudio = activeScene.narrationAudio;
        const targetKey = `scene:${activeScene.id}:${sceneAudio.length}:${sceneAudio.slice(-20)}`;
        const preRollSec = NARRATION_PREROLL_SEC;
        if (narrationSourceKeyRef.current !== targetKey) {
          narEl.src = sceneAudio;
          narrationSourceKeyRef.current = targetKey;
        }
        narEl.muted = isMuted;
        if (sceneOffset < preRollSec) {
          narEl.pause();
          narEl.currentTime = 0;
          const waitMs = Math.max(0, Math.round((preRollSec - sceneOffset) * 1000));
          narrationTimerRef.current = window.setTimeout(() => {
            narrationTimerRef.current = null;
            narEl.currentTime = 0;
            narEl.play().catch(() => {});
          }, waitMs);
        } else {
          const voiceOffset = Math.max(0, sceneOffset - preRollSec);
          if (Number.isFinite(narEl.duration) && narEl.duration > 0 && voiceOffset >= narEl.duration) {
            narEl.pause();
          } else {
            narEl.currentTime = voiceOffset;
            narEl.play().catch(() => {});
          }
        }
      } else {
        narEl.pause();
      }
    }

    return () => {
      if (narrationTimerRef.current !== null) {
        window.clearTimeout(narrationTimerRef.current);
        narrationTimerRef.current = null;
      }
    };
  }, [
    isPlaying,
    isInTitleCard,
    isInEndCard,
    activeSegmentIndex,
    activeSegment?.scene.narrationAudio,
    activeSegment?.scene.oneTakeTrackId,
    activeSegment?.scene.oneTakeStartSec,
    activeSegment?.scene.oneTakeEndSec,
    project.masterNarrationTracks,
  ]);

  // Pause outgoing video once the 0.9s dissolve window completes, and stop master audio at the end of a non-contiguous run
  useEffect(() => {
    if (!isPlaying) return;
    if (!isInTitleCard && !isInEndCard && activeSegment) {
      const sceneOffset = Math.max(0, currentTime - activeSegment.start);
      if (previousSegment) {
        const crossfadeWindow = Math.min(CROSSFADE_DURATION_SEC, activeSegment.duration * 0.35);
        if (sceneOffset >= crossfadeWindow) {
          const prevVis = getSceneVisual(previousSegment.scene.id);
          if (prevVis instanceof HTMLVideoElement && !prevVis.paused) {
            prevVis.pause();
          }
        }
      }
      const masterSpan = getSceneOneTakeSpan(activeSegment.scene, project.masterNarrationTracks);
      if (masterSpan) {
        const nextSeg = timeline.segments[activeSegmentIndex + 1];
        const continuesNext = isContiguousOneTakePair(
          activeSegment.scene,
          nextSeg?.scene,
          project.masterNarrationTracks
        );
        if (!continuesNext) {
          const spanLen = masterSpan.endSec - masterSpan.startSec;
          const narEl = narrationAudioRef.current;
          if (narEl && !narEl.paused && sceneOffset >= spanLen) {
            narEl.pause();
          }
        }
      }
    } else if (isInEndCard) {
      const endOffset = Math.max(0, currentTime - timeline.endCardStart);
      if (endOffset >= END_CARD_CROSSFADE_SEC) {
        const lastSeg = timeline.segments[timeline.segments.length - 1];
        const lastVis = lastSeg ? getSceneVisual(lastSeg.scene.id) : null;
        if (lastVis instanceof HTMLVideoElement && !lastVis.paused) {
          lastVis.pause();
        }
      }
    }
  }, [
    currentTime,
    isPlaying,
    isInTitleCard,
    isInEndCard,
    previousSegment,
    activeSegment,
    activeSegmentIndex,
    timeline.endCardStart,
    timeline.segments,
    project.masterNarrationTracks,
  ]);

  // Compute current target emotional music cue & live mix volume
  useEffect(() => {
    const narEl = narrationAudioRef.current;
    if (narEl) {
      narEl.muted = isMuted;
    }

    const moodScene = isInTitleCard
      ? timeline.segments[0]?.scene
      : isInEndCard
        ? timeline.segments[timeline.segments.length - 1]?.scene
        : activeSegment?.scene;

    const resolvedTrack = moodScene
      ? resolveAudioForMood(project, getSceneMusicMood(moodScene))
      : null;

    const hasVoice =
      !isInTitleCard &&
      !isInEndCard &&
      Boolean(
        activeSegment?.scene &&
          (activeSegment.scene.narrationAudio ||
            getSceneOneTakeSpan(activeSegment.scene, project.masterNarrationTracks))
      );
    const baseVol = Math.max(
      0.03,
      Math.min(0.85, hasVoice ? project.musicVolume * 0.45 : project.musicVolume * 0.75)
    );

    const smoothstep = (t: number) => {
      const c = Math.max(0, Math.min(1, t));
      return c * c * (3 - 2 * c);
    };

    const desiredVolumes: Record<string, number> = {};

    if (isInTitleCard) {
      const titleFade = Math.max(0.15, Math.min(1, currentTime / 1.0));
      if (resolvedTrack) {
        desiredVolumes[resolvedTrack.key] = project.musicVolume * 0.72 * titleFade;
      }
    } else if (isInEndCard) {
      const endProgress = Math.max(
        0,
        Math.min(1, (currentTime - timeline.endCardStart) / END_CARD_DURATION_SEC)
      );
      const fadeFactor =
        endProgress <= 0.2 ? 1 : Math.max(0, 1 - (endProgress - 0.2) / 0.8);
      if (resolvedTrack) {
        desiredVolumes[resolvedTrack.key] = baseVol * fadeFactor;
      }
    } else if (activeSegment && resolvedTrack) {
      const currMood = getSceneMusicMood(activeSegment.scene);
      const elapsedInScene = Math.max(0, currentTime - activeSegment.start);
      const remainingInScene = Math.max(0, activeSegment.end - currentTime);

      let currGain = 1;

      // 1. Incoming transition from previous scene if mood track changed
      const prevTrack = previousSegment
        ? resolveAudioForMood(project, getSceneMusicMood(previousSegment.scene))
        : null;
      if (previousSegment && prevTrack && prevTrack.key !== resolvedTrack.key) {
        const prevMood = getSceneMusicMood(previousSegment.scene);
        const enterProfile = computeMusicTransitionProfile(prevMood, currMood);

        if (enterProfile.kind === 'v-fade') {
          // Outgoing cue finishes its pre-cut taper smoothly over 0.55s, followed by a brief quiet breath,
          // then the new emotional cue swells gently underneath over ~1.85s (happy & sad never clash!)
          const postCutTailSec = 0.55;
          if (elapsedInScene < postCutTailSec) {
            const outFactor = 0.28 * (1 - smoothstep(elapsedInScene / postCutTailSec));
            desiredVolumes[prevTrack.key] = baseVol * outFactor;
          }
          const swellStart = postCutTailSec + enterProfile.dipHoldSec;
          if (elapsedInScene <= swellStart) {
            currGain = 0;
          } else {
            currGain = smoothstep((elapsedInScene - swellStart) / enterProfile.fadeInSec);
          }
        } else if (enterProfile.kind === 'crossfade') {
          // Gentle tonal shift: proportional musical overlap
          const postCutTailSec = 1.45;
          if (elapsedInScene < postCutTailSec) {
            const outFactor = 0.62 * (1 - smoothstep(elapsedInScene / postCutTailSec));
            desiredVolumes[prevTrack.key] = baseVol * outFactor;
          }
          currGain = smoothstep(elapsedInScene / enterProfile.fadeInSec);
        }
      }

      // 2. Musical anticipation pre-taper before the upcoming scene if its mood changes
      const nextSegment =
        activeSegmentIndex < timeline.segments.length - 1
          ? timeline.segments[activeSegmentIndex + 1]
          : null;
      const nextTrack = nextSegment
        ? resolveAudioForMood(project, getSceneMusicMood(nextSegment.scene))
        : null;
      if (nextSegment && nextTrack && nextTrack.key !== resolvedTrack.key) {
        const nextMood = getSceneMusicMood(nextSegment.scene);
        const exitProfile = computeMusicTransitionProfile(currMood, nextMood);
        const leadSec = Math.min(exitProfile.preLeadSec, Math.max(0.3, activeSegment.duration * 0.25));
        if (leadSec > 0 && remainingInScene < leadSec) {
          const t = smoothstep(1 - remainingInScene / leadSec);
          const preCutFloor = exitProfile.kind === 'v-fade' ? 0.28 : 0.62;
          currGain *= 1 - t * (1 - preCutFloor);
        }
      }

      desiredVolumes[resolvedTrack.key] = Math.max(0, Math.min(0.85, baseVol * currGain));
    }

    musicTargetRef.current = {
      isPlaying,
      isMuted,
      desiredVolumes,
    };

    if (!isPlaying) {
      musicPoolRef.current.forEach((el) => {
        el.muted = isMuted;
        el.pause();
      });
    }
  }, [
    isPlaying,
    isMuted,
    isInTitleCard,
    isInEndCard,
    currentTime,
    timeline.endCardStart,
    timeline.segments,
    activeSegment,
    activeSegmentIndex,
    previousSegment,
    project.musicVolume,
    project.musicAudio,
    project.musicCues,
  ]);

  // Smooth proportional multi-mood audio mixer loop during active playback
  useEffect(() => {
    if (!isPlaying) return;
    let rafId = 0;
    let lastTs = performance.now();

    const stepAudio = (now: number) => {
      const dt = Math.min(0.1, Math.max(0.008, (now - lastTs) / 1000));
      lastTs = now;
      const { isMuted: muted, desiredVolumes } = musicTargetRef.current;
      // Exponential smoothing prevents clicks on seeks while accurately tracking the timeline envelope
      const alpha = 1 - Math.exp(-dt / 0.14);

      musicPoolRef.current.forEach((el, key) => {
        el.muted = muted;
        const desired = Math.max(0, Math.min(0.85, desiredVolumes[key] ?? 0));

        if (desired > 0.003 && el.paused) {
          el.play().catch(() => {});
        }

        const nextVol = el.volume + (desired - el.volume) * alpha;
        el.volume = Math.abs(desired - nextVol) < 0.0015 ? desired : Math.max(0, Math.min(1, nextVol));

        if (desired === 0 && el.volume <= 0.002 && !el.paused) {
          el.pause();
        }
      });

      rafId = requestAnimationFrame(stepAudio);
    };

    rafId = requestAnimationFrame(stepAudio);
    return () => cancelAnimationFrame(rafId);
  }, [isPlaying]);

  // Cleanup audio on unmount
  useEffect(() => {
    return () => {
      if (narrationTimerRef.current !== null) {
        window.clearTimeout(narrationTimerRef.current);
        narrationTimerRef.current = null;
      }
      narrationAudioRef.current?.pause();
      musicPoolRef.current.forEach((el) => el.pause());
      exportAbortRef.current?.abort();
      musicAbortRef.current?.abort();
    };
  }, []);

  const handleTogglePlay = () => {
    if (currentTime >= timeline.totalDuration - 0.1) {
      setCurrentTime(0);
    }
    setIsPlaying((p) => !p);
  };

  const handleScrub = (nextTime: number) => {
    if (narrationTimerRef.current !== null) {
      window.clearTimeout(narrationTimerRef.current);
      narrationTimerRef.current = null;
    }
    setCurrentTime(nextTime);
    if (nextTime < timeline.titleCardDuration || nextTime >= timeline.endCardStart) {
      narrationAudioRef.current?.pause();
      return;
    }
    const targetIdx = timeline.segments.findIndex(
      (seg) => nextTime >= seg.start && nextTime < seg.end
    );
    const resolvedIdx = targetIdx !== -1 ? targetIdx : timeline.segments.length - 1;
    const targetSeg = timeline.segments[resolvedIdx];
    if (!targetSeg) return;
    const offset = Math.max(0, nextTime - targetSeg.start);
    const preRollSec = NARRATION_PREROLL_SEC;

    const visual = getSceneVisual(targetSeg.scene.id);
    if (visual instanceof HTMLVideoElement) {
      const clipDuration =
        Number.isFinite(visual.duration) && visual.duration > 0
          ? visual.duration
          : targetSeg.scene.videoDurationSec || 5;
      visual.currentTime = Math.min(offset, Math.max(0, clipDuration - 0.04));
    }
    const narEl = narrationAudioRef.current;
    if (narEl && isPlaying) {
      const masterSpan = getSceneOneTakeSpan(targetSeg.scene, project.masterNarrationTracks);
      if (masterSpan) {
        const targetKey = `master:${masterSpan.trackId}`;
        if (narrationSourceKeyRef.current !== targetKey) {
          narEl.src = masterSpan.trackUrl;
          narrationSourceKeyRef.current = targetKey;
        }
        const targetMasterTime = masterSpan.startSec + offset;
        if (targetMasterTime >= masterSpan.endSec) {
          narEl.pause();
        } else {
          narEl.currentTime = Math.max(0, targetMasterTime);
          narEl.play().catch(() => {});
        }
      } else if (targetSeg.scene.narrationAudio) {
        const sceneAudio = targetSeg.scene.narrationAudio;
        const targetKey = `scene:${targetSeg.scene.id}:${sceneAudio.length}:${sceneAudio.slice(-20)}`;
        if (narrationSourceKeyRef.current !== targetKey) {
          narEl.src = sceneAudio;
          narrationSourceKeyRef.current = targetKey;
        }
        if (offset < preRollSec) {
          narEl.pause();
          narEl.currentTime = 0;
          const waitMs = Math.max(0, Math.round((preRollSec - offset) * 1000));
          narrationTimerRef.current = window.setTimeout(() => {
            narrationTimerRef.current = null;
            narEl.currentTime = 0;
            narEl.play().catch(() => {});
          }, waitMs);
        } else {
          const voiceOffset = Math.max(0, offset - preRollSec);
          if (Number.isFinite(narEl.duration) && narEl.duration > 0 && voiceOffset >= narEl.duration) {
            narEl.pause();
          } else {
            narEl.currentTime = voiceOffset;
            narEl.play().catch(() => {});
          }
        }
      } else {
        narEl.pause();
      }
    }
  };

  const jumpToScene = (index: number) => {
    const seg = timeline.segments[index];
    if (!seg) return;
    handleScrub(seg.start);
  };

  const triggerLocalDownload = (blob: Blob, locale: 'zh' | 'en', format: 'mp4' | 'webm') => {
    const safeSlug =
      project.slug.replace(/[^a-z0-9-_]+/gi, '-').replace(/^-+|-+$/g, '') || 'storybook';
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `${safeSlug}-${locale}-paperwing-collage.${format}`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 4000);
  };

  const handleDownloadStagedRender = () => {
    if (!stagedRender) return;
    triggerLocalDownload(stagedRender.blob, stagedRender.locale, stagedRender.format);
  };

  const handleExportFilm = async (format: 'mp4' | 'webm' = exportFormat) => {
    setIsPlaying(false);
    setExportError(null);
    setIsExporting(true);
    setExportPercent(0);
    setExportLabel(`Preparing .${format} render...`);

    const controller = new AbortController();
    exportAbortRef.current = controller;

    try {
      const exporter = format === 'mp4' ? exportStoryFilmMp4 : exportStoryFilmWebm;
      const blob = await exporter({
        project,
        onProgress: (pct, label) => {
          setExportPercent(pct);
          setExportLabel(label);
        },
        signal: controller.signal,
      });

      const locale = getProjectAudioLocale(project);
      const fileName = `master_${locale}.${format}`;
      setExportLabel(`Staging ${fileName} for Google Drive sync (06_renders/)...`);

      const fingerprint = await computeLocaleRenderFingerprint(project, locale);
      const exportedAt = Date.now();
      const record: StoredProjectRender = {
        key: makeRenderStorageKey(project.id, locale, format),
        projectId: project.id,
        locale,
        format,
        fileName,
        mimeType: format === 'mp4' ? 'video/mp4' : 'video/webm',
        blob,
        fingerprint,
        sizeBytes: blob.size,
        exportedAt,
      };
      await saveProjectRenderToDb(record);
      setStagedRender(record);

      onUpdateProject((prev) => ({
        ...prev,
        exportedRenders: {
          ...(prev.exportedRenders || {}),
          [fileName]: {
            fileName,
            locale,
            format,
            fingerprint,
            sizeBytes: blob.size,
            exportedAt,
          },
        },
        updatedAt: exportedAt,
      }));
      setExportArchiveNote(
        `Staged 06_renders/${fileName} (${(blob.size / (1024 * 1024)).toFixed(1)} MB) — click Sync in the left rail to upload to Google Drive.`
      );
    } catch (err) {
      if (!controller.signal.aborted) {
        setExportError(err instanceof Error ? err.message : 'Failed to render film.');
      }
    } finally {
      setIsExporting(false);
      exportAbortRef.current = null;
    }
  };

  const updateMoodCue = (
    mood: SceneMusicMood,
    patch: Partial<{ prompt: string; audio: string; status: 'idle' | 'generating' | 'ready' | 'error'; error?: string }>
  ) => {
    onUpdateProject((prev) => {
      const currentTrack = getMoodCueTrack(prev, mood);
      const nextTrack = { ...currentTrack, ...patch };
      return {
        ...prev,
        musicCues: {
          ...(prev.musicCues || {}),
          [mood]: nextTrack,
        },
        // Keep legacy primary musicAudio in sync with heroic-warm for seamless fallbacks
        ...(mood === 'heroic-warm' && patch.audio
          ? { musicAudio: patch.audio, musicStatus: 'ready' as const, musicError: undefined }
          : {}),
        updatedAt: Date.now(),
      };
    });
  };

  const handleGenerateMoodCue = async (mood: SceneMusicMood, signal?: AbortSignal) => {
    const track = getMoodCueTrack(project, mood);
    if (!track.prompt.trim()) return;
    updateMoodCue(mood, { status: 'generating', error: undefined });
    try {
      const result = await requestAcousticMusic(
        { musicPrompt: track.prompt, mood },
        signal
      );
      if (signal?.aborted) {
        updateMoodCue(mood, { status: track.audio ? 'ready' : 'idle' });
        return;
      }
      updateMoodCue(mood, {
        audio: result.audioDataUrl,
        status: 'ready',
        error: undefined,
      });
    } catch (err) {
      if (signal?.aborted) {
        updateMoodCue(mood, { status: track.audio ? 'ready' : 'idle' });
        return;
      }
      updateMoodCue(mood, {
        status: 'error',
        error: err instanceof Error ? err.message : 'Failed to compose mood cue.',
      });
    }
  };

  const handleBatchComposeMoodCues = async (onlyMissing: boolean) => {
    const targets = onlyMissing
      ? activeMoods.filter((m) => !getMoodCueTrack(project, m).audio)
      : activeMoods;
    if (targets.length === 0) return;

    const controller = new AbortController();
    musicAbortRef.current = controller;
    setIsBatchMusic(true);
    try {
      for (const mood of targets) {
        if (controller.signal.aborted) break;
        await handleGenerateMoodCue(mood, controller.signal);
      }
    } finally {
      setIsBatchMusic(false);
      musicAbortRef.current = null;
    }
  };

  const illustratedCount = project.scenes.filter((s) => Boolean(s.keyframeImage)).length;
  const voicedCount = project.scenes.filter((s) => Boolean(s.narrationAudio)).length;
  const aiClipCount = project.scenes.filter(
    (s) => s.motionMode === 'ai-video' && Boolean(s.videoClipUrl)
  ).length;
  const anyCueGenerating =
    isBatchMusic ||
    activeMoods.some((m) => getMoodCueTrack(project, m).status === 'generating');
  const allActiveCuesReady =
    moodCueCounts.total > 0 && moodCueCounts.ready >= moodCueCounts.total;

  return (
    <div className="space-y-8">
      <audio ref={narrationAudioRef} className="hidden" />

      {/* Stage Header */}
      <div className="flex flex-col gap-4 border-b border-[#E4E1DA] pb-6 sm:flex-row sm:items-end sm:justify-between">
        <div className="space-y-1">
          <p className="font-mono text-xs text-[#57534E] tabular-nums">
            Stage 05 · {illustratedCount}/{project.scenes.length} art · {aiClipCount} AI clips ·{' '}
            {voicedCount} voiceovers · {moodCueCounts.ready}/{moodCueCounts.total} score cues ·{' '}
            {formatTimecode(timeline.totalDuration)} runtime
          </p>
          <h1 className="font-display text-3xl font-semibold tracking-tight text-[#18181B]">
            Screening Room &amp; Audio Mix
          </h1>
          <p className="text-sm text-[#57534E]">
            Preview your assembled tissue-paper story film with opening &amp; closing bookplates, compose mood-matched acoustic act cues that crossfade per scene, and stage `.mp4` or `.webm` masters for Google Drive Sync.
          </p>
        </div>

        <div className="flex items-center gap-2.5 shrink-0">
          <div
            className="inline-flex rounded-lg bg-[#F2F0EB] p-1"
            role="group"
            aria-label="Export video format"
          >
            {(['mp4', 'webm'] as const).map((fmt) => (
              <button
                key={fmt}
                type="button"
                disabled={isExporting}
                onClick={() => setExportFormat(fmt)}
                className={`rounded-md px-2.5 py-1.5 font-mono text-xs font-medium uppercase transition-colors whitespace-nowrap shrink-0 cursor-pointer disabled:opacity-55 ${
                  exportFormat === fmt
                    ? 'bg-white text-[#18181B] shadow-xs'
                    : 'text-[#57534E] hover:text-[#18181B]'
                }`}
              >
                .{fmt}
              </button>
            ))}
          </div>

          {isExporting ? (
            <button
              type="button"
              onClick={() => exportAbortRef.current?.abort()}
              className="inline-flex items-center gap-2 rounded-lg border border-[#D63A2A] bg-white px-4 py-2 text-sm font-medium text-[#D63A2A] whitespace-nowrap shrink-0 cursor-pointer"
            >
              <Square className="h-4 w-4" />
              Cancel Staging ({exportPercent}%)
            </button>
          ) : (
            <>
              <button
                type="button"
                onClick={() => handleExportFilm(exportFormat)}
                className="inline-flex items-center gap-2 rounded-lg bg-[#D63A2A] px-5 py-2 text-sm font-medium text-white hover:bg-[#B92E20] whitespace-nowrap shrink-0 cursor-pointer"
              >
                <Film className="h-4 w-4" />
                Stage Film for Drive (.{exportFormat})
              </button>
              {stagedRender && (
                <button
                  type="button"
                  onClick={handleDownloadStagedRender}
                  title={`Download a local copy of ${stagedRender.fileName}`}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-[#E4E1DA] bg-white px-3.5 py-2 text-sm font-medium text-[#18181B] hover:bg-[#F2F0EB] whitespace-nowrap shrink-0 cursor-pointer"
                >
                  <Download className="h-4 w-4" />
                  Download
                </button>
              )}
            </>
          )}
        </div>
      </div>

      {/* Picture-locked Audio Track / Language Dub Switcher */}
      <AudioLocaleSwitcher project={project} onUpdateProject={onUpdateProject} compact />

      {exportArchiveNote && !isExporting && (
        <div className="flex items-center justify-between gap-3 rounded-xl border border-[#2B7A4B]/30 bg-[#2B7A4B]/5 px-4 py-2.5 text-xs text-[#2B7A4B]">
          <span className="inline-flex items-center gap-2 font-mono">
            <Check className="h-3.5 w-3.5 shrink-0" />
            {exportArchiveNote}
          </span>
          <div className="flex items-center gap-3 shrink-0">
            {stagedRender && (
              <button
                type="button"
                onClick={handleDownloadStagedRender}
                className="text-[11px] font-medium underline hover:opacity-80 cursor-pointer"
              >
                Download local copy
              </button>
            )}
            <button
              type="button"
              onClick={() => setExportArchiveNote(null)}
              className="text-[11px] underline hover:opacity-80 cursor-pointer"
            >
              Dismiss
            </button>
          </div>
        </div>
      )}

      {/* Export progress bar */}
      {isExporting && (
        <div className="rounded-2xl border border-[#E4E1DA] bg-white p-5 space-y-2.5">
          <div className="flex items-center justify-between text-xs">
            <span className="inline-flex items-center gap-2 font-medium text-[#18181B]">
              <Loader2 className="h-4 w-4 animate-spin text-[#D63A2A]" />
              {exportLabel}
            </span>
            <span className="font-mono text-[#57534E] tabular-nums">{exportPercent}%</span>
          </div>
          <div className="h-2 w-full overflow-hidden rounded-full bg-[#F2F0EB]">
            <div
              className="h-full bg-[#D63A2A] transition-all duration-150"
              style={{ width: `${exportPercent}%` }}
            />
          </div>
        </div>
      )}

      {exportError && (
        <div className="rounded-lg border border-[#D63A2A]/30 bg-[#D63A2A]/5 px-4 py-3 text-xs text-[#D63A2A]">
          {exportError}
        </div>
      )}

      {/* Cinema Canvas & Transport Deck */}
      <section className="overflow-hidden rounded-2xl border border-[#E4E1DA] bg-white">
        <div className="relative aspect-video w-full bg-[#FAF8F3]">
          <canvas
            ref={canvasRef}
            width={CANVAS_WIDTH}
            height={CANVAS_HEIGHT}
            className="h-full w-full block"
          />
        </div>

        {/* Transport & Caption Toolbar */}
        <div className="border-t border-[#E4E1DA] p-5 space-y-4">
          {/* Timeline scrubber */}
          <div className="space-y-1.5">
            <input
              type="range"
              min={0}
              max={timeline.totalDuration}
              step={0.05}
              value={Math.min(currentTime, timeline.totalDuration)}
              onChange={(e) => handleScrub(Number(e.target.value))}
              aria-label="Story timeline scrubber"
              className="w-full accent-[#D63A2A] cursor-pointer"
            />
            <div className="flex items-center justify-between font-mono text-xs text-[#57534E] tabular-nums">
              <span>{formatTimecode(currentTime)}</span>
              <span>
                {isInTitleCard
                  ? 'Opening Plate — Title Card'
                  : isInEndCard
                    ? 'Closing Plate — The End'
                    : `Scene ${String(activeSegment?.scene.index || 1).padStart(2, '0')} — ${activeSegment?.scene.title} · ${MUSIC_MOOD_META[getSceneMusicMood(activeSegment.scene)].shortLabel}`}
              </span>
              <span>{formatTimecode(timeline.totalDuration)}</span>
            </div>
          </div>

          {/* Controls row */}
          <div className="flex flex-wrap items-center justify-between gap-4 pt-1">
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => {
                  if (isInEndCard) {
                    jumpToScene(Math.max(0, timeline.segments.length - 1));
                  } else if (!isInTitleCard && activeSegmentIndex === 0) {
                    handleScrub(0);
                  } else {
                    jumpToScene(Math.max(0, activeSegmentIndex - 1));
                  }
                }}
                className="rounded-lg border border-[#E4E1DA] p-2 text-[#18181B] hover:bg-[#F2F0EB] cursor-pointer"
                aria-label="Previous scene"
              >
                <SkipBack className="h-4 w-4" />
              </button>

              <button
                type="button"
                onClick={handleTogglePlay}
                className="inline-flex items-center gap-2 rounded-lg bg-[#18181B] px-5 py-2 text-xs font-medium text-white hover:bg-[#D63A2A] transition-colors cursor-pointer"
              >
                {isPlaying ? <Pause className="h-4 w-4" /> : <Play className="h-4 w-4" />}
                {isPlaying ? 'Pause' : 'Play Story'}
              </button>

              <button
                type="button"
                onClick={() => {
                  if (isInTitleCard) {
                    jumpToScene(0);
                  } else {
                    jumpToScene(Math.min(timeline.segments.length - 1, activeSegmentIndex + 1));
                  }
                }}
                className="rounded-lg border border-[#E4E1DA] p-2 text-[#18181B] hover:bg-[#F2F0EB] cursor-pointer"
                aria-label="Next scene"
              >
                <SkipForward className="h-4 w-4" />
              </button>

              <button
                type="button"
                onClick={() => setIsMuted((m) => !m)}
                className="rounded-lg border border-[#E4E1DA] p-2 text-[#18181B] hover:bg-[#F2F0EB] cursor-pointer"
                aria-label={isMuted ? 'Unmute audio' : 'Mute audio'}
              >
                {isMuted ? <VolumeX className="h-4 w-4" /> : <Volume2 className="h-4 w-4" />}
              </button>
            </div>

            {/* Caption Mode Selector */}
            <div className="flex flex-wrap items-center gap-3">
              <div className="flex items-center gap-2.5">
                <span className="text-xs font-medium text-[#57534E]">Captions</span>
                <div className="inline-flex rounded-lg bg-[#F2F0EB] p-1">
                  {CAPTION_OPTIONS.map((opt) => (
                    <button
                      key={opt.id}
                      type="button"
                      onClick={() =>
                        onUpdateProject((prev) => ({
                          ...prev,
                          captionMode: opt.id,
                          updatedAt: Date.now(),
                        }))
                      }
                      className={`rounded-md px-2.5 py-1 text-xs font-medium transition-colors whitespace-nowrap shrink-0 cursor-pointer ${
                        project.captionMode === opt.id
                          ? 'bg-white text-[#18181B] shadow-xs'
                          : 'text-[#57534E] hover:text-[#18181B]'
                      }`}
                    >
                      {opt.label}
                    </button>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Multi-Mood Acoustic Storybook Act Score (Lyria) */}
      <section className="rounded-2xl border border-[#E4E1DA] bg-white p-6 space-y-5">
        <div className="flex flex-wrap items-start justify-between gap-4 border-b border-[#E4E1DA] pb-5">
          <div className="space-y-1">
            <div className="flex items-center gap-3">
              <h2 className="font-display text-xl font-semibold text-[#18181B]">
                Acoustic Act Soundtrack (Multi-Mood)
              </h2>
              {allActiveCuesReady && (
                <span className="inline-flex items-center gap-1 text-xs font-medium text-[#2B7A4B]">
                  <Check className="h-3.5 w-3.5" />
                  All {moodCueCounts.total} cues ready
                </span>
              )}
            </div>
            <p className="text-xs text-[#57534E]">
              Compose mood-matched Lyria chamber cues for each emotional act. Live playback and exported `.mp4` / `.webm` films crossfade smoothly between moods as scenes shift, and duck automatically beneath narration.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-4">
            <label className="flex items-center gap-2.5 text-xs text-[#57534E]">
              <Volume2 className="h-4 w-4" />
              <span>Music level</span>
              <input
                type="range"
                min={0.05}
                max={0.65}
                step={0.05}
                value={project.musicVolume}
                onChange={(e) =>
                  onUpdateProject((prev) => ({
                    ...prev,
                    musicVolume: Number(e.target.value),
                    updatedAt: Date.now(),
                  }))
                }
                className="w-24 accent-[#D63A2A] cursor-pointer"
              />
              <span className="font-mono tabular-nums w-8">
                {Math.round(project.musicVolume * 100)}%
              </span>
            </label>

            {isBatchMusic ? (
              <button
                type="button"
                onClick={() => musicAbortRef.current?.abort()}
                className="inline-flex items-center gap-1.5 rounded-lg border border-[#D63A2A] bg-white px-4 py-2 text-xs font-medium text-[#D63A2A] whitespace-nowrap shrink-0 cursor-pointer"
              >
                <Square className="h-3.5 w-3.5" />
                Stop Composing
              </button>
            ) : (
              <button
                type="button"
                disabled={anyCueGenerating}
                onClick={() => handleBatchComposeMoodCues(!allActiveCuesReady)}
                className="inline-flex items-center gap-2 rounded-lg bg-[#18181B] px-4 py-2 text-xs font-medium text-white hover:bg-[#D63A2A] disabled:opacity-50 whitespace-nowrap shrink-0 cursor-pointer"
              >
                <Music className="h-3.5 w-3.5" />
                {allActiveCuesReady
                  ? `Re-compose All ${activeMoods.length} Cues`
                  : `Compose Missing Act Cues (${moodCueCounts.total - moodCueCounts.ready})`}
              </button>
            )}
          </div>
        </div>

        {/* Per-Mood Cue Rows */}
        <div className="divide-y divide-[#E4E1DA]">
          {activeMoods.map((mood) => {
            const meta = MUSIC_MOOD_META[mood];
            const track = getMoodCueTrack(project, mood);
            const isComposingThis = track.status === 'generating';
            const assignedScenes = project.scenes
              .filter((s) => getSceneMusicMood(s) === mood)
              .map((s) => String(s.index).padStart(2, '0'));

            return (
              <div key={mood} className="py-5 first:pt-1 last:pb-1 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="space-y-0.5">
                    <div className="flex flex-wrap items-center gap-2 text-xs">
                      <span className="font-display text-base font-semibold text-[#18181B]">
                        {meta.label}
                      </span>
                      <span className="text-[#57534E]" aria-hidden="true">
                        ·
                      </span>
                      <span className="font-mono text-[#57534E] tabular-nums">
                        {assignedScenes.length === 1
                          ? `Scene ${assignedScenes[0]}`
                          : `Scenes ${assignedScenes.join(', ')}`}
                      </span>
                      {track.audio && (
                        <>
                          <span className="text-[#57534E]" aria-hidden="true">
                            ·
                          </span>
                          <span className="inline-flex items-center gap-1 font-medium text-[#2B7A4B]">
                            <Check className="h-3.5 w-3.5" />
                            Cue ready
                          </span>
                        </>
                      )}
                    </div>
                    <p className="text-xs text-[#57534E]">{meta.description}</p>
                  </div>

                  <button
                    type="button"
                    disabled={isComposingThis || isBatchMusic || !track.prompt.trim()}
                    onClick={() => handleGenerateMoodCue(mood)}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-[#E4E1DA] bg-white px-3.5 py-1.5 text-xs font-medium text-[#18181B] hover:bg-[#F2F0EB] disabled:opacity-40 whitespace-nowrap shrink-0 cursor-pointer"
                  >
                    {isComposingThis ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin text-[#D63A2A]" />
                    ) : (
                      <RefreshCw className="h-3.5 w-3.5" />
                    )}
                    {isComposingThis
                      ? 'Composing...'
                      : track.audio
                        ? 'Re-compose Cue'
                        : 'Compose Cue'}
                  </button>
                </div>

                <textarea
                  rows={2}
                  value={track.prompt}
                  aria-label={`${meta.label} instrumentation prompt`}
                  onChange={(e) => updateMoodCue(mood, { prompt: e.target.value })}
                  className="w-full rounded-lg border border-[#E4E1DA] bg-[#FAFAF8] px-3 py-2 text-xs leading-relaxed text-[#18181B] focus:border-[#18181B] focus:bg-white focus:outline-none"
                />

                {track.audio && (
                  <audio controls loop src={track.audio} className="h-9 w-full max-w-md" />
                )}

                {track.error && (
                  <div className="rounded-lg border border-[#D63A2A]/30 bg-[#D63A2A]/5 px-3.5 py-2 text-xs text-[#D63A2A]">
                    {track.error}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </section>

      {/* Interactive Scene Reel Strip */}
      <section className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="font-display text-lg font-semibold text-[#18181B]">Scene Reel</h2>
          {(illustratedCount < project.scenes.length || voicedCount < project.scenes.length) && (
            <div className="flex items-center gap-3 text-xs text-[#57534E]">
              {illustratedCount < project.scenes.length && (
                <button
                  type="button"
                  onClick={() => onJumpToStage('keyframes')}
                  className="underline hover:text-[#18181B] cursor-pointer"
                >
                  Generate remaining {project.scenes.length - illustratedCount} illustrations
                </button>
              )}
              {voicedCount < project.scenes.length && (
                <button
                  type="button"
                  onClick={() => onJumpToStage('story')}
                  className="underline hover:text-[#18181B] cursor-pointer"
                >
                  Record missing voiceovers
                </button>
              )}
            </div>
          )}
        </div>

        <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-5">
          {timeline.segments.map((seg, idx) => {
            const isCurrent = !isInTitleCard && !isInEndCard && idx === activeSegmentIndex;
            const modeLabel =
              seg.scene.motionMode === 'ai-video' && seg.scene.videoClipUrl
                ? 'AI Video'
                : '2D Cutout';
            const moodShort = MUSIC_MOOD_META[getSceneMusicMood(seg.scene)].shortLabel;
            return (
              <button
                key={seg.scene.id}
                type="button"
                onClick={() => jumpToScene(idx)}
                className={`overflow-hidden rounded-xl border bg-white text-left transition-colors cursor-pointer ${
                  isCurrent ? 'border-[#D63A2A]' : 'border-[#E4E1DA] hover:border-[#18181B]/30'
                }`}
              >
                <div className="aspect-video w-full overflow-hidden border-b border-[#E4E1DA] bg-[#F2F0EB] flex items-center justify-center">
                  {seg.scene.keyframeImage ? (
                    <img
                      src={seg.scene.keyframeImage}
                      alt={seg.scene.title}
                      referrerPolicy="no-referrer"
                      className="h-full w-full object-cover"
                    />
                  ) : (
                    <span className="font-mono text-xs text-[#57534E]">Plate 0{seg.scene.index}</span>
                  )}
                </div>
                <div className="p-3 space-y-0.5">
                  <p className="font-mono text-[11px] text-[#57534E] tabular-nums">
                    {String(seg.scene.index).padStart(2, '0')} · {modeLabel} · {Math.round(seg.duration)}s · {moodShort}
                  </p>
                  <p className="text-xs font-medium text-[#18181B] truncate">{seg.scene.title}</p>
                </div>
              </button>
            );
          })}
        </div>
      </section>
    </div>
  );
}
