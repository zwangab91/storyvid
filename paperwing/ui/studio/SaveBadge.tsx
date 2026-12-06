import { Loader2 } from 'lucide-react';
import type { SaveState } from './paperwing';

export function SaveBadge({ save }: { save: SaveState }) {
  if (save.kind === 'idle') return null;
  const tone =
    save.kind === 'error' ? 'text-[#B92E20]' : save.kind === 'saved' ? 'text-[#1F5F39]' : 'text-[#57534E]';
  return (
    <span className={`inline-flex items-center gap-1.5 font-mono text-xs ${tone}`} role="status">
      {save.kind === 'saving' && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
      {save.kind === 'pending' ? 'Edited · saving in a moment' : save.kind === 'saving' ? 'Saving…' : save.kind === 'saved' ? `✓ ${save.text}` : save.text}
    </span>
  );
}
