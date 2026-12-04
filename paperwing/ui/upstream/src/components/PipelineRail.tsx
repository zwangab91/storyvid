import {
  Check,
  ChevronDown,
  CloudUpload,
  ExternalLink,
  FolderOpen,
  Loader2,
  Pencil,
  RotateCcw,
  Zap,
} from 'lucide-react';
import { useEffect, useState } from 'react';
import type { StageId, StoryProject } from '../types/studio';
import { getDefaultArchiveRef, sanitizeArchiveSegment } from '../utils/audioLocales';
import { GoogleSignInButton } from './GoogleSignInButton';

export interface DriveSyncUiState {
  status: 'idle' | 'planning' | 'syncing' | 'synced' | 'error';
  message?: string;
  progressText?: string;
  lastSyncedAt?: number;
  folderUrl?: string;
}

interface PipelineRailProps {
  projects: StoryProject[];
  activeProject: StoryProject;
  activeStage: StageId;
  isAutoRunning?: boolean;
  hasUnsavedChanges?: boolean;
  googleUser?: { email?: string | null; displayName?: string | null } | null;
  isGoogleConnected?: boolean;
  isGoogleSigningIn?: boolean;
  googleAuthError?: string | null;
  driveSyncState?: DriveSyncUiState;
  onSelectProject: (projectId: string) => void;
  onSelectStage: (stage: StageId) => void;
  onResetPilot: (projectId: string) => void;
  onUpdateArchiveTarget: (series: string, projectSlug: string) => void;
  onOpenArchiveModal: () => void;
  onGoogleSignIn?: () => void;
  onGoogleSignOut?: () => void;
  onSyncToDrive?: () => void;
}

function formatSyncTime(ts?: number): string {
  if (!ts) return '';
  try {
    return new Date(ts).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  } catch {
    return '';
  }
}

