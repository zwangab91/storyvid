// The Library's story cards (upstream src/components/PilotGallery.tsx, patched in plugin.ts): the cover plays the film,
// as a YouTube thumbnail does. Resting on it plays the story's rendered film from the start, muted, with a progress bar
// and the time left; a click (or Enter) plays it with sound in a player over the page, from where the preview was.
// This replaces Paperwing's Preview button (the owner's choice, December 2026). The film is the one the pipeline
// rendered and kept with the version (hosted.py storage_info `films`); a story without one opens its Screening Room,
// as Preview did.
import {
  useEffect,
  useRef,
  useState,
  type KeyboardEvent as ReactKeyboardEvent,
  type MouseEvent as ReactMouseEvent,
  type PointerEvent,
} from 'react';
import { createPortal } from 'react-dom';
import { ArrowRight, Film, Volume2, VolumeX, X } from 'lucide-react';
import type { StoryProject } from '../upstream/src/types/studio';
import type { StoryvidProject } from './projectStorage';

const HOVER_DELAY = 400; // ms on the cover before the preview starts, so moving across the page starts none
let previewSound = false; // the preview's sound, the same on every card once set (as on YouTube)

type Source = { url: string; type: string };

/** The story's rendered film (its own name first, MP4 before WebM: the browser plays the first it can). */
export function filmSources(project: StoryProject): Source[] {
  const films = (project as StoryvidProject).storyvidStorage?.films || [];
  const stem = (n: string) => n.replace(/\.[^.]+$/, '');
  const first = films.find((f) => /\.(mp4|webm)$/i.test(f.name));
  if (!first) return [];
  return films
    .filter((f) => stem(f.name) === stem(first.name) && /\.(mp4|webm)$/i.test(f.name))
    .map((f) => ({ url: f.url, type: /\.webm$/i.test(f.name) ? 'video/webm' : 'video/mp4' }));
}

function clock(s: number): string {
  if (!Number.isFinite(s) || s < 0) return '';
  const t = Math.round(s);
  const h = Math.floor(t / 3600);
  const m = Math.floor((t % 3600) / 60);
  const ss = String(t % 60).padStart(2, '0');
  return h ? `${h}:${String(m).padStart(2, '0')}:${ss}` : `${m}:${ss}`;
}

interface FilmThumbProps {
  project: StoryProject;
  cover?: string;
  alt: string;
  onNoFilm: () => void; // no rendered film yet: Paperwing's Screening Room
  onOpenPipeline?: () => void;
}

