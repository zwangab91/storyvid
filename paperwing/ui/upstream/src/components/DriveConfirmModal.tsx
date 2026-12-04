import { AlertTriangle, CloudUpload, Loader2, X } from 'lucide-react';

export interface DriveConfirmationRequest {
  title: string;
  description: string;
  policyNote?: string;
  destinationPath?: string;
  details: string[];
  warnings?: string[];
  affectedFiles?: string[];
  confirmLabel: string;
  tone?: 'primary' | 'caution';
}

interface DriveConfirmModalProps {
  request: DriveConfirmationRequest | null;
  isRunning?: boolean;
  progressText?: string;
  onConfirm: () => void;
  onCancel: () => void;
}

export function DriveConfirmModal({
  request,
  isRunning = false,
  progressText,
  onConfirm,
  onCancel,
}: DriveConfirmModalProps) {
  if (!request) return null;

  const isCaution = request.tone === 'caution';

  return (
    <div
      className="fixed inset-0 z-[60] flex items-center justify-center bg-black/55 p-4 backdrop-blur-[2px]"
      role="dialog"
      aria-modal="true"
      aria-labelledby="drive-confirm-heading"
    >
      <div className="w-full max-w-lg rounded-2xl border border-[#E4E1DA] bg-[#FAFAF8] shadow-2xl">
        <div className="flex items-start justify-between gap-3 border-b border-[#E4E1DA] px-6 py-4">
          <div className="flex items-start gap-2.5">
            {isCaution ? (
              <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-[#D63A2A]" />
            ) : (
              <CloudUpload className="mt-0.5 h-5 w-5 shrink-0 text-[#D63A2A]" />
            )}
            <div className="space-y-0.5">
              <h2
                id="drive-confirm-heading"
                className="font-display text-lg font-semibold text-[#18181B]"
              >
                {request.title}
              </h2>
              {request.destinationPath && (
                <p className="font-mono text-xs text-[#57534E]">{request.destinationPath}</p>
              )}
            </div>
          </div>
          <button
            type="button"
            disabled={isRunning}
            onClick={onCancel}
            aria-label="Cancel Google Drive action"
            className="rounded-lg p-1 text-[#57534E] hover:bg-[#F2F0EB] hover:text-[#18181B] disabled:opacity-40 cursor-pointer"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="space-y-4 px-6 py-5">
          <p className="text-sm text-[#18181B] leading-relaxed">{request.description}</p>

          {request.policyNote && (
            <p className="rounded-lg border border-[#E4E1DA] bg-[#F2F0EB]/60 px-3.5 py-2.5 text-xs text-[#57534E] leading-relaxed">
              {request.policyNote}
            </p>
          )}

          {request.details.length > 0 && (
            <ul className="space-y-1.5 rounded-xl border border-[#E4E1DA] bg-white px-4 py-3 text-xs text-[#57534E]">
              {request.details.map((line, i) => (
                <li key={i} className="leading-snug">
                  {line}
                </li>
              ))}
            </ul>
          )}

          {request.warnings && request.warnings.length > 0 && (
            <div className="space-y-1 rounded-xl border border-[#D63A2A]/25 bg-[#D63A2A]/5 px-4 py-3 text-xs text-[#9A261B]">
              <p className="font-semibold text-[#D63A2A]">Render Archive Notes (06_renders/)</p>
              <ul className="space-y-1">
                {request.warnings.map((w, i) => (
                  <li key={i} className="leading-snug">
                    {w}
                  </li>
                ))}
              </ul>
            </div>
          )}

          {request.affectedFiles && request.affectedFiles.length > 0 && (
            <div className="space-y-1.5">
              <p className="font-mono text-[11px] font-medium text-[#57534E]">
                Files to write ({request.affectedFiles.length})
              </p>
              <div className="max-h-36 overflow-y-auto rounded-lg border border-[#E4E1DA] bg-white px-3 py-2 font-mono text-[11px] text-[#18181B] space-y-0.5">
                {request.affectedFiles.slice(0, 40).map((f) => (
                  <div key={f} className="truncate">
                    {f}
                  </div>
                ))}
                {request.affectedFiles.length > 40 && (
                  <div className="text-[#57534E]">
                    + {request.affectedFiles.length - 40} more files
                  </div>
                )}
              </div>
            </div>
          )}

          {isRunning && (
            <div className="flex items-center gap-2 rounded-lg border border-[#E4E1DA] bg-[#F2F0EB]/70 px-3.5 py-2.5 font-mono text-xs text-[#18181B]">
              <Loader2 className="h-3.5 w-3.5 animate-spin text-[#D63A2A] shrink-0" />
              <span className="truncate">{progressText || 'Updating Google Drive...'}</span>
            </div>
          )}
        </div>

        <div className="flex items-center justify-end gap-2.5 border-t border-[#E4E1DA] px-6 py-3.5">
          <button
            type="button"
            disabled={isRunning}
            onClick={onCancel}
            className="rounded-lg border border-[#E4E1DA] bg-white px-4 py-2 text-xs font-medium text-[#18181B] hover:bg-[#F2F0EB] disabled:opacity-50 cursor-pointer"
          >
            Cancel
          </button>
          <button
            type="button"
            disabled={isRunning}
            onClick={onConfirm}
            className="inline-flex items-center gap-1.5 rounded-lg bg-[#D63A2A] px-4 py-2 text-xs font-medium text-white hover:bg-[#B92E20] disabled:opacity-50 cursor-pointer"
          >
            {isRunning && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
            {isRunning ? 'Syncing...' : request.confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
}
