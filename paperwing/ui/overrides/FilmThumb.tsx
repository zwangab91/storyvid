// The Library's story cards (upstream src/components/PilotGallery.tsx, patched in plugin.ts) and the versions page's
// cover (VersionsPage.tsx): the cover plays the film, as a YouTube thumbnail does. Resting on it plays the story's film from the start, muted, with the time left and a
// scrub bar (the frame and time under the pointer; a click or drag moves the preview there); a click elsewhere (or
// Enter, or a tap) plays the film with sound in a player over the page, from where the preview was.
// This replaces Paperwing's Preview button (the owner's choice, December 2026). The film is the one the pipeline
// rendered and kept with the version (hosted.py storage_info `films`); a story without one opens its Screening Room,
// as Preview did. As on YouTube, the card plays a small copy (360p, a keyframe every second) and the scrub bar shows
// frames from a storyboard sheet (paperwing/previews.py); the player plays the film itself. A film whose copy is not
// made yet plays the film on the card, and its scrub bar shows the time only.
import {
  useEffect,
  useRef,
  useState,
  type CSSProperties,
  type KeyboardEvent as ReactKeyboardEvent,
  type MouseEvent as ReactMouseEvent,
  type PointerEvent,
} from 'react';
import { createPortal } from 'react-dom';
import { ArrowRight, Film, Volume2, VolumeX, X } from 'lucide-react';
import type { StoryProject } from '../upstream/src/types/studio';
import type { FilmStoryboard, StoryvidProject } from './projectStorage';

const HOVER_DELAY = 400; // ms on the cover before the preview starts, so moving across the page starts none
let previewSound = false; // the preview's sound, the same on every card once set (as on YouTube)

type Source = { url: string; type: string };
type VideoRef = { current: HTMLVideoElement | null };
type Want = { current: number | null };

interface FilmMedia {
  film: Source[]; // the film itself, for the player (its own name first, MP4 before WebM)
  card: Source[]; // what the card plays: the small copy if made, else the film
  storyboard?: FilmStoryboard;
}

/** The story's cover: its first keyframe, so it shows the characters its film has (the owner's choice), else
 *  Paperwing's cover. A pilot's own cover is Paperwing's bundled art, drawn before a fresh rebuild redesigned its
 *  characters. */
export function storyCover(p: StoryProject): string | undefined {
  return p.scenes.find((s) => s.keyframeImage)?.keyframeImage || p.coverImage || p.referenceSheetImage || undefined;
}

/** The story's rendered film and, if made, its small copy and storyboard. */
export function filmMedia(project: StoryProject): FilmMedia | null {
  const films = (project as StoryvidProject).storyvidStorage?.films || [];
  const stem = (n: string) => n.replace(/\.[^.]+$/, '');
  const first = films.find((f) => /\.(mp4|webm)$/i.test(f.name));
  if (!first) return null;
  const own = films.filter((f) => stem(f.name) === stem(first.name) && /\.(mp4|webm)$/i.test(f.name));
  const film = own.map((f) => ({ url: f.url, type: /\.webm$/i.test(f.name) ? 'video/webm' : 'video/mp4' }));
  const withCopy = own.find((f) => f.preview?.url);
  return {
    film,
    card: withCopy?.preview ? [{ url: withCopy.preview.url, type: 'video/mp4' }] : film,
    storyboard: withCopy?.preview?.storyboard,
  };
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
  frame?: string; // the cover's edge: a line under it on a card (the default); "" where its box draws one
}

