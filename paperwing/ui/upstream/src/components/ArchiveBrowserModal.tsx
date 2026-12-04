import {
  Cloud,
  CloudDownload,
  ExternalLink,
  History,
  Loader2,
  Lock,
  RefreshCw,
  RotateCcw,
  Unlock,
  X,
} from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import type { StoryProject } from '../types/studio';
import {
  DriveAuthExpiredError,
  listDriveArchives,
  listDriveHistory,
  loadProjectFromDrive,
  restoreDriveTake,
  setDriveArchiveLock,
  type DriveArchiveSummary,
  type DriveHistoryTake,
} from '../utils/googleDriveArchive';
import type { DriveConfirmationRequest } from './DriveConfirmModal';
import { GoogleSignInButton } from './GoogleSignInButton';

interface ArchiveBrowserModalProps {
  isOpen: boolean;
  isGoogleConnected: boolean;
  googleUserEmail?: string | null;
  googleAccessToken: string | null;
  isGoogleSigningIn?: boolean;
  googleAuthError?: string | null;
  driveRefreshTrigger?: number;
  onClose: () => void;
  onLoadedProject: (loaded: StoryProject) => void;
  onGoogleSignIn: () => void;
  onGoogleSignOut: () => void;
  onRequestDriveConfirm: (
    request: DriveConfirmationRequest,
    action: () => Promise<void>
  ) => void;
  onDriveAuthExpired: (message?: string) => void;
}