export function PipelineRail({
  projects,
  activeProject,
  activeStage,
  isAutoRunning = false,
  hasUnsavedChanges = false,
  googleUser = null,
  isGoogleConnected = false,
  isGoogleSigningIn = false,
  googleAuthError = null,
  driveSyncState,
  onSelectProject,
  onSelectStage,
  onResetPilot,
  onUpdateArchiveTarget,
  onOpenArchiveModal,
  onGoogleSignIn,
  onGoogleSignOut,
  onSyncToDrive,
}: PipelineRailProps) {
  const archiveRef = getDefaultArchiveRef(activeProject);
  const [isEditingFolder, setIsEditingFolder] = useState(false);
  const [seriesDraft, setSeriesDraft] = useState(archiveRef.series);
  const [projectDraft, setProjectDraft] = useState(archiveRef.project);

  useEffect(() => {
    setSeriesDraft(archiveRef.series);
    setProjectDraft(archiveRef.project);
    setIsEditingFolder(false);
  }, [activeProject.id, archiveRef.series, archiveRef.project]);

  const totalScenes = activeProject.scenes.length;
  const keyframesReady = activeProject.scenes.filter((s) => Boolean(s.keyframeImage)).length;
  const videosReady = activeProject.scenes.filter((s) => Boolean(s.videoClipUrl)).length;
  const voicesReady = activeProject.scenes.filter((s) => Boolean(s.narrationAudio)).length;
  const castChars = activeProject.characters ?? [];
  const readyCastSheets = castChars.filter((c) => Boolean(c.referenceSheetImage)).length;
  const hasRefSheet =
    castChars.length > 0
      ? readyCastSheets === castChars.length
      : Boolean(activeProject.referenceSheetImage);

  const stages: Array<{
    id: StageId;
    num: string;
    label: string;
    metric: string;
    complete: boolean;
  }> = [
    {
      id: 'story',
      num: '01',
      label: 'Story & Voice',
      metric: voicesReady > 0 ? `${voicesReady}/${totalScenes}v` : `${totalScenes} beats`,
      complete: totalScenes > 0 && voicesReady === totalScenes,
    },
    {
      id: 'style',
      num: '02',
      label: 'Collage Style',
      metric:
        castChars.length > 0
          ? `${readyCastSheets}/${castChars.length} cast`
          : hasRefSheet
            ? 'Sheet ready'
            : 'Editable',
      complete: hasRefSheet,
    },
    {
      id: 'keyframes',
      num: '03',
      label: 'Scene Keyframes',
      metric: `${keyframesReady}/${totalScenes}`,
      complete: totalScenes > 0 && keyframesReady === totalScenes,
    },
    {
      id: 'motion',
      num: '04',
      label: 'AI Animation',
      metric: `${videosReady}/${totalScenes} clips`,
      complete: totalScenes > 0 && videosReady === totalScenes,
    },
    {
      id: 'screening',
      num: '05',
      label: 'Screening & Mix',
      metric: keyframesReady > 0 ? 'Playable' : 'Draft',
      complete:
        totalScenes > 0 && keyframesReady === totalScenes && voicesReady === totalScenes,
    },
  ];

  const allManualComplete = stages.every((s) => s.complete);
  const isDriveBusy =
    driveSyncState?.status === 'planning' || driveSyncState?.status === 'syncing';
  const lastDriveSyncAt = driveSyncState?.lastSyncedAt || archiveRef.lastSyncedAt;

  const commitFolderEdit = () => {
    const cleanSeries = sanitizeArchiveSegment(seriesDraft, 'custom');
    const cleanProject = sanitizeArchiveSegment(projectDraft, 'story');
    setSeriesDraft(cleanSeries);
    setProjectDraft(cleanProject);
    onUpdateArchiveTarget(cleanSeries, cleanProject);
    setIsEditingFolder(false);
  };

  const cancelFolderEdit = () => {
    setSeriesDraft(archiveRef.series);
    setProjectDraft(archiveRef.project);
    setIsEditingFolder(false);
  };

  return (
    <aside className="w-full lg:w-[260px] shrink-0 border-b lg:border-b-0 lg:border-r border-[#E4E1DA] bg-[#F2F0EB]/60 p-5 space-y-6">
      {/* Story selector */}
      <div className="space-y-2">
        <label
          htmlFor="active-story-select"
          className="block text-xs font-medium text-[#57534E]"
        >
          Active Story
        </label>
        <div className="relative">
          <select
            id="active-story-select"
            value={activeProject.id}
            onChange={(e) => onSelectProject(e.target.value)}
            className="w-full appearance-none rounded-lg border border-[#E4E1DA] bg-white py-2.5 pl-3 pr-9 text-sm font-medium text-[#18181B] focus:border-[#18181B] focus:outline-none cursor-pointer"
          >
            <optgroup label="Pilot Benchmark Stories">
              {projects
                .filter((p) => p.isPilot)
                .map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.nativeTitle === p.title ? p.title : `${p.nativeTitle} (${p.title})`}
                  </option>
                ))}
            </optgroup>
            {projects.some((p) => !p.isPilot) && (
              <optgroup label="Custom Stories">
                {projects
                  .filter((p) => !p.isPilot)
                  .map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.nativeTitle}
                    </option>
                  ))}
              </optgroup>
            )}
          </select>
          <ChevronDown className="pointer-events-none absolute right-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-[#57534E]" />
        </div>
        <p className="text-xs text-[#57534E] tabular-nums">
          {activeProject.language === 'zh' ? 'Mandarin Chinese' : 'English'} · 16:9 Collage
        </p>
      </div>

      {/* Pipeline navigation */}
      <nav className="space-y-1" aria-label="Pipeline stages">
        {/* 1-Click Auto Produce tab */}
        <div className="pb-2 mb-2 border-b border-[#E4E1DA]">
          <button
            type="button"
            onClick={() => onSelectStage('auto')}
            className={`w-full flex items-center justify-between gap-2 rounded-lg px-3 py-2.5 text-left transition-colors duration-150 cursor-pointer focus-visible:outline-2 focus-visible:outline-[#D63A2A] ${
              activeStage === 'auto'
                ? 'bg-white text-[#18181B] border border-[#E4E1DA]'
                : 'text-[#57534E] hover:bg-white/60 hover:text-[#18181B] border border-transparent'
            }`}
          >
            <div className="flex items-center gap-2.5 min-w-0">
              {isAutoRunning ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin text-[#D63A2A] shrink-0" />
              ) : (
                <Zap
                  className={`h-3.5 w-3.5 shrink-0 ${
                    activeStage === 'auto' ? 'text-[#D63A2A]' : 'text-[#57534E]'
                  }`}
                />
              )}
              <span className="text-sm font-medium truncate">Auto Produce</span>
            </div>

            <div className="flex items-center gap-1.5 shrink-0">
              <span
                className={`font-mono text-[11px] tabular-nums ${
                  isAutoRunning ? 'text-[#D63A2A] font-medium' : 'text-[#57534E]'
                }`}
              >
                {isAutoRunning ? 'Running' : '1-Click'}
              </span>
              {!isAutoRunning && allManualComplete && (
                <Check className="h-3.5 w-3.5 text-[#2B7A4B]" aria-label="Completed" />
              )}
            </div>
          </button>
        </div>

        {stages.map((stage) => {
          const isActive = activeStage === stage.id;
          return (
            <button
              key={stage.id}
              type="button"
              onClick={() => onSelectStage(stage.id)}
              className={`w-full flex items-center justify-between gap-2 rounded-lg px-3 py-2.5 text-left transition-colors duration-150 cursor-pointer focus-visible:outline-2 focus-visible:outline-[#D63A2A] ${
                isActive
                  ? 'bg-white text-[#18181B] border border-[#E4E1DA]'
                  : 'text-[#57534E] hover:bg-white/60 hover:text-[#18181B] border border-transparent'
              }`}
            >
              <div className="flex items-center gap-2.5 min-w-0">
                <span
                  className={`font-mono text-xs tabular-nums ${
                    isActive ? 'text-[#D63A2A] font-medium' : 'text-[#57534E]'
                  }`}
                >
                  {stage.num}
                </span>
                <span className="text-sm font-medium truncate">{stage.label}</span>
              </div>

              <div className="flex items-center gap-1.5 shrink-0">
                <span className="font-mono text-[11px] text-[#57534E] tabular-nums">
                  {stage.metric}
                </span>
                {stage.complete && (
                  <Check className="h-3.5 w-3.5 text-[#2B7A4B]" aria-label="Completed" />
                )}
              </div>
            </button>
          );
        })}
      </nav>

      {/* Painted tissue palette summary */}
      <div className="space-y-2.5 pt-4 border-t border-[#E4E1DA]">
        <div className="text-xs font-medium text-[#57534E]">Paper Swatch Palette</div>
        <div className="grid grid-cols-5 gap-1.5">
          {activeProject.styleProfile.palette.slice(0, 5).map((swatch) => (
            <div
              key={swatch.name}
              title={`${swatch.name} (${swatch.hex}) — ${swatch.usage}`}
              className="h-6 rounded border border-black/10"
              style={{ backgroundColor: swatch.hex }}
            />
          ))}
        </div>
      </div>

      {/* Google Drive Cloud Archive */}
      <div className="space-y-2.5 pt-4 border-t border-[#E4E1DA]">
        <div className="flex items-center justify-between gap-2">
          <span className="text-xs font-medium text-[#57534E]">Google Drive</span>
          {hasUnsavedChanges && !isDriveBusy ? (
            <span className="font-mono text-[11px] font-medium text-[#D63A2A]">
              Unsynced edits
            </span>
          ) : (
            isGoogleConnected &&
            onGoogleSignOut && (
              <button
                type="button"
                onClick={onGoogleSignOut}
                className="text-[11px] font-medium text-[#57534E] hover:text-[#18181B] cursor-pointer"
              >
                Sign out
              </button>
            )
          )}
        </div>

        {/* Control 1: Destination folder display & inline editor */}
        {!isEditingFolder ? (
          <button
            type="button"
            disabled={isDriveBusy}
            onClick={() => setIsEditingFolder(true)}
            title="Edit Google Drive destination folder for this story"
            className="group w-full rounded-lg border border-[#E4E1DA] bg-white px-2.5 py-2 text-left hover:border-[#18181B]/40 disabled:opacity-50 transition-colors cursor-pointer"
          >
            <div className="flex items-center justify-between gap-1.5">
              <span className="font-mono text-[10px] text-[#57534E] leading-tight">
                My Drive / Paperwing Studio /
              </span>
              <Pencil className="h-3 w-3 shrink-0 text-[#57534E] group-hover:text-[#18181B]" />
            </div>
            <div className="mt-0.5 font-mono text-[11px] font-medium text-[#18181B] break-all leading-snug">
              {archiveRef.series} / {archiveRef.project}
            </div>
          </button>
        ) : (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              commitFolderEdit();
            }}
            onKeyDown={(e) => {
              if (e.key === 'Escape') cancelFolderEdit();
            }}
            className="rounded-lg border border-[#18181B]/30 bg-white p-2.5 space-y-2"
          >
            <p className="font-mono text-[10px] text-[#57534E]">
              My Drive / Paperwing Studio /
            </p>
            <div className="space-y-1.5">
              <div>
                <label
                  htmlFor="rail-drive-series"
                  className="block text-[10px] font-medium text-[#57534E] mb-0.5"
                >
                  Series Folder
                </label>
                <input
                  id="rail-drive-series"
                  type="text"
                  value={seriesDraft}
                  onChange={(e) => setSeriesDraft(e.target.value)}
                  placeholder="shanhaijing"
                  className="w-full rounded border border-[#E4E1DA] bg-[#FAFAF8] px-2 py-1 font-mono text-[11px] text-[#18181B] focus:border-[#18181B] focus:bg-white focus:outline-none"
                />
              </div>
              <div>
                <label
                  htmlFor="rail-drive-project"
                  className="block text-[10px] font-medium text-[#57534E] mb-0.5"
                >
                  Story Folder
                </label>
                <input
                  id="rail-drive-project"
                  type="text"
                  value={projectDraft}
                  onChange={(e) => setProjectDraft(e.target.value)}
                  placeholder="kuafu"
                  autoFocus
                  className="w-full rounded border border-[#E4E1DA] bg-[#FAFAF8] px-2 py-1 font-mono text-[11px] text-[#18181B] focus:border-[#18181B] focus:bg-white focus:outline-none"
                />
              </div>
            </div>
            <div className="flex items-center justify-end gap-1.5 pt-0.5">
              <button
                type="button"
                onClick={cancelFolderEdit}
                className="rounded border border-[#E4E1DA] bg-white px-2 py-1 text-[11px] font-medium text-[#57534E] hover:bg-[#F2F0EB] hover:text-[#18181B] cursor-pointer"
              >
                Cancel
              </button>
              <button
                type="submit"
                className="rounded bg-[#18181B] px-2.5 py-1 text-[11px] font-medium text-white hover:bg-[#27272A] cursor-pointer"
              >
                Save Folder
              </button>
            </div>
          </form>
        )}

        {!isGoogleConnected ? (
          <div className="space-y-2">
            <GoogleSignInButton
              compact
              onClick={() => onGoogleSignIn?.()}
              isLoading={isGoogleSigningIn}
            />
            <p className="text-[11px] text-[#57534E] leading-snug">
              Sign in to sync or browse your cloud archives in Google Drive.
            </p>
            {googleAuthError && (
              <p className="text-[11px] text-[#D63A2A] leading-snug">{googleAuthError}</p>
            )}
          </div>
        ) : (
          <div className="space-y-2">
            {googleUser?.email && (
              <div className="flex items-center justify-between gap-2">
                <p
                  className="font-mono text-[11px] text-[#57534E] truncate"
                  title={googleUser.email}
                >
                  {googleUser.email}
                </p>
                {hasUnsavedChanges && !isDriveBusy && onGoogleSignOut && (
                  <button
                    type="button"
                    onClick={onGoogleSignOut}
                    className="text-[11px] font-medium text-[#57534E] hover:text-[#18181B] shrink-0 cursor-pointer"
                  >
                    Sign out
                  </button>
                )}
              </div>
            )}

            {/* Controls 2 & 3: Sync (execute sync) & Browse (Drive library) */}
            <div className="grid grid-cols-2 gap-1.5">
              <button
                type="button"
                disabled={isDriveBusy}
                onClick={() => onSyncToDrive?.()}
                title="Unchanged files are skipped by SHA-256 hash. Whenever an existing keyframe, clip, voice track, render, or manuscript is updated in the same folder, its prior take is copied into a sibling _history/ folder in Drive first (accumulating v001, v002, ...)."
                className={`inline-flex items-center justify-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-medium disabled:opacity-50 disabled:cursor-not-allowed whitespace-nowrap cursor-pointer transition-colors ${
                  hasUnsavedChanges
                    ? 'border-[#D63A2A] bg-[#D63A2A] text-white hover:bg-[#B92E20]'
                    : 'border-[#E4E1DA] bg-white text-[#18181B] hover:bg-[#FAFAF8]'
                }`}
              >
                {isDriveBusy ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <CloudUpload
                    className={`h-3.5 w-3.5 ${
                      hasUnsavedChanges ? 'text-white' : 'text-[#D63A2A]'
                    }`}
                  />
                )}
                Sync
              </button>

              <button
                type="button"
                onClick={onOpenArchiveModal}
                title="Browse Google Drive library: load saved projects, open folders, inspect/restore _history/, or lock Golden Masters"
                className="inline-flex items-center justify-center gap-1.5 rounded-lg border border-[#E4E1DA] bg-white px-2.5 py-1.5 text-xs font-medium text-[#18181B] hover:bg-[#FAFAF8] whitespace-nowrap cursor-pointer"
              >
                <FolderOpen className="h-3.5 w-3.5 text-[#57534E]" />
                Browse
              </button>
            </div>

            {isDriveBusy && driveSyncState?.progressText && (
              <p className="font-mono text-[11px] text-[#57534E] truncate tabular-nums">
                {driveSyncState.progressText}
              </p>
            )}

            {driveSyncState?.status === 'error' && driveSyncState.message && (
              <p className="text-[11px] text-[#D63A2A] leading-snug">{driveSyncState.message}</p>
            )}

            {!isDriveBusy &&
              driveSyncState?.status !== 'error' &&
              (driveSyncState?.status === 'synced' || lastDriveSyncAt) && (
                <div className="flex items-center justify-between gap-2 font-mono text-[11px] tabular-nums">
                  <span className="text-[#2B7A4B] truncate">
                    {driveSyncState?.message ||
                      (lastDriveSyncAt ? `Synced · ${formatSyncTime(lastDriveSyncAt)}` : 'Synced')}
                  </span>
                  {driveSyncState?.folderUrl && (
                    <a
                      href={driveSyncState.folderUrl}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1 text-[#D63A2A] hover:underline shrink-0"
                    >
                      Open
                      <ExternalLink className="h-3 w-3" />
                    </a>
                  )}
                </div>
              )}
          </div>
        )}

        {activeProject.isPilot && (
          <button
            type="button"
            onClick={() => onResetPilot(activeProject.id)}
            className="mt-1 inline-flex items-center gap-1.5 text-xs text-[#57534E] hover:text-[#18181B] transition-colors cursor-pointer"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            Reset pilot template
          </button>
        )}
      </div>
    </aside>
  );
}