export function FilmThumb({ project, cover, alt, onNoFilm, onOpenPipeline }: FilmThumbProps) {
  const sources = filmSources(project);
  const hasFilm = sources.length > 0;
  const video = useRef<HTMLVideoElement>(null);
  const timer = useRef<number | undefined>(undefined);
  const inside = useRef(false);
  const [hover, setHover] = useState(false);
  const [showing, setShowing] = useState(false); // preview frames on screen (after the first one has arrived)
  const [muted, setMuted] = useState(!previewSound);
  const [time, setTime] = useState(0);
  const [duration, setDuration] = useState(0);
  const [player, setPlayer] = useState<number | null>(null); // the full player is open, from this time

  useEffect(() => () => window.clearTimeout(timer.current), []);

  const stop = () => {
    window.clearTimeout(timer.current);
    video.current?.pause();
    setShowing(false);
  };

  const start = () => {
    const v = video.current;
    if (!v || !inside.current) return;
    v.currentTime = 0;
    v.muted = !previewSound;
    setMuted(v.muted);
    v.play().catch(() => {
      // sound before any click on the page is refused: preview without it
      if (!v.muted && inside.current) {
        v.muted = true;
        setMuted(true);
        v.play().catch(() => undefined);
      }
    });
  };

  const enter = (e: PointerEvent) => {
    if (e.pointerType !== 'mouse') return; // a tap plays the film
    inside.current = true;
    setHover(true);
    if (!hasFilm) return;
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(start, HOVER_DELAY);
  };

  const leave = () => {
    inside.current = false;
    setHover(false);
    stop();
  };

  const open = () => {
    if (!hasFilm) {
      onNoFilm();
      return;
    }
    const v = video.current;
    const from = showing && v ? v.currentTime : 0;
    stop();
    setPlayer(from);
  };

  const key = (e: ReactKeyboardEvent) => {
    if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault();
      open();
    }
  };

  const toggleSound = (e: ReactMouseEvent) => {
    e.stopPropagation();
    const v = video.current;
    previewSound = !previewSound;
    if (v) v.muted = !previewSound;
    setMuted(!previewSound);
  };

  const title = project.nativeTitle !== project.title ? `${project.nativeTitle} · ${project.title}` : project.title;
  const left = duration ? Math.max(0, duration - time) : 0;

  return (
    <>
      <div
        role="button"
        tabIndex={0}
        aria-label={hasFilm ? `Play ${title}` : `${title}: no film yet, open the Screening Room`}
        title={hasFilm ? undefined : 'No film yet: open the Screening Room'}
        onPointerEnter={enter}
        onPointerLeave={leave}
        onClick={open}
        onKeyDown={key}
        className="relative aspect-video w-full cursor-pointer overflow-hidden bg-[#F2F0EB] border-b border-[#E4E1DA] focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-[#D63A2A]"
      >
        <div className="h-full w-full transition-transform duration-300 group-hover:scale-[1.02]">
          {cover && (
            <img src={cover} alt={alt} referrerPolicy="no-referrer" className="h-full w-full object-cover" />
          )}
          {hasFilm && (
            <video
              ref={video}
              preload="metadata"
              playsInline
              muted={muted}
              aria-hidden="true"
              tabIndex={-1}
              onLoadedMetadata={(e) => setDuration(e.currentTarget.duration)}
              onPlaying={(e) => (inside.current ? setShowing(true) : e.currentTarget.pause())}
              onTimeUpdate={(e) => setTime(e.currentTarget.currentTime)}
              onEnded={() => setShowing(false)}
              className={`absolute inset-0 h-full w-full bg-black object-cover transition-opacity duration-200 ${
                showing ? 'opacity-100' : 'opacity-0'
              }`}
            >
              {sources.map((s) => (
                <source key={s.url} src={s.url} type={s.type} />
              ))}
            </video>
          )}
        </div>

        {hasFilm && showing && (
          <button
            type="button"
            onClick={toggleSound}
            aria-label={muted ? 'Turn the preview sound on' : 'Turn the preview sound off'}
            title={muted ? 'Sound on' : 'Sound off'}
            className="absolute right-3 top-3 inline-flex h-8 w-8 items-center justify-center rounded-full bg-black/60 text-white transition-colors hover:bg-black/80 cursor-pointer"
          >
            {muted ? <VolumeX className="h-4 w-4" /> : <Volume2 className="h-4 w-4" />}
          </button>
        )}

        {hasFilm && duration > 0 && (
          <span className="pointer-events-none absolute bottom-2.5 right-2.5 rounded bg-black/75 px-1.5 py-0.5 font-mono text-[11px] font-medium text-white tabular-nums">
            {clock(showing ? left : duration)}
          </span>
        )}

        {hasFilm && showing && (
          <div className="pointer-events-none absolute inset-x-0 bottom-0 h-[3px] bg-white/35">
            <div className="h-full bg-[#D63A2A]" style={{ width: `${duration ? (time / duration) * 100 : 0}%` }} />
          </div>
        )}

        {!hasFilm && hover && (
          <span className="pointer-events-none absolute bottom-2.5 right-2.5 inline-flex items-center gap-1.5 rounded bg-black/75 px-2 py-1 text-[11px] font-medium text-white">
            <Film className="h-3.5 w-3.5" />
            No film yet · Screening Room
          </span>
        )}
      </div>

      {player !== null && (
        <FilmPlayer
          sources={sources}
          title={title}
          from={player}
          onClose={() => setPlayer(null)}
          onOpenPipeline={
            onOpenPipeline
              ? () => {
                  setPlayer(null);
                  onOpenPipeline();
                }
              : undefined
          }
        />
      )}
    </>
  );
}

function FilmPlayer({
  sources,
  title,
  from,
  onClose,
  onOpenPipeline,
}: {
  sources: Source[];
  title: string;
  from: number;
  onClose: () => void;
  onOpenPipeline?: () => void;
}) {
  const close = useRef<HTMLButtonElement>(null);
  const closing = useRef(onClose);
  closing.current = onClose;

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') closing.current();
    };
    window.addEventListener('keydown', onKey);
    const overflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    const before = document.activeElement as HTMLElement | null;
    close.current?.focus();
    return () => {
      window.removeEventListener('keydown', onKey);
      document.body.style.overflow = overflow;
      before?.focus?.();
    };
  }, []);

  return createPortal(
    <div
      role="dialog"
      aria-modal="true"
      aria-label={title}
      onClick={onClose}
      className="fixed inset-0 z-[100] flex items-center justify-center bg-black/85 p-4 sm:p-8"
    >
      <div
        className="space-y-3"
        style={{ width: 'min(100%, 72rem, calc((100vh - 7rem) * 16 / 9))' }}
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between gap-4">
          <p className="truncate font-display text-lg font-semibold text-white">{title}</p>
          <div className="flex shrink-0 items-center gap-2">
            {onOpenPipeline && (
              <button
                type="button"
                onClick={onOpenPipeline}
                className="inline-flex items-center gap-1.5 rounded-lg bg-white/10 px-3 py-1.5 text-xs font-medium text-white transition-colors hover:bg-white/20 cursor-pointer"
              >
                Open Pipeline
                <ArrowRight className="h-3.5 w-3.5" />
              </button>
            )}
            <button
              ref={close}
              type="button"
              onClick={onClose}
              aria-label="Close the film"
              title="Close (Esc)"
              className="inline-flex h-8 w-8 items-center justify-center rounded-full bg-white/10 text-white transition-colors hover:bg-white/20 cursor-pointer"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>
        <video
          controls
          autoPlay
          playsInline
          onLoadedMetadata={(e) => {
            if (from > 0) e.currentTarget.currentTime = from;
          }}
          className="aspect-video w-full rounded-xl bg-black"
        >
          {sources.map((s) => (
            <source key={s.url} src={s.url} type={s.type} />
          ))}
        </video>
      </div>
    </div>,
    document.body
  );
}