function formatBytes(bytes: number): string {
  if (bytes >= 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  if (bytes >= 1024) return `${Math.round(bytes / 1024)} KB`;
  return `${bytes} B`;
}

function formatTimestamp(ts: number): string {
  try {
    return new Date(ts).toLocaleString([], {
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
  } catch {
    return '';
  }
}

export function ArchiveBrowserModal({
  isOpen,
  isGoogleConnected,
  googleUserEmail,
  googleAccessToken,
  isGoogleSigningIn = false,
  googleAuthError = null,
  driveRefreshTrigger = 0,
  onClose,
  onLoadedProject,
  onGoogleSignIn,
  onGoogleSignOut,
  onRequestDriveConfirm,
  onDriveAuthExpired,
}: ArchiveBrowserModalProps) {
  const [driveArchives, setDriveArchives] = useState<DriveArchiveSummary[]>([]);
  const [isLoadingDriveList, setIsLoadingDriveList] = useState(false);
  const [driveError, setDriveError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [loadingDriveKey, setLoadingDriveKey] = useState<string | null>(null);
  const [driveLoadProgress, setDriveLoadProgress] = useState<string>('');
  const [expandedDriveHistoryId, setExpandedDriveHistoryId] = useState<string | null>(null);
  const [driveHistoryByFolder, setDriveHistoryByFolder] = useState<
    Record<string, DriveHistoryTake[]>
  >({});
  const [loadingDriveHistoryId, setLoadingDriveHistoryId] = useState<string | null>(null);

  const refreshDriveList = useCallback(async () => {
    if (!googleAccessToken) {
      setDriveArchives([]);
      return;
    }
    setIsLoadingDriveList(true);
    setDriveError(null);
    try {
      const list = await listDriveArchives(googleAccessToken);
      setDriveArchives(list);
    } catch (err) {
      if (err instanceof DriveAuthExpiredError) {
        onDriveAuthExpired(err.message);
      }
      setDriveError(err instanceof Error ? err.message : 'Failed to list Google Drive archives.');
    } finally {
      setIsLoadingDriveList(false);
    }
  }, [googleAccessToken, onDriveAuthExpired]);

  useEffect(() => {
    if (!isOpen) return;
    setNotice(null);
    setDriveError(null);
  }, [isOpen]);

  useEffect(() => {
    if (!isOpen || !isGoogleConnected || !googleAccessToken) {
      if (!isGoogleConnected) setDriveArchives([]);
      return;
    }
    void refreshDriveList();
  }, [isOpen, isGoogleConnected, googleAccessToken, driveRefreshTrigger, refreshDriveList]);

  if (!isOpen) return null;

  const handleLoadDriveArchive = async (arc: DriveArchiveSummary) => {
    if (!googleAccessToken) return;
    setLoadingDriveKey(arc.archiveKey);
    setDriveLoadProgress(`Connecting to ${arc.archiveKey}...`);
    setDriveError(null);
    try {
      const loaded = await loadProjectFromDrive({
        token: googleAccessToken,
        archive: arc,
        onProgress: (text) => setDriveLoadProgress(text),
      });
      onLoadedProject(loaded);
      onClose();
    } catch (err) {
      if (err instanceof DriveAuthExpiredError) {
        onDriveAuthExpired(err.message);
      }
      setDriveError(
        err instanceof Error ? err.message : 'Failed to load project from Google Drive.'
      );
    } finally {
      setLoadingDriveKey(null);
      setDriveLoadProgress('');
    }
  };

  const handleToggleDriveHistory = async (arc: DriveArchiveSummary) => {
    if (!googleAccessToken) return;
    if (expandedDriveHistoryId === arc.folderId) {
      setExpandedDriveHistoryId(null);
      return;
    }
    setExpandedDriveHistoryId(arc.folderId);
    setLoadingDriveHistoryId(arc.folderId);
    setDriveError(null);
    try {
      const takes = await listDriveHistory(googleAccessToken, arc.folderId);
      setDriveHistoryByFolder((prev) => ({ ...prev, [arc.folderId]: takes }));
    } catch (err) {
      if (err instanceof DriveAuthExpiredError) {
        onDriveAuthExpired(err.message);
      }
      setDriveError(err instanceof Error ? err.message : 'Failed to load Google Drive history.');
    } finally {
      setLoadingDriveHistoryId(null);
    }
  };

  const handleConfirmDriveLockToggle = (arc: DriveArchiveSummary) => {
    if (!googleAccessToken) return;
    const nextLocked = !arc.locked;
    onRequestDriveConfirm(
      {
        title: nextLocked
          ? 'Lock Google Drive Archive as Golden Master?'
          : 'Unlock Google Drive Archive?',
        destinationPath: `My Drive / Paperwing Studio / ${arc.series} / ${arc.project}`,
        description: nextLocked
          ? 'This updates project_manifest.json in Google Drive to mark this folder read-only, preventing future accidental overwrites.'
          : 'This updates project_manifest.json in Google Drive so future syncs can update files in this folder.',
        details: [
          `File updated: project_manifest.json`,
          `New lock state: ${nextLocked ? 'Locked (Golden Master)' : 'Unlocked (Editable)'}`,
        ],
        confirmLabel: nextLocked ? 'Lock in Drive' : 'Unlock in Drive',
        tone: 'caution',
      },
      async () => {
        await setDriveArchiveLock({
          token: googleAccessToken,
          projectFolderId: arc.folderId,
          locked: nextLocked,
        });
        await refreshDriveList();
        setNotice(
          nextLocked
            ? `Locked ${arc.archiveKey} in Google Drive.`
            : `Unlocked ${arc.archiveKey} in Google Drive.`
        );
      }
    );
  };

  const handleConfirmDriveRestoreTake = (arc: DriveArchiveSummary, take: DriveHistoryTake) => {
    if (!googleAccessToken) return;
    onRequestDriveConfirm(
      {
        title: `Restore ${take.version} in Google Drive?`,
        destinationPath: `My Drive / Paperwing Studio / ${arc.series} / ${arc.project} / ${take.activeRelPath}`,
        description: `This will replace the active "${take.fileName}" in Google Drive with archived take ${take.version}. Before overwriting, the current active file will automatically be copied into _history/.`,
        details: [
          `Restoring from: ${take.historyRelPath}`,
          `Target active file: ${take.activeRelPath}`,
          `Size: ${formatBytes(take.sizeBytes)}`,
        ],
        confirmLabel: 'Confirm & Restore in Drive',
        tone: 'caution',
      },
      async () => {
        await restoreDriveTake({
          token: googleAccessToken,
          take,
        });
        const updatedTakes = await listDriveHistory(googleAccessToken, arc.folderId);
        setDriveHistoryByFolder((prev) => ({ ...prev, [arc.folderId]: updatedTakes }));
        setNotice(
          `Restored ${take.version} of ${take.fileName} in Google Drive (previous active take saved to _history/).`
        );
      }
    );
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4 backdrop-blur-[2px]"
      role="dialog"
      aria-modal="true"
      aria-labelledby="studio-archive-heading"
    >
      <div className="flex max-h-[90vh] w-full max-w-3xl flex-col rounded-2xl border border-[#E4E1DA] bg-[#FAFAF8] shadow-xl">
        <div className="flex items-center justify-between border-b border-[#E4E1DA] px-6 py-4">
          <div className="space-y-0.5">
            <h2
              id="studio-archive-heading"
              className="font-display text-xl font-semibold text-[#18181B]"
            >
              Google Drive Library
            </h2>
            <p className="font-mono text-xs text-[#57534E]">
              My Drive / Paperwing Studio
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-[#57534E] hover:bg-[#F2F0EB] hover:text-[#18181B] cursor-pointer"
            aria-label="Close Google Drive library"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-6 space-y-5">
          {(driveError || googleAuthError) && (
            <div className="rounded-lg border border-[#D63A2A]/30 bg-[#D63A2A]/5 px-3.5 py-2.5 text-xs text-[#D63A2A]">
              {driveError || googleAuthError}
            </div>
          )}
          {notice && (
            <div className="rounded-lg border border-[#2B7A4B]/30 bg-[#2B7A4B]/5 px-3.5 py-2.5 text-xs text-[#2B7A4B]">
              {notice}
            </div>
          )}

          {/* Google Drive Cloud Archives */}
          <section className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Cloud className="h-4 w-4 text-[#D63A2A]" />
                <h3 className="text-sm font-semibold text-[#18181B]">
                  Saved Productions
                  {isGoogleConnected ? ` (${driveArchives.length})` : ''}
                </h3>
              </div>
              {isGoogleConnected && (
                <div className="flex items-center gap-3">
                  {googleUserEmail && (
                    <span className="font-mono text-[11px] text-[#57534E] hidden sm:inline">
                      {googleUserEmail}
                    </span>
                  )}
                  <button
                    type="button"
                    disabled={isLoadingDriveList}
                    onClick={() => void refreshDriveList()}
                    className="inline-flex items-center gap-1 text-xs font-medium text-[#57534E] hover:text-[#18181B] cursor-pointer"
                  >
                    <RefreshCw
                      className={`h-3.5 w-3.5 ${isLoadingDriveList ? 'animate-spin' : ''}`}
                    />
                    Refresh
                  </button>
                  <button
                    type="button"
                    onClick={onGoogleSignOut}
                    className="text-xs font-medium text-[#57534E] hover:text-[#18181B] cursor-pointer"
                  >
                    Sign out
                  </button>
                </div>
              )}
            </div>

            {driveLoadProgress && (
              <div className="flex items-center gap-2 rounded-lg border border-[#E4E1DA] bg-white px-3.5 py-2.5 font-mono text-xs text-[#18181B]">
                <Loader2 className="h-3.5 w-3.5 animate-spin text-[#D63A2A] shrink-0" />
                <span className="truncate">{driveLoadProgress}</span>
              </div>
            )}

            {!isGoogleConnected ? (
              <div className="flex flex-col gap-3 rounded-xl border border-[#E4E1DA] bg-white p-4 sm:flex-row sm:items-center sm:justify-between">
                <div className="space-y-1">
                  <p className="text-xs font-medium text-[#18181B]">
                    Permanent cloud library at{' '}
                    <span className="font-mono">My Drive / Paperwing Studio</span>
                  </p>
                  <p className="text-xs text-[#57534E]">
                    Sign in with Google to load saved productions, inspect Drive{' '}
                    <span className="font-mono text-[#18181B]">_history/</span> takes, or lock Golden Masters.
                  </p>
                </div>
                <div className="w-full sm:w-52 shrink-0">
                  <GoogleSignInButton onClick={onGoogleSignIn} isLoading={isGoogleSigningIn} />
                </div>
              </div>
            ) : isLoadingDriveList && driveArchives.length === 0 ? (
              <div className="flex items-center justify-center py-8 text-xs text-[#57534E]">
                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                Scanning My Drive / Paperwing Studio...
              </div>
            ) : driveArchives.length === 0 ? (
              <div className="rounded-xl border border-[#E4E1DA] bg-white px-4 py-5 text-xs text-[#57534E]">
                No productions saved in Google Drive yet. Use the destination folder and{' '}
                <strong className="font-medium text-[#18181B]">Sync</strong> button in the left rail to upload your active story.
              </div>
            ) : (
              <div className="divide-y divide-[#E4E1DA] rounded-xl border border-[#E4E1DA] bg-white">
                {driveArchives.map((arc) => {
                  const isLoadingThis = loadingDriveKey === arc.archiveKey;
                  const isHistOpen = expandedDriveHistoryId === arc.folderId;
                  const takes = driveHistoryByFolder[arc.folderId] || [];
                  const isHistLoading = loadingDriveHistoryId === arc.folderId;
                  return (
                    <div key={arc.folderId} className="p-4 space-y-3">
                      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                        <div className="min-w-0 space-y-0.5">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="font-mono text-[11px] text-[#57534E]">
                              My Drive / Paperwing Studio / {arc.series} / {arc.project}
                            </span>
                            {arc.locked && (
                              <span className="inline-flex items-center gap-1 font-mono text-[11px] font-medium text-[#2B7A4B]">
                                <Lock className="h-3 w-3" />
                                Locked
                              </span>
                            )}
                          </div>
                          <p className="text-sm font-semibold text-[#18181B] truncate">
                            {arc.nativeTitle === arc.title
                              ? arc.title
                              : `${arc.nativeTitle} · ${arc.title}`}
                          </p>
                          <p className="font-mono text-[11px] text-[#57534E] tabular-nums">
                            {arc.sceneCount} scenes · {arc.keyframesReady}/{arc.sceneCount} art ·{' '}
                            {arc.videosReady}/{arc.sceneCount} clips · {arc.characterSheetsReady}/
                            {arc.characterCount} cast · {arc.availableLocales.join('/').toUpperCase()}
                            {arc.updatedAt ? ` · ${formatTimestamp(arc.updatedAt)}` : ''}
                          </p>
                        </div>

                        <div className="flex flex-wrap items-center gap-1.5 shrink-0">
                          <a
                            href={arc.folderUrl}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex items-center gap-1 rounded-lg border border-[#E4E1DA] bg-white px-2.5 py-1.5 text-xs font-medium text-[#18181B] hover:bg-[#F2F0EB] whitespace-nowrap"
                          >
                            Open in Drive
                            <ExternalLink className="h-3 w-3 text-[#57534E]" />
                          </a>
                          <button
                            type="button"
                            onClick={() => void handleToggleDriveHistory(arc)}
                            className="inline-flex items-center gap-1 rounded-lg border border-[#E4E1DA] bg-white px-2.5 py-1.5 text-xs font-medium text-[#18181B] hover:bg-[#F2F0EB] whitespace-nowrap cursor-pointer"
                          >
                            <History className="h-3.5 w-3.5 text-[#57534E]" />
                            History
                          </button>
                          <button
                            type="button"
                            onClick={() => handleConfirmDriveLockToggle(arc)}
                            title={
                              arc.locked
                                ? 'Unlock Golden Master in Google Drive'
                                : 'Lock as Golden Master in Google Drive'
                            }
                            aria-label={
                              arc.locked
                                ? 'Unlock Google Drive archive'
                                : 'Lock Google Drive archive'
                            }
                            className={`inline-flex items-center justify-center rounded-lg border p-1.5 cursor-pointer ${
                              arc.locked
                                ? 'border-[#2B7A4B]/40 bg-[#2B7A4B]/10 text-[#2B7A4B]'
                                : 'border-[#E4E1DA] bg-white text-[#57534E] hover:text-[#18181B]'
                            }`}
                          >
                            {arc.locked ? (
                              <Lock className="h-3.5 w-3.5" />
                            ) : (
                              <Unlock className="h-3.5 w-3.5" />
                            )}
                          </button>
                          <button
                            type="button"
                            disabled={Boolean(loadingDriveKey)}
                            onClick={() => void handleLoadDriveArchive(arc)}
                            className="inline-flex items-center gap-1.5 rounded-lg border border-[#E4E1DA] bg-[#FAFAF8] px-3 py-1.5 text-xs font-medium text-[#18181B] hover:bg-[#F2F0EB] disabled:opacity-50 whitespace-nowrap cursor-pointer"
                          >
                            {isLoadingThis ? (
                              <Loader2 className="h-3.5 w-3.5 animate-spin text-[#D63A2A]" />
                            ) : (
                              <CloudDownload className="h-3.5 w-3.5 text-[#57534E]" />
                            )}
                            {isLoadingThis ? 'Downloading...' : 'Load from Drive'}
                          </button>
                        </div>
                      </div>

                      {isHistOpen && (
                        <div className="rounded-lg border border-[#E4E1DA] bg-[#FAFAF8] p-3 space-y-2">
                          <div className="flex items-center justify-between">
                            <span className="font-mono text-[11px] font-medium text-[#57534E]">
                              Drive _history/ Takes ({takes.length})
                            </span>
                            {isHistLoading && (
                              <Loader2 className="h-3.5 w-3.5 animate-spin text-[#57534E]" />
                            )}
                          </div>
                          {!isHistLoading && takes.length === 0 ? (
                            <p className="text-xs text-[#57534E]">
                              No archived previous takes in this Drive folder yet.
                            </p>
                          ) : (
                            <div className="max-h-44 overflow-y-auto divide-y divide-[#E4E1DA] rounded-lg border border-[#E4E1DA] bg-white">
                              {takes.map((take) => (
                                <div
                                  key={take.fileId}
                                  className="flex flex-col gap-2 px-3 py-2 sm:flex-row sm:items-center sm:justify-between"
                                >
                                  <div className="min-w-0">
                                    <div className="flex items-center gap-2">
                                      <span className="font-mono text-xs font-semibold text-[#D63A2A] tabular-nums">
                                        {take.version}
                                      </span>
                                      <span className="font-mono text-xs text-[#18181B] truncate">
                                        {take.fileName}
                                      </span>
                                    </div>
                                    <p className="font-mono text-[11px] text-[#57534E] truncate tabular-nums">
                                      {take.department} · {formatBytes(take.sizeBytes)} ·{' '}
                                      {formatTimestamp(take.savedAt)}
                                    </p>
                                  </div>
                                  <div className="flex items-center gap-1.5 shrink-0">
                                    {take.webViewLink && (
                                      <a
                                        href={take.webViewLink}
                                        target="_blank"
                                        rel="noopener noreferrer"
                                        className="inline-flex items-center gap-1 rounded border border-[#E4E1DA] bg-[#FAFAF8] px-2 py-1 text-[11px] font-medium text-[#18181B] hover:bg-[#F2F0EB]"
                                      >
                                        View
                                        <ExternalLink className="h-3 w-3 text-[#57534E]" />
                                      </a>
                                    )}
                                    <button
                                      type="button"
                                      disabled={arc.locked}
                                      onClick={() => handleConfirmDriveRestoreTake(arc, take)}
                                      className="inline-flex items-center gap-1 rounded border border-[#E4E1DA] bg-white px-2 py-1 text-[11px] font-medium text-[#18181B] hover:bg-[#F2F0EB] disabled:opacity-45 disabled:cursor-not-allowed cursor-pointer"
                                    >
                                      <RotateCcw className="h-3 w-3 text-[#57534E]" />
                                      Restore
                                    </button>
                                  </div>
                                </div>
                              ))}
                            </div>
                          )}
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            )}
          </section>
        </div>
      </div>
    </div>
  );
}
