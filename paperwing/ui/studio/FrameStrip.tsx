// A clip's frames at 0 / 35 / 65 / 97 % beside its keyframe (from the classic page): Omni sometimes ignores the
// keyframe as frame 0, or drifts off-model late in a clip. Each frame is the clip itself, seeked in the browser.
import { MessageSquarePlus } from 'lucide-react';
import { useEffect, useRef } from 'react';
import { cx } from './ui';

export const FRAME_POINTS = [0, 0.35, 0.65, 0.97];
const PLAIN = ['start', 'a third in', 'two thirds in', 'end'];

function Frame({
  url,
  at,
  onPick,
  label,
  notes,
  plain,
}: {
  url: string;
  at: number;
  onPick?: () => void;
  label: string;
  notes: number;
  plain?: boolean;
}) {
  const ref = useRef<HTMLVideoElement>(null);
  useEffect(() => {
    const v = ref.current;
    if (!v) return;
    const seek = () => {
      if (v.duration && Number.isFinite(v.duration)) v.currentTime = Math.max(0.04, v.duration * at - (at > 0.9 ? 0.05 : 0));
    };
    v.addEventListener('loadedmetadata', seek);
    if (v.readyState >= 1) seek();
    return () => v.removeEventListener('loadedmetadata', seek);
  }, [url, at]);
  return (
    <figure className="m-0 min-w-0">
      <div className="group relative aspect-video overflow-hidden rounded-lg border border-[#E4E1DA] bg-[#18181B]">
        <video ref={ref} src={url} muted playsInline preload="metadata" className="h-full w-full object-cover" />
        {onPick && (
          <button
            onClick={onPick}
            className="absolute inset-0 flex items-end justify-end bg-transparent p-1.5 opacity-0 transition-opacity hover:bg-black/20 focus-visible:opacity-100 group-hover:opacity-100"
            title={`Pin a note at ${label}`}
            aria-label={`Pin a note at ${label}`}
          >
            <span className="inline-flex items-center gap-1 rounded-md bg-white px-1.5 py-1 text-[11px] font-semibold text-[#18181B]">
              <MessageSquarePlus className="h-3.5 w-3.5" /> Note
            </span>
          </button>
        )}
        {notes > 0 && (
          <span className="absolute left-1.5 top-1.5 rounded-full bg-[#D63A2A] px-1.5 font-mono text-[10px] font-semibold text-white">
            {notes}
          </span>
        )}
      </div>
      <figcaption className={`mt-1 text-[#57534E] ${plain ? 'text-xs' : 'font-mono text-[11px]'}`}>{label}</figcaption>
    </figure>
  );
}

export default function FrameStrip({
  url,
  keyframe,
  onPick,
  notes,
  compact,
  plain,
}: {
  url: string;
  keyframe?: string;
  onPick?: (at: number) => void;
  notes?: { at: number }[];
  compact?: boolean;
  plain?: boolean; // everyday words (the simple view): "picture", "start", "end"
}) {
  const near = (p: number) => (notes ?? []).filter((n) => Math.abs(n.at - p) < 0.1).length;
  return (
    <div className={cx('grid gap-2', keyframe ? 'grid-cols-5' : 'grid-cols-4')}>
      {keyframe && (
        <figure className="m-0 min-w-0">
          <div className="aspect-video overflow-hidden rounded-lg border-2 border-[#18181B]">
            <img src={keyframe} alt="The keyframe" className="h-full w-full object-cover" />
          </div>
          <figcaption className={`mt-1 text-[#18181B] ${plain ? 'text-xs' : 'font-mono text-[11px]'}`}>{plain ? 'the picture' : compact ? 'keyframe' : 'keyframe (frame 0 should match)'}</figcaption>
        </figure>
      )}
      {FRAME_POINTS.map((p, i) => (
        <Frame
          key={p}
          url={url}
          at={p}
          label={plain ? PLAIN[i] : `${Math.round(p * 100)} %`}
          plain={plain}
          onPick={onPick ? () => onPick(p) : undefined}
          notes={near(p)}
        />
      ))}
    </div>
  );
}
