// Sync's confirm dialog (upstream DriveConfirmModal.tsx, patched in plugin.ts): an optional name for the version the
// Sync makes, as the versions page's Save Version had. Paperwing's Drive sync has no names; this is the one addition.
import { setVersionName, useVersionName } from './cloudArchive';

export function VersionNameField({ disabled = false }: { disabled?: boolean }) {
  const name = useVersionName();
  return (
    <label className="block space-y-1">
      <span className="font-mono text-[11px] font-medium text-[#57534E]">Version name (optional)</span>
      <input
        type="text"
        value={name}
        maxLength={120}
        disabled={disabled}
        onChange={(e) => setVersionName(e.target.value)}
        placeholder="e.g. warmer light in scene 3"
        className="w-full rounded-lg border border-[#E4E1DA] bg-white px-3 py-2 text-xs text-[#18181B] focus:border-[#18181B] focus:outline-none disabled:opacity-50"
      />
    </label>
  );
}