export function FilmThumb({
  project,
  cover,
  alt,
  onNoFilm,
  onOpenPipeline,
  frame = 'border-b border-[#E4E1DA]',
}: FilmThumbProps) {
  const media = filmMedia(project);
  const video = useRef<HTMLVideoElement>(null);
  const timer = useRef<number | undefined>(undefined);
  const inside = useRef(false);
  const [hover, setHover] = useState(false);
  const [showing, setShowing] = useState(false); // preview frames on screen (after the first one has arrived)
  const [muted, setMuted] = useState(!previewSound);
  const [time, setTime] = useState(0);
  // the storyboard says how long the film is, so a card with one loads nothing until the pointer comes
  const [duration, setDuration] = useState(media?.storyboard ? media.storyboard.count * media.storyboard.step : 0);
  const [player, setPlayer] = useState<number | null>(null); // the full player is open, from this time
  const [scrubbing, setScrubbing] = useState(false); // the pointer is on the scrub bar

  useEffect(() => () => window.clearTimeout(timer.current), []);

  // Another film (or a fresh link to it, pilotStories.ts) on the same card: a <video> does not reload when its
  // <source>s change, so it is a new element (key below), and what was known of the old film goes.
  const mediaKey = media ? media.card.map((s) => s.url).join(' ') : '';
  const lastKey = useRef(mediaKey);
  useEffect(() => {
    if (lastKey.current === mediaKey) return;
    lastKey.current = mediaKey;
    window.clearTimeout(timer.current);
    setShowing(false);
    setTime(0);
    setDuration(media?.storyboard ? media.storyboard.count * media.storyboard.step : 0);
    if (inside.current && media) timer.current = window.setTimeout(start, HOVER_DELAY);
  }, [mediaKey]); // eslint-disable-line react-hooks/exhaustive-deps

  // the progress follows every frame (timeupdate comes only about four times a second)
  useEffect(() => {
    if (!showing) return;
    let id = 0;
    const tick = () => {
      if (video.current) setTime(video.current.currentTime);
      id = requestAnimationFrame(tick);
    };
    id = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(id);
  }, [showing]);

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
    if (!media) return;
    // start fetching now, so the first frames are there when the preview starts
    if (video.current && video.current.preload !== 'auto') video.current.preload = 'auto';
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(start, HOVER_DELAY);
  };

  const leave = () => {
    inside.current = false;
    setHover(false);
    setScrubbing(false);
    stop();
  };

  const open = () => {
    if (!media) {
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
        aria-label={media ? `Play ${title}` : `${title}: no film yet, open the Screening Room`}
        title={media ? undefined : 'No film yet: open the Screening Room'}
        onPointerEnter={enter}
        onPointerLeave={leave}
        onClick={open}
        onKeyDown={key}
        className={`relative aspect-video w-full cursor-pointer overflow-hidden bg-[#F2F0EB] ${frame} focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-[#D63A2A]`}
      >
        <div className="h-full w-full transition-transform duration-300 group-hover:scale-[1.02]">
          {cover && (
            <img src={cover} alt={alt} referrerPolicy="no-referrer" className="h-full w-full object-cover" />
          )}
          {media && (
            <video
              key={mediaKey}
              ref={video}
              preload={media.storyboard ? 'none' : 'metadata'}
              playsInline
              muted={muted}
              aria-hidden="true"
              tabIndex={-1}
              onLoadedMetadata={(e) => setDuration(e.currentTarget.duration)}
              onPlaying={(e) => (inside.current ? setShowing(true) : e.currentTarget.pause())}
              onEnded={() => setShowing(false)}
              className={`absolute inset-0 h-full w-full bg-black object-cover transition-opacity duration-200 ${
                showing ? 'opacity-100' : 'opacity-0'
              }`}
            >
              {media.card.map((s) => (
                <source key={s.url} src={s.url} type={s.type} />
              ))}
            </video>
          )}
        </div>

        {media && showing && (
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

        {media && duration > 0 && !scrubbing && (
          <span
            className={`pointer-events-none absolute right-2.5 rounded bg-black/75 px-1.5 py-0.5 font-mono text-[11px] font-medium text-white tabular-nums ${
              showing ? 'bottom-7' : 'bottom-2.5'
            }`}
          >
            {clock(showing ? left : duration)}
          </span>
        )}

        {media && showing && duration > 0 && (
          <PreviewScrubber
            video={video}
            storyboard={media.storyboard}
            duration={duration}
            time={time}
            onActive={setScrubbing}
          />
        )}

        {!media && hover && (
          <span className="pointer-events-none absolute bottom-2.5 right-2.5 inline-flex items-center gap-1.5 rounded bg-black/75 px-2 py-1 text-[11px] font-medium text-white">
            <Film className="h-3.5 w-3.5" />
            No film yet · Screening Room
          </span>
        )}
      </div>

      {media && player !== null && (
        <FilmPlayer
          sources={media.film}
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

// Seek to the newest target only: while a seek is going, a later target waits for it (`follow`), so dragging across
// the bar does not queue a seek for every pixel.
function chase(v: HTMLVideoElement | null, want: Want, t: number) {
  want.current = t;
  if (v && v.readyState >= 1 && !v.seeking) v.currentTime = t;
}

function follow(v: HTMLVideoElement, want: Want) {
  const t = want.current;
  if (t !== null && Math.abs(v.currentTime - t) > 0.05) v.currentTime = t;
  else want.current = null;
}

const FRAME_W = 176; // px, the frame shown over the scrub bar (16:9)

/** The storyboard tile for time t, as a background on a FRAME_W-wide box. */
function tileStyle(sb: FilmStoryboard, t: number): CSSProperties {
  const i = Math.max(0, Math.min(sb.count - 1, Math.floor(t / sb.step)));
  const k = FRAME_W / sb.w;
  const rows = Math.ceil(sb.count / sb.cols);
  return {
    backgroundImage: `url("${sb.url}")`,
    backgroundSize: `${sb.cols * sb.w * k}px ${rows * sb.h * k}px`,
    backgroundPosition: `-${(i % sb.cols) * sb.w * k}px -${Math.floor(i / sb.cols) * sb.h * k}px`,
  };
}

/** YouTube's scrub bar under a preview: the frame (from the storyboard sheet) and time under the pointer, and a click
 *  or drag moves the preview there. */
function PreviewScrubber({
  video,
  storyboard,
  duration,
  time,
  onActive,
}: {
  video: VideoRef;
  storyboard?: FilmStoryboard;
  duration: number;
  time: number;
  onActive: (on: boolean) => void;
}) {
  const bar = useRef<HTMLDivElement>(null);
  const wantMain = useRef<number | null>(null);
  const dragRef = useRef(false);
  const [at, setAt] = useState<number | null>(null); // the time under the pointer
  const [x, setX] = useState(0); // the pointer on the bar, px
  const [width, setWidth] = useState(0);
  const [drag, setDrag] = useState(false);

  useEffect(() => {
    const v = video.current;
    if (!v) return;
    const h = () => follow(v, wantMain);
    v.addEventListener('seeked', h);
    return () => v.removeEventListener('seeked', h);
  }, [video]);

  useEffect(() => () => onActive(false), [onActive]);

  // the sheet is fetched with the preview, so the first frame under the pointer is already there
  useEffect(() => {
    if (!storyboard) return;
    const img = new Image();
    img.src = storyboard.url;
  }, [storyboard]);

  const point = (clientX: number): number => {
    const r = bar.current?.getBoundingClientRect();
    if (!r || !r.width) return 0;
    const px = Math.min(r.width, Math.max(0, clientX - r.left));
    setX(px);
    setWidth(r.width);
    return (px / r.width) * duration;
  };

  const show = (clientX: number) => {
    const t = point(clientX);
    setAt(t);
    onActive(true);
    if (dragRef.current) chase(video.current, wantMain, t);
  };

  const hide = () => {
    setAt(null);
    onActive(false);
  };

  const down = (e: PointerEvent<HTMLDivElement>) => {
    e.stopPropagation();
    e.preventDefault();
    e.currentTarget.setPointerCapture(e.pointerId);
    dragRef.current = true;
    setDrag(true);
    show(e.clientX);
  };

  const up = (e: PointerEvent<HTMLDivElement>) => {
    if (!dragRef.current) return;
    dragRef.current = false;
    setDrag(false);
    if (e.currentTarget.hasPointerCapture(e.pointerId)) e.currentTarget.releasePointerCapture(e.pointerId);
    const r = e.currentTarget.getBoundingClientRect();
    const over = e.clientX >= r.left && e.clientX <= r.right && e.clientY >= r.top && e.clientY <= r.bottom;
    if (!over) hide();
  };

  const shown = drag && at !== null ? at : time;
  const pct = duration ? Math.min(100, (shown / duration) * 100) : 0;
  const active = at !== null;
  const boxW = storyboard ? FRAME_W : 56;
  const boxLeft = Math.max(0, Math.min(x - boxW / 2, width - boxW));

  return (
    <div
      ref={bar}
      role="slider"
      aria-label="Preview position"
      aria-valuemin={0}
      aria-valuemax={Math.round(duration)}
      aria-valuenow={Math.round(shown)}
      aria-valuetext={clock(shown)}
      onPointerEnter={(e) => show(e.clientX)}
      onPointerMove={(e) => show(e.clientX)}
      onPointerLeave={() => !dragRef.current && hide()}
      onPointerDown={down}
      onPointerUp={up}
      onPointerCancel={up}
      onClick={(e) => e.stopPropagation()}
      className="absolute inset-x-3 bottom-1 h-5 cursor-pointer touch-none"
    >
      {active && (
        <div
          className="pointer-events-none absolute bottom-6 flex flex-col items-center gap-1"
          style={{ left: boxLeft, width: boxW }}
        >
          {storyboard && (
            <div
              className="aspect-video w-full overflow-hidden rounded-lg border-2 border-white bg-black bg-no-repeat shadow-lg"
              style={tileStyle(storyboard, at ?? 0)}
            />
          )}
          <span className="text-sm font-semibold text-white tabular-nums [text-shadow:0_1px_3px_rgba(0,0,0,0.8)]">
            {clock(at ?? 0)}
          </span>
        </div>
      )}
      <div
        className={`absolute inset-x-0 top-1/2 -translate-y-1/2 rounded-full bg-white/40 transition-[height] duration-100 ${
          active || drag ? 'h-[5px]' : 'h-[3px]'
        }`}
      >
        {active && <div className="absolute inset-y-0 left-0 rounded-full bg-white/40" style={{ width: x }} />}
        <div className="absolute inset-y-0 left-0 rounded-full bg-[#D63A2A]" style={{ width: `${pct}%` }} />
      </div>
      <div
        className={`absolute top-1/2 h-[13px] w-[13px] -translate-x-1/2 -translate-y-1/2 rounded-full bg-[#D63A2A] transition-transform duration-100 ${
          active || drag ? 'scale-100' : 'scale-0'
        }`}
        style={{ left: `${pct}%` }}
      />
    </div>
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
